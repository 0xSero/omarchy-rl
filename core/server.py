"""Private rollout server. Run one ASGI worker per in-memory episode pool."""

import asyncio
import os
import time
import uuid
from contextlib import asynccontextmanager, suppress
from dataclasses import asdict, dataclass, field
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from .firewall import ContaminationFirewall
from .protocol import OmarchyRLEnv
from .registry import discover_envs
from .sandbox_pool import SandboxPool


class Reset(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    env_family: str
    seed: int
    tier: int = 1
    mode: Literal["legacy_json", "pi_bash"] | None = None


class ToolCall(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str = ""
    name: str
    arguments: str | dict = Field(default_factory=dict)
    argumentsError: str | None = None


class FunctionCall(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str
    type: Literal["function"] = "function"
    function: ToolCall


class Turn(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    assistant_text: str = Field("", validation_alias=AliasChoices("assistant_text", "content"))
    tool_calls: list[ToolCall | FunctionCall] | None = None
    finish_reason: Literal["stop", "tool_calls", "length", "error", "aborted"] = "stop"


@dataclass
class Session:
    env: OmarchyRLEnv
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    touched: float = field(default_factory=time.monotonic)


def create_app(
    *, registry=None, pool=None, split="train", max_size=32, warm_size=0, ttl=600, mode=None, **options
):
    if ttl <= 0:
        raise ValueError("invalid episode lifetime")
    sessions = {}

    async def close(key):
        session = sessions.pop(key, None)
        if session:
            async with session.lock:
                await run_in_threadpool(session.env.close)
        return {"closed": True}

    async def reap():
        while True:
            await asyncio.sleep(min(ttl, 30))
            for key, session in list(sessions.items()):
                if not session.lock.locked() and time.monotonic() - session.touched > ttl:
                    await close(key)

    @asynccontextmanager
    async def lifespan(app):
        # Load the immutable index once before accepting concurrent resets.
        await run_in_threadpool(ContaminationFirewall, split)
        app.state.registry = registry if registry is not None else discover_envs()
        app.state.pool = pool or SandboxPool(max_size, warm_size, mode=mode)
        reaper = asyncio.create_task(reap())
        try:
            yield
        finally:
            reaper.cancel()
            with suppress(asyncio.CancelledError):
                await reaper
            sessions.clear()
            await run_in_threadpool(app.state.pool.close)

    app = FastAPI(lifespan=lifespan)

    @app.get("/health")
    async def health():
        return {"status": "ok", "episodes": len(sessions), "split": split}

    @app.get("/envs")
    async def envs():
        return {
            "envs": [
                {"env_family": name, "description": gen.description, "supported_tiers": gen.supported_tiers}
                for name, gen in app.state.registry.items()
            ]
        }

    @app.post("/episodes/reset")
    async def reset(request: Reset):
        if request.env_family not in app.state.registry:
            raise HTTPException(404, "unknown family")

        def start():
            env = OmarchyRLEnv(app.state.pool, app.state.registry, split=split, **options)
            observation, info = env.reset(**request.model_dump())
            return env, observation, info

        try:
            env, observation, info = await run_in_threadpool(start)
        except ValueError:
            raise HTTPException(422, "invalid episode") from None
        except TimeoutError:
            raise HTTPException(503, "pool exhausted") from None
        except Exception:
            raise HTTPException(503, "reset failed") from None
        key = uuid.uuid4().hex
        sessions[key] = Session(env)
        if env.mode == "pi_bash":
            return {"episode_id": key, "messages": observation, **info}
        return {"episode_id": key, "observation": observation, **info}

    async def invoke(key, method, *args, **kwargs):
        session = sessions.get(key)
        if not session:
            raise HTTPException(404, "unknown episode")
        async with session.lock:
            if key not in sessions:
                raise HTTPException(404, "closed episode")
            if method in ("step", "turn") and session.env.result is not None:
                raise HTTPException(409, "episode complete")
            if method in ("step", "turn") and (method == "turn") != (session.env.mode == "pi_bash"):
                raise HTTPException(410, "wrong protocol for episode")
            try:
                result = await run_in_threadpool(getattr(session.env, method), *args, **kwargs)
            except Exception:
                raise HTTPException(503, "episode failed") from None
            session.touched = time.monotonic()
            return result

    @app.post("/episodes/{id}/step")
    async def step(id: str, payload: dict):
        return asdict(await invoke(id, "step", payload.get("action", payload)))

    @app.post("/episodes/{id}/turn")
    async def turn(id: str, payload: Turn):
        return asdict(await invoke(id, "turn", **payload.model_dump()))

    @app.post("/episodes/{id}/verify")
    async def verify(id: str):
        result = await invoke(id, "verify")
        return {"reward": result.reward, "passed": result.passed}

    @app.post("/episodes/{id}/close")
    async def close_episode(id: str):
        return await close(id)

    return app


app = create_app(
    split=os.getenv("OMARCHY_SPLIT", "train"),
    warm_size=int(os.getenv("OMARCHY_WARM_SIZE", "0")),
    mode=os.getenv("OMARCHY_MODE"),
    profile=os.getenv("OMARCHY_PROFILE"),
)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8088)
