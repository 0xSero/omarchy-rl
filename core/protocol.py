"""Private verification and a policy-facing, tool-based episode protocol."""

from __future__ import annotations

import json
import re
import secrets
import subprocess
from dataclasses import astuple, dataclass

from envs._sampling import _draw

from .firewall import ContaminationFirewall
from .registry import discover_envs
from .sandbox_pool import ContainerSandbox, SandboxPool
from .types import StepResult, VerifyResult

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": {k: {"type": "string"} for k in keys},
                "required": list(keys) if name != "submit" else [],
            },
        },
    }
    for name, description, keys in (
        ("bash", "Run a command as omarchy.", ("command",)),
        ("read_file", "Read a UTF-8 file.", ("path",)),
        ("write_file", "Replace a file with UTF-8 content.", ("path", "content")),
        ("submit", "Finish. Include an answer when requested.", ("answer",)),
    )
]


PI_VERSION = "1.7.0"
JS_WS = "\t\n\v\f\r \u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
SYSTEM_PREAMBLES = {
    "S1": "You are working in a disposable Omarchy operator session. Use bash to inspect the system, solve the user's problem, and verify your work. Preserve the user's other settings and files. Finish with a concise account of the result.",
    "S2": "You are an expert Arch Linux / Omarchy 4.6 systems engineer working in a disposable Omarchy maintenance environment (user omarchy, HOME=/home/omarchy). You have one tool: `bash`, which executes directly inside the container. Inspect files, fix all defects cleanly, verify your work with `bash`, and finish concisely.",
}
BASH_DESCRIPTIONS = {
    "S1": "Run a bash command in the current disposable operator session.",
    "S2": "Run a bash command inside the isolated Omarchy 4.6 Docker container (Arch Linux, user omarchy, HOME=/home/omarchy).",
}
PI_EVAL_CMD_TIMEOUT = {"github_eval": 180, "bench": 45}


def pi_eval_tools(variant="S1"):
    return [
        {
            "type": "function",
            "function": {
                "name": "bash",
                "description": BASH_DESCRIPTIONS[variant],
                "parameters": {
                    "type": "object",
                    "required": ["command"],
                    "properties": {
                        "command": {
                            "type": "string",
                            "description": "Bash command or multi-line script to execute inside the container.",
                        }
                    },
                },
            },
        }
    ]


def _pi_observation(exit_code: int, body: str) -> str:
    # Match teacher_rollouts.sanitize_control_bytes after Pi trims and clips.
    body = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", lambda m: "\\x%02x" % ord(m[0]), body)
    return f"EXIT={exit_code}\n{body}"


def format_pi_bash_result(exit_code: int, output: str) -> str:
    raw = output.strip(JS_WS).encode("utf-16-le", "surrogatepass")
    units = len(raw) // 2
    if units > 12000:
        marker = f"\n... [truncated {units - 11500} chars] ...\n"
        raw = raw[:10000] + marker.encode("utf-16-le") + raw[-13000:]
    return _pi_observation(exit_code, raw.decode("utf-16-le", "ignore") if raw else "(no output)")


@dataclass
class TurnResult:
    tool_messages: list[dict]
    done: bool = False
    termination: str | None = None
    reward: float | None = None


# Keep the stream bounded before it crosses SSH. Save the last non-space
# endpoint separately, since trim precedes clipping even for very long tails.
_PI_BRIDGE = r"""
import codecs, json, os, signal, subprocess, sys
timeout, ws = sys.argv[1:]
proc = subprocess.Popen(["/bin/bash", "-s"], stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT, start_new_session=True)
head = tail = end = b""
size = trimmed = 0

def collect(text):
    global head, tail, size, trimmed, end
    if not size:
        text = text.lstrip(ws)
    body = text.rstrip(ws)
    data = text.encode("utf-16-le")
    if body:
        clean = body.encode("utf-16-le")
        end = (tail + clean)[-13000:]
        trimmed = size + len(clean)
    head = (head + data)[:24000]
    tail = (tail + data)[-13000:]
    size += len(data)

def expired(*_):
    raise TimeoutError

signal.signal(signal.SIGALRM, expired)
signal.setitimer(signal.ITIMER_REAL, float(timeout))
decoder = codecs.getincrementaldecoder("utf-8")("replace")
try:
    while chunk := proc.stdout.read1(65536):
        collect(decoder.decode(chunk))
    collect(decoder.decode(b"", final=True))
    rc = proc.wait()
except TimeoutError:
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    proc.wait()
    rc = 124
    collect(f"\n[command timed out after {timeout}s]")
finally:
    signal.setitimer(signal.ITIMER_REAL, 0)
if trimmed > 24000:
    marker = f"\n... [truncated {trimmed // 2 - 11500} chars] ...\n"
    head = head[:10000] + marker.encode("utf-16-le") + end
print(json.dumps([rc, head[:trimmed].decode("utf-16-le", "ignore")]))
"""


def _pi_bash(runner, command, timeout):
    if not isinstance(runner, ContainerSandbox):
        rc, out, err = runner.exec(command, timeout=timeout)
        return format_pi_bash_result(rc, out + err)
    # The legacy exec path splits and caps both streams and limits timeouts to 120s.
    result = runner._docker(
        "exec",
        "-i",
        "-u",
        "omarchy",
        "-w",
        "/home/omarchy",
        "-e",
        "HOME=/home/omarchy",
        runner.name,
        "/usr/bin/python3",
        "-IB",
        "-c",
        _PI_BRIDGE,
        str(timeout),
        JS_WS,
        data=command if command.endswith("\n") else command + "\n",
        timeout=timeout + 10,
    )
    result.check_returncode()
    rc, output = json.loads(result.stdout)
    return _pi_observation(rc, output or "(no output)")


def _js_type(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    return {dict: "object", list: "array", str: "string"}[type(value)]


def clip(text):
    return text.encode()[:8192].decode(errors="ignore")


class OmarchyRLEnv:
    def __init__(
        self,
        pool=None,
        registry=None,
        *,
        split="train",
        max_turns=None,
        timeout=None,
        mode="legacy_json",
        profile=None,
    ):
        if (max_turns is not None and max_turns < 1) or (timeout is not None and not 0 < timeout <= 180):
            raise ValueError("invalid episode budget")
        self.gate = ContaminationFirewall(split)
        self.registry = discover_envs() if registry is None else registry
        self.pool = pool or SandboxPool(max_size=1)
        self.max_turns, self.timeout = max_turns or 8, min(timeout or 30, 120)
        self.pi_max_turns, self.pi_timeout = max_turns or 40, timeout or PI_EVAL_CMD_TIMEOUT["github_eval"]
        if profile is not None:
            if profile not in ("legacy_json", "pi_eval_bash"):
                raise ValueError("invalid profile")
            mode = "pi_bash" if profile == "pi_eval_bash" else profile
        self.mode = self.default_mode = mode
        self.runner = self.result = None

    def reset(self, env_family, seed, tier=1, *, mode=None):
        mode = self.default_mode if mode is None else mode
        if mode not in ("legacy_json", "pi_bash"):
            raise ValueError("invalid mode")
        self.close()
        self.mode = mode
        gen = self.registry[env_family]
        if tier not in gen.supported_tiers:
            raise ValueError("unsupported tier")
        task = gen.generate(seed, tier)
        if (task.env_family, task.seed, task.tier) != (env_family, seed, tier):
            raise ValueError("generator identity mismatch")
        if not self.gate.check_instance(task).passed:
            raise ValueError("contamination gate rejected instance")
        self.task, self.generator = task, gen
        self.turns, self.result = 0, None
        self.runner = self.pool.acquire(timeout=0)
        try:
            self.runner.prepare(task.setup_files, task.setup_script)
        except BaseException:
            self.close()
            raise
        if self.mode == "pi_bash":
            variant = ("S1", "S2")[_draw(env_family, seed, tier, b"pi-prompt")[0] % 2]
            system = f"{SYSTEM_PREAMBLES[variant]}\n\n<cwd>\n/tmp/omarchy-pi-{secrets.token_hex(4)}\n</cwd>"
            messages = [{"role": "system", "content": system}, {"role": "user", "content": task.prompt}]
            return messages, dict(
                tools=pi_eval_tools(variant),
                system_prompt=system,
                mode=self.mode,
                profile="pi_eval_bash",
                variant=variant,
                pi_version=PI_VERSION,
            )
        return clip(task.prompt), {"tools": TOOLS}

    def _pi_call(self, call, reason):
        name = call.get("name")
        if reason == "length":
            return (
                f'Tool call "{name}" was not executed: the response hit the output token limit, '
                "so its arguments may be truncated. Re-issue the tool call with complete arguments."
            )
        if name != "bash":
            return f"Tool {name} not found"
        if call.get("argumentsError"):
            return f'Invalid arguments for tool "bash": {call["argumentsError"]}'
        args = call.get("arguments", {})
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except ValueError as exc:
                return f'Invalid arguments for tool "bash": {exc}'
        if not isinstance(args, dict):
            error = f"root: expected object, got {_js_type(args)}"
        elif "command" not in args:
            error = "command: missing"
        elif isinstance(args["command"], (dict, list)):
            error = f"command: expected string, got {_js_type(args['command'])}"
        else:
            cmd = args["command"]
            if not isinstance(cmd, str):
                cmd = json.dumps(cmd)
            try:
                return _pi_bash(self.runner, cmd, self.pi_timeout)
            except subprocess.TimeoutExpired:
                return format_pi_bash_result(124, f"[command timed out after {self.pi_timeout}s]")
            except (OSError, ValueError, subprocess.SubprocessError):
                return format_pi_bash_result(127, "[exec error: bash failed]")
        return f'Validation failed for tool "bash":\n  - {error}\n\nReceived arguments:\n' + json.dumps(
            args, indent=2, ensure_ascii=False
        )

    def turn(
        self, assistant_text: str, tool_calls: list[dict] | None = None, *, finish_reason="stop"
    ) -> TurnResult:
        if self.runner is None or self.result is not None:
            raise RuntimeError("no open episode")
        self.mode = "pi_bash"
        self.turns += 1
        messages = []
        if finish_reason in ("error", "aborted") or (finish_reason == "length" and not tool_calls):
            termination = finish_reason
        elif not tool_calls:
            self.runner.final_answer = assistant_text
            return TurnResult([], True, "stop", self.verify().reward)
        else:
            for call in tool_calls:
                text = self._pi_call(call.get("function", call), finish_reason)
                messages.append({"role": "tool", "tool_call_id": call.get("id", ""), "content": text})
            if self.turns < self.pi_max_turns:
                return TurnResult(messages)
            termination = "truncated"
        self.result = VerifyResult(self.task.task_id, 0.0, False)
        return TurnResult(messages, True, termination)

    def _act(self, action):
        call = action.get("function", action)
        name = call.get("name", call.get("tool"))
        args = call.get("arguments", call.get("input", call))
        if isinstance(args, str):
            args = json.loads(args)
        if not isinstance(args, dict):
            raise ValueError("invalid arguments")
        if name == "submit":
            self.runner.final_answer = args.get("answer", args.get("final_answer"))
            return "Submitted.", True
        if name == "bash":
            cmd = args.get("command", args.get("cmd"))
            if not isinstance(cmd, str) or len(cmd.encode()) > 65536:
                raise ValueError("invalid command")
            rc, out, err = self.runner.exec(cmd, timeout=self.timeout)
            return f"exit {rc}\n{out}\n{err}", False
        path = args["path"]
        if not isinstance(path, str) or not path or "\x00" in path:
            raise ValueError("invalid path")
        if name == "read_file":
            return self.runner.read_file(path), False
        if (
            name == "write_file"
            and isinstance(args["content"], str)
            and len(args["content"].encode()) <= 262144
        ):
            self.runner.write_file(path, args["content"])
            return "Written.", False
        raise ValueError("invalid action")

    def step(self, action) -> StepResult:
        if self.mode == "pi_bash":
            raise RuntimeError("use turn for pi_bash")
        if self.runner is None or self.result is not None:
            raise RuntimeError("no open episode")
        self.turns += 1
        try:
            observation, submitted = self._act(action)
        except (ValueError, KeyError, TypeError, AttributeError, OSError, subprocess.SubprocessError):
            observation, submitted = "Invalid action or tool failed.", False
        truncated = not submitted and self.turns >= self.max_turns
        reward = self.verify().reward if submitted or truncated else 0.0
        return StepResult(clip(observation), reward, submitted, truncated, {"turn": self.turns})

    def verify(self) -> VerifyResult:
        """Terminal and idempotent. Return only the public binary verdict."""
        if self.runner is None:
            raise RuntimeError("episode closed")
        if self.result is None:
            # Close the action channel before invoking private assertions, even on failure.
            self.result = VerifyResult(self.task.task_id, 0.0, False)
            if hasattr(self.runner, "stop_agent_processes") and self.runner.stop_agent_processes():
                return self.result
            changed = self.task.expect_no_mutation and (
                self.runner.diff_user_tree() or self.runner.scratch_changed()
            )
            if not changed:
                verdict = self.generator.verify(self.task, self.runner)
                ok = bool(
                    verdict.task_id == self.task.task_id
                    and verdict.passed
                    and verdict.preservation_ok
                    and verdict.integrity_ok
                    and not verdict.unwanted_mutation
                    and self.runner.verify_omarchy_integrity()
                )
                self.result = VerifyResult(self.task.task_id, float(ok), ok)
        return self.result

    def close(self):
        if self.runner is not None:
            box, self.runner = self.runner, None
            self.pool.release(box)

    def as_gymnasium(self, env_family, tier=1):
        """Gymnasium adapter with JSON tool calls and UTF-8 observations."""
        import gymnasium as gym

        env = self

        class TextSpace(gym.Space):
            def contains(self, x):
                return isinstance(x, str)

            def sample(self, mask=None):
                return '{"name":"submit","arguments":{}}'

        class Adapter(gym.Env):
            action_space, observation_space = TextSpace(), TextSpace()

            def reset(self, *, seed=None, options=None):
                super().reset(seed=seed)
                if seed is None:
                    low, high = (100000, 2**31) if env.gate.split == "train" else (10000, 100000)
                    seed = int(self.np_random.integers(low, high))
                return env.reset(env_family, seed, (options or {}).get("tier", tier))

            def step(self, action):
                if isinstance(action, str):
                    try:
                        action = json.loads(action)
                    except ValueError:
                        action = {}
                return astuple(env.step(action))

            def close(self):
                env.close()

        return Adapter()
