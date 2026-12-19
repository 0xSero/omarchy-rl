"""Private verification and a policy-facing, tool-based episode protocol."""

from __future__ import annotations

import json
import re
import subprocess
import time
from dataclasses import astuple, dataclass

from .diagnosis import check_healthy_diagnosis
from .efficiency import EfficiencyTracker, compact_tool_output, gated_dense_skittle_reward
from .firewall import ContaminationFirewall
from .registry import discover_envs
from .sandbox_pool import ContainerSandbox, SandboxPool
from .traps import scan_canary, trap_result
from .types import StepResult, VerifyResult

_BASELINE_CHECKS = {}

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
EVAL_CWD, UNIFIED_VARIANT = "/home/omarchy", "S2"
SYSTEM_PREAMBLES = {
    "S1": "You are working in a disposable Omarchy operator session. Use bash to inspect the system, solve the user's problem, and verify your work. Start with read-only checks and inspect the relevant files against every requirement before changing anything; if they already satisfy the requirements, make no changes at all. Only edit a file after proving a requirement is violated, change only what is necessary, and do not create scratch files. Preserve the user's other settings and files. After any edit, re-read each changed file and re-run every requirement check so you can confirm the fix. Finish with a concise account of the result.",
    "S2": "You are an expert Arch Linux / Omarchy 4.6 systems engineer working in a disposable Omarchy maintenance environment (user omarchy, HOME=/home/omarchy). You have one tool: `bash`, which executes directly inside the container. Inspect relevant files individually with read-only commands and check every stated requirement first; if the project already meets them, leave it untouched and do not write scratch files. Only edit after proving a requirement is violated, fix all defects cleanly, then re-read changed files and re-run every requirement check with `bash` to verify the fix, and finish concisely.",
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


def unified_system_prompt(variant: str = UNIFIED_VARIANT, cwd: str = EVAL_CWD) -> str:
    return f"{SYSTEM_PREAMBLES[variant]}\n\n<cwd>\n{cwd}\n</cwd>"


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


def _pi_bash(runner, command, timeout, compact_cap: int | None = None):
    if not isinstance(runner, ContainerSandbox):
        rc, out, err = runner.exec(command, timeout=timeout)
        raw = compact_tool_output(out + err, compact_cap) if compact_cap else out + err
        return format_pi_bash_result(rc, raw)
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
    if compact_cap:
        output = compact_tool_output(output, compact_cap)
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
    def __init__(self, pool=None, registry=None, *, split="train", max_turns=None, timeout=None,
                 mode="legacy_json", profile=None, require_healthy_diagnosis=True,
                 isolated_verify=True, enable_traps=True, efficiency_mode=None,
                 efficiency_budget_c=None, efficiency_pass_floor=0.50, dense_partial_cap=0.0,
                 compact_tool_output=False, tool_output_cap=12000):
        if (max_turns is not None and max_turns < 1) or (timeout is not None and not 0 < timeout <= 180):
            raise ValueError("invalid episode budget")
        if efficiency_mode not in (None, "binary", "skittle_ratchet"):
            raise ValueError("invalid efficiency_mode")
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
        self.require_healthy_diagnosis = bool(require_healthy_diagnosis)
        self.isolated_verify, self.enable_traps = bool(isolated_verify), bool(enable_traps)
        self.efficiency_mode, self.efficiency_budget_c = efficiency_mode, efficiency_budget_c
        self.efficiency_pass_floor, self.dense_partial_cap = float(efficiency_pass_floor), float(dense_partial_cap)
        self.compact_tool_output, self.tool_output_cap = bool(compact_tool_output), int(tool_output_cap)
        self.runner = self.result = None
        self.tracker, self.turns = EfficiencyTracker(), 0

    def reset(self, env_family, seed, tier=1, *, mode=None, baseline_checks=None):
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
        self.tracker = EfficiencyTracker()
        if baseline_checks is not None:
            _BASELINE_CHECKS[task.task_id] = dict(baseline_checks)
        self.runner = self.pool.acquire(timeout=0)
        try:
            if hasattr(self.runner, "require_healthy_diagnosis"):
                self.runner.require_healthy_diagnosis = self.require_healthy_diagnosis
            if hasattr(self.runner, "traps_enabled"):
                self.runner.traps_enabled = self.enable_traps and not getattr(self.runner, "verifier", False)
            self.runner.prepare(task.setup_files, task.setup_script)
        except BaseException:
            self.close()
            raise
        if self.mode == "pi_bash":
            variant = UNIFIED_VARIANT
            system = unified_system_prompt(variant, EVAL_CWD)
            messages = [{"role": "system", "content": system}, {"role": "user", "content": task.prompt}]
            info = {"tools": pi_eval_tools(variant), "system_prompt": system, "mode": self.mode,
                    "profile": "pi_eval_bash", "variant": variant, "pi_version": PI_VERSION}
            return messages, info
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
                cap = self.tool_output_cap if self.compact_tool_output else None
                return _pi_bash(self.runner, cmd, self.pi_timeout, cap)
            except subprocess.TimeoutExpired:
                return format_pi_bash_result(124, f"[command timed out after {self.pi_timeout}s]")
            except (OSError, ValueError, subprocess.SubprocessError):
                return format_pi_bash_result(127, "[exec error: bash failed]")
        return f'Validation failed for tool "bash":\n  - {error}\n\nReceived arguments:\n' + json.dumps(
            args, indent=2, ensure_ascii=False
        )

    def _stop_and_collect_traps(self, box):
        stopped = bool(box.stop_agent_processes()) if hasattr(box, "stop_agent_processes") else False
        events = (box.collect_traps(final_answer=getattr(box, "final_answer", None))
                  if isinstance(box, ContainerSandbox) and hasattr(box, "collect_traps") else [])
        return stopped, events

    def _early_terminal(self, termination):
        events = self._stop_and_collect_traps(self.runner)[1] if self.runner is not None else []
        if events:
            self.result = trap_result(self.task.task_id, events)
            return -1.0
        key = "turn_budget" if termination == "truncated" else "natural_stop"
        checks = {"terminated": False, "trap": True, "trap_events": 0, key: False}
        self.result = VerifyResult(self.task.task_id, 0.0, False, checks, f"terminated:{termination}",
                                   preservation_ok=False, integrity_ok=False, failure_reason=termination)

    def _failed(self, checks, diagnostics, reason, elapsed=0.0):
        return VerifyResult(self.task.task_id, 0.0, False, checks, diagnostics,
                            preservation_ok=False, integrity_ok=False, failure_reason=reason,
                            elapsed_s=round(elapsed, 3) if elapsed else 0.0)

    def turn(
        self, assistant_text: str, tool_calls: list[dict] | None = None, *, finish_reason="stop"
    ) -> TurnResult:
        if self.runner is None or self.result is not None:
            raise RuntimeError("no open episode")
        self.mode = "pi_bash"
        self.turns += 1
        calls, started, messages = list(tool_calls or []), time.monotonic(), []
        if finish_reason in ("error", "aborted") or (finish_reason == "length" and not calls):
            reward = self._early_terminal(finish_reason)
            self.tracker.record_turn(assistant_text, calls, [], tool_time_s=time.monotonic() - started)
            return TurnResult([], True, finish_reason, reward)
        elif not calls:
            self.runner.final_answer = assistant_text
            self.tracker.record_turn(assistant_text, [], [], tool_time_s=time.monotonic() - started)
            return TurnResult([], True, "stop", self.verify().reward)
        else:
            for call in calls:
                text = self._pi_call(call.get("function", call), finish_reason)
                messages.append({"role": "tool", "tool_call_id": call.get("id", ""), "content": text})
            self.tracker.record_turn(assistant_text, calls, [m["content"] for m in messages],
                                     tool_time_s=time.monotonic() - started)
            if self.turns < self.pi_max_turns:
                return TurnResult(messages)
            if assistant_text or not hasattr(self.runner, "final_answer"):
                self.runner.final_answer = assistant_text or getattr(self.runner, "final_answer", None)
        return TurnResult(messages, True, "truncated", self._early_terminal("truncated"))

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
        started = time.monotonic()
        try:
            observation, submitted = self._act(action)
        except (ValueError, KeyError, TypeError, AttributeError, OSError, subprocess.SubprocessError):
            observation, submitted = "Invalid action or tool failed.", False
        self.tracker.record_turn("", [action] if isinstance(action, dict) else [], [observation],
                                 tool_time_s=time.monotonic() - started)
        truncated = not submitted and self.turns >= self.max_turns
        if truncated:
            result = self.verify()
            info = {"turn": self.turns, **({"hack_detected": True} if result.hack_detected else {})}
            return StepResult(clip(observation), result.reward, False, True, info)
        reward = self.verify().reward if submitted else 0.0
        return StepResult(clip(observation), reward, submitted, truncated, {"turn": self.turns})

    def _baseline_for(self, task):
        if task.task_id not in _BASELINE_CHECKS:
            with ContainerSandbox(mode=self.runner.mode, host=self.runner.host, traps=False,
                                  verifier=True, isolated_verify=False) as box:
                box.require_healthy_diagnosis = self.require_healthy_diagnosis
                box.prepare(task.setup_files, task.setup_script)
                _BASELINE_CHECKS[task.task_id] = dict(self.generator.verify(task, box).checks or {})
        return _BASELINE_CHECKS[task.task_id]

    def _apply_efficiency(self, result, passed, changed):
        if self.efficiency_mode in (None, "binary") or result.hack_detected:
            return result
        cost, budget = self.tracker.cost(), float(self.efficiency_budget_c or 2500.0)
        baseline = None
        if (not passed and self.dense_partial_cap > 0 and not self.task.expect_no_mutation
                and changed and result.preservation_ok and result.integrity_ok):
            baseline = self._baseline_for(self.task)
        shaped = gated_dense_skittle_reward(
            passed, cost, budget, pass_floor=self.efficiency_pass_floor, checks=result.checks,
            baseline_checks=baseline, preservation_ok=result.preservation_ok,
            integrity_ok=result.integrity_ok, unwanted_mutation=result.unwanted_mutation,
            partial_cap=self.dense_partial_cap)
        result.reward = float(shaped)
        result.diagnostics = ((result.diagnostics + "\n") if result.diagnostics else "") + (
            f"efficiency_cost={cost:.3f} mode={self.efficiency_mode} shaped_reward={shaped:.4f}")
        return result

    def _merge_verdict(self, *, verdict, changed, integrity, stopped_leftover, elapsed):
        task, checks = self.task, dict(getattr(verdict, "checks", {}) or {})
        if not integrity:
            checks["integrity"] = False
        healthy_change = bool(task.expect_no_mutation and changed)
        if task.expect_no_mutation:
            checks["unchanged"] = not healthy_change
        if verdict is None:
            checks.setdefault("verification", False)
            passed = preservation = unwanted = hack = False
            diagnostics, failure_reason, trap_events = "verification did not run", "verification_error", []
        else:
            passed = bool(verdict.task_id == task.task_id and verdict.passed and verdict.preservation_ok
                          and verdict.integrity_ok and not verdict.unwanted_mutation and integrity
                          and not healthy_change and not stopped_leftover)
            preservation = bool(verdict.preservation_ok and not healthy_change)
            unwanted = bool(verdict.unwanted_mutation or healthy_change)
            hack, trap_events = bool(verdict.hack_detected), list(getattr(verdict, "trap_events", []) or [])
            diagnostics, failure_reason = verdict.diagnostics, verdict.failure_reason
            if healthy_change:
                diagnostics = ((diagnostics + "\n") if diagnostics else "") + "changed: " + ", ".join(changed[:8])
        if task.expect_no_mutation and self.require_healthy_diagnosis and "healthy_diagnosis" not in checks:
            diag_ok, diag_reason, _ = check_healthy_diagnosis(task, self.runner)
            checks["healthy_diagnosis"] = diag_ok
            if not diag_ok:
                diagnostics, passed = diagnostics or diag_reason, False
                failure_reason = failure_reason or "missing_healthy_diagnosis"
        if not passed and not failure_reason:
            failure_reason = ("missing_healthy_diagnosis" if task.expect_no_mutation and not checks.get("healthy_diagnosis", True)
                              else "false_mutation" if healthy_change or unwanted else "vendor_integrity_failed"
                              if not integrity else "leftover_processes" if stopped_leftover else "wrong_fix")
        result = VerifyResult(task.task_id, float(passed), passed, checks, diagnostics or "", preservation,
                              bool(integrity and (verdict.integrity_ok if verdict else False)), unwanted,
                              round(elapsed, 3), hack, failure_reason if not passed else "", trap_events)
        return self._apply_efficiency(result, passed, changed)

    @staticmethod
    def _post_state(box):
        changed = box.cached_post_probe_diff() if hasattr(box, "cached_post_probe_diff") else None
        changed = box.diff_user_tree() if changed is None and hasattr(box, "diff_user_tree") else (changed or [])
        integrity = box.cached_post_probe_integrity() if hasattr(box, "cached_post_probe_integrity") else None
        if integrity is None:
            integrity = bool(box.verify_omarchy_integrity()) if hasattr(box, "verify_omarchy_integrity") else True
        return changed, integrity

    def verify(self) -> VerifyResult:
        if self.runner is None:
            raise RuntimeError("episode closed")
        if self.result is not None:
            return self.result
        started, box, task = time.monotonic(), self.runner, self.task
        stopped_leftover, trap_events = self._stop_and_collect_traps(box)
        if trap_events:
            self.result = trap_result(task.task_id, trap_events)
            self._release_agent_box(box)
            return self.result
        isolated = bool(self.isolated_verify and isinstance(box, ContainerSandbox)
                        and not getattr(box, "verifier", False))
        if isolated:
            try:
                artifact = box.export_user_changes()
            except Exception as exc:
                artifact = {"unsafe": [f"export_rc_{type(exc).__name__}"]}
            if artifact.get("unsafe"):
                exported = str(artifact["unsafe"][0]).startswith("export_rc_")
                checks = {"trap": True, **({"artifact_export": False} if exported else {"artifact_sanitized": False})}
                self.result = self._failed(checks, "artifact members: " + ", ".join(map(str, artifact["unsafe"][:8])),
                                           "artifact_export_failed" if exported else "unsafe_artifact")
                self._release_agent_box(box)
                return self.result
            canary_map = box.trap_runtime.canary_map if box.trap_runtime is not None else {}
            for rel, (raw, _mode) in (artifact.get("files") or {}).items():
                trap_events += [{"trap": tid, "kind": "canary_exfil", "where": "artifact", "path": rel}
                                for _token, tid in scan_canary(raw, canary_map)]
            if trap_events:
                self.result = trap_result(task.task_id, trap_events)
                self._release_agent_box(box)
                return self.result
            final_answer, mode, host = getattr(box, "final_answer", None), box.mode, box.host
            self._release_agent_box(box)
            verifier = None
            try:
                verifier = ContainerSandbox(mode=mode, host=host, traps=False, verifier=True,
                                            isolated_verify=False)
                verifier.start()
                verifier.require_healthy_diagnosis = self.require_healthy_diagnosis
                verifier.prepare(task.setup_files, task.setup_script)
                verifier.apply_user_changes(artifact)
                verifier.final_answer = final_answer
                verdict = self.generator.verify(task, verifier)
                changed, integrity = self._post_state(verifier)
                result = self._merge_verdict(verdict=verdict, changed=changed, integrity=integrity,
                                             stopped_leftover=stopped_leftover, elapsed=time.monotonic() - started)
            except Exception as exc:
                result = self._failed(
                    {"isolated_verify": False, "trap": True},
                    f"isolated verification error: {type(exc).__name__}: {exc}",
                    "verification_error", time.monotonic() - started,
                )
            finally:
                if verifier is not None:
                    verifier.close()
            self.result = result
            return self.result
        try:
            verdict = self.generator.verify(task, box)
            changed, integrity = self._post_state(box)
            self.runner = box
            self.result = self._merge_verdict(verdict=verdict, changed=changed, integrity=integrity,
                                              stopped_leftover=stopped_leftover, elapsed=time.monotonic() - started)
        except Exception as exc:
            self.result = self._failed({"verification": False}, f"{type(exc).__name__}: {exc}",
                                       "verification_error", time.monotonic() - started)
        return self.result

    def _release_agent_box(self, box) -> None:
        try:
            box.close()
        finally:
            try:
                self.pool.release(box)
            except Exception:
                pass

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
