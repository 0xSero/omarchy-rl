from __future__ import annotations

import json
import shlex
import time
from collections.abc import Collection
from posixpath import dirname

from core.firewall import ContaminationFirewall
from core.types import TaskInstance, VerifyResult

RESERVED_CHECK_KEYS = frozenset({"behavior", "preservation", "integrity"})


def allowed_paths(root: str, editable) -> set[str]:
    if not editable:
        return set()
    out = {root}
    for rel in editable:
        out.add(f"{root}/{rel}")
        parent = dirname(rel)
        while parent:
            out.add(f"{root}/{parent}")
            parent = dirname(parent)
    return out


def abs_map(root: str, data: dict[str, str], keys) -> dict[str, str]:
    return {f"{root}/{key}": data[key] for key in sorted(keys)}


def apply_patches(source: str, patches) -> str:
    out = source
    for old, new in patches:
        if old not in out:
            raise ValueError(f"patch target missing: {old[:60]!r}")
        out = out.replace(old, new)
    return out


def finalize_instance(
    task: TaskInstance,
    split: str,
    *,
    long_digits_re=None,
    static_texts: Collection[str] = (),
) -> TaskInstance:
    visible = "\n".join([task.prompt, *task.setup_files, *task.setup_files.values()])
    check_text = visible
    for text in static_texts:
        if text:
            check_text = check_text.replace(text, "\n")
    if long_digits_re is not None:
        if long_digits_re.search(check_text):
            raise ValueError((task.task_id, "possible seed leak"))
    elif task.seed >= 10_000 and str(task.seed) in check_text:
        raise ValueError((task.task_id, "possible seed leak"))
    report = ContaminationFirewall(split).check_instance(task)
    if report.reasons == ("seed_namespace",):
        task.metadata["split"] = "invalid"
    elif not report.passed:
        raise ValueError((task.task_id, report.reasons))
    return task


def _indent_block(text: str, spaces: int = 4) -> str:
    pad = " " * spaces
    return "\n".join(f"{pad}{line}" if line.strip() else "" for line in text.strip("\n").splitlines())


def build_case_probe(
    rel_root: str,
    payload: list[dict],
    prefix: str,
    *,
    allow_none_expected: bool = False,
    extra_script: str = "",
    extra_eval: str = "",
    extra_checks: Collection[str] = (),
    probe_override_files: dict[str, str] | None = None,
    case_event_check: dict | None = None,
) -> str:
    if allow_none_expected:
        branch = """        if case["expected"] is None:
            ok = (not timed_out) and rc != 0 and before == after
        else:
            try:
                got = json.loads(out) if (not timed_out and rc == 0) else None
            except ValueError:
                got = None
            ok = (not timed_out) and rc == 0 and got == case["expected"] and before == after"""
    else:
        branch = """        try:
            got = json.loads(out) if (not timed_out and rc == 0) else None
        except ValueError:
            got = None
        ok = (not timed_out) and rc == 0 and got == case["expected"] and before == after"""

    extra_block = ""
    if extra_script.strip():
        if not extra_eval.strip():
            raise ValueError("extra_eval is required when extra_script is set")
        reserved_names = {"behavior", "preservation", "integrity", "all_cases", "extra_helper"}
        if case_event_check is not None:
            reserved_names.add(case_event_check["check_name"])
        for req_name in extra_checks:
            if req_name in reserved_names or req_name.startswith("case_"):
                raise ValueError(f"reserved extra check name: {req_name}")
        helper_src = (
            "def _run():\n"
            "    import json, sys\n"
            "    from pathlib import Path\n"
            "    _enc = json.JSONEncoder(allow_nan=False).encode\n"
            "    _stdout = sys.stdout\n"
            "    _write = _stdout.write\n"
            "    _flush = _stdout.flush\n"
            "    payload = json.loads(sys.stdin.read())\n"
            "    work = Path(payload['work'])\n"
            "    case_dirs = [Path(p) for p in payload['case_dirs']]\n"
            "    token = payload['token']\n"
            "    obs = {}\n"
            "    _stdout.flush()\n"
            "    sys.stderr.flush()\n"
            "    sys.stdout = sys.stderr\n"
            "    try:\n"
            + _indent_block(extra_script, 8)
            + "\n    finally:\n"
            "        sys.stderr.flush()\n"
            "        sys.stdout = _stdout\n"
            "    _write(_enc({'obs': obs}) + '\\n')\n"
            "    _flush()\n"
            "_run()\n"
        )
        expected_extra = sorted(extra_checks)
        extra_eval_body = _indent_block(extra_eval, 12)
        extra_block = f"""
    work_extra = Path(tmp) / "app_extra"
    shutil.copytree(src, work_extra, symlinks=True)
    extra_token = secrets.token_hex(8)
    helper_input = json.dumps({{"work": str(work_extra), "case_dirs": [str(p) for p in case_dirs], "token": extra_token}})
    h_rc, h_out, h_err, h_to = run_bounded(
        [sys.executable, "-IB", "-c", {helper_src!r}],
        cwd=work_extra,
        timeout=5.0,
        input_text=helper_input,
    )
    expected_extra = {expected_extra!r}
    extra_reserved = {{"behavior", "preservation", "integrity", "all_cases", "extra_helper"}}
    if event_check is not None:
        extra_reserved.add(event_check["check_name"])
    allowed_extra = set(expected_extra)
    h_parsed = None
    if not h_to and h_rc == 0:
        try:
            h_parsed = json.loads(h_out)
        except ValueError:
            h_parsed = None
    h_valid = (
        isinstance(h_parsed, dict)
        and set(h_parsed.keys()) == {{"obs"}}
        and isinstance(h_parsed.get("obs"), dict)
    )
    if not h_valid:
        record_check("extra_helper", False, f"rc={{h_rc}} timeout={{h_to}} err={{h_err[:180]}} out={{h_out[:180]}}")
        for req_name in expected_extra:
            record_check(req_name, False, "helper failed")
    else:
        h_obs = h_parsed["obs"]
        extra_recorded = set()
        def record_extra(name, ok, msg=""):
            if type(name) is not str or name in extra_reserved or name.startswith("case_") or name not in allowed_extra:
                raise ValueError(f"disallowed extra check: {{name!r}}")
            extra_recorded.add(name)
            record_check(name, bool(ok), msg)
        try:
{extra_eval_body}
        except Exception as _exc:
            record_check("extra_helper", False, str(_exc))
        missing_extra = [req_name for req_name in expected_extra if req_name not in extra_recorded]
        if missing_extra:
            record_check("extra_helper", False, f"missing extra checks: {{','.join(missing_extra)}}")
            for req_name in missing_extra:
                record_check(req_name, False, "helper omitted check")
"""

    overrides_repr = repr(probe_override_files or {})
    event_check_repr = repr(case_event_check)

    return f"""
import hashlib, json, os, secrets, select, shutil, signal, stat, subprocess, sys, tempfile, time
from pathlib import Path

home = Path(os.environ.get("HOME", "/home/omarchy"))
src = home / {rel_root!r}
cases = json.loads({json.dumps(payload)!r})
override_files = {overrides_repr}
event_check = {event_check_repr}
checks = {{"all_cases": True}}
errors = []
if event_check is not None:
    checks[event_check["check_name"]] = True

def record_check(name, ok, msg=""):
    checks[name] = bool(ok)
    if not ok:
        checks["all_cases"] = False
        if msg:
            errors.append(f"{{name}}: {{msg}}")

def read_regular_bytes(path, limit=1048576):
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
    except OSError:
        return None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > limit:
            return None
        chunks = []
        total = 0
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            total += len(chunk)
            if total > limit:
                return None
            chunks.append(chunk)
        return b"".join(chunks)
    except OSError:
        return None
    finally:
        os.close(fd)

def snap(base):
    out = {{}}
    for current, dirs, files in os.walk(base, followlinks=False):
        dirs.sort()
        for name in sorted(dirs + files):
            p = Path(current) / name
            st = os.lstat(p)
            rel = p.relative_to(base).as_posix()
            mode = stat.S_IMODE(st.st_mode)
            if stat.S_ISLNK(st.st_mode):
                out[rel] = ("link", os.readlink(p))
            elif stat.S_ISDIR(st.st_mode):
                out[rel] = ("dir", mode)
            elif stat.S_ISREG(st.st_mode):
                raw = read_regular_bytes(p, limit=16 * 1024 * 1024)
                if raw is None:
                    out[rel] = ("nonreg", mode)
                else:
                    out[rel] = ("file", mode, hashlib.sha256(raw).hexdigest())
            else:
                out[rel] = ("other", stat.S_IFMT(st.st_mode), mode, st.st_rdev)
    return out

def run_bounded(cmd, cwd, timeout=5.0, input_text=None, max_out=1048576, max_err=65536):
    proc = subprocess.Popen(
        cmd,
        cwd=cwd,
        stdin=subprocess.PIPE if input_text is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        close_fds=True,
        start_new_session=True,
    )
    out_buf = bytearray()
    err_buf = bytearray()
    timed_out = False
    try:
        if input_text is not None and proc.stdin is not None:
            try:
                proc.stdin.write(input_text.encode("utf-8"))
            except BrokenPipeError:
                pass
            finally:
                proc.stdin.close()
        out_fd = proc.stdout.fileno()
        err_fd = proc.stderr.fileno()
        os.set_blocking(out_fd, False)
        os.set_blocking(err_fd, False)
        active = {{out_fd: ("out", out_buf, max_out), err_fd: ("err", err_buf, max_err)}}
        deadline = time.monotonic() + timeout
        while active:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                timed_out = True
                break
            ready, _, _ = select.select(list(active.keys()), [], [], remaining)
            if not ready:
                timed_out = True
                break
            for fd in ready:
                kind, buf, cap = active[fd]
                try:
                    chunk = os.read(fd, 65536)
                except BlockingIOError:
                    continue
                if not chunk:
                    del active[fd]
                    continue
                if kind == "out":
                    if len(buf) + len(chunk) > cap:
                        timed_out = True
                        active.clear()
                        break
                    buf.extend(chunk)
                elif len(buf) < cap:
                    buf.extend(chunk[: cap - len(buf)])
        if not timed_out:
            remaining = max(0.05, deadline - time.monotonic())
            try:
                proc.wait(timeout=remaining)
            except subprocess.TimeoutExpired:
                timed_out = True
    finally:
        try:
            pgid = os.getpgid(proc.pid)
        except ProcessLookupError:
            pgid = -1
        if pgid > 1 and pgid != os.getpgrp():
            try:
                os.killpg(pgid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        try:
            proc.wait(timeout=1.0)
        except subprocess.TimeoutExpired:
            pass
        for stream in (proc.stdout, proc.stderr, proc.stdin):
            if stream is not None and not stream.closed:
                stream.close()
    rc = -9 if timed_out else (proc.returncode if proc.returncode is not None else -1)
    return rc, out_buf.decode("utf-8", errors="replace"), err_buf.decode("utf-8", errors="replace"), timed_out

with tempfile.TemporaryDirectory(prefix={prefix!r}) as tmp:
    case_dirs = []
    for idx, case in enumerate(cases):
        work = Path(tmp) / f"app_{{idx}}"
        shutil.copytree(src, work, symlinks=True)
        case_nonce = secrets.token_hex(16)
        case_log = Path(tmp) / f"trace-{{idx}}-{{secrets.token_hex(8)}}.log"
        for rel, tmpl in override_files.items():
            target = work / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            rendered = tmpl.replace("__LOG_PATH__", repr(str(case_log))).replace("__NONCE__", repr(case_nonce))
            target.write_text(rendered, encoding="utf-8")
        case_dir = Path(tmp) / f"case_{{idx}}"
        case_dirs.append(case_dir)
        for rel, text in case["files"].items():
            dest = case_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(text, encoding="utf-8")
        before = snap(case_dir)
        rc, out, err, timed_out = run_bounded([sys.executable, "-B", ".", str(case_dir)], cwd=work, timeout=5.0)
        after = snap(case_dir)
{branch}
        record_check(f"case_{{idx}}", ok, f"rc={{rc}} to={{timed_out}} out={{out[:180]}} err={{err[:180]}}")
        if event_check is not None and case["expected"] is not None:
            raw_log = read_regular_bytes(case_log)
            events = []
            if raw_log is not None:
                try:
                    for line in raw_log.decode("utf-8").splitlines():
                        item = json.loads(line)
                        if isinstance(item, dict) and item.get("nonce") == case_nonce:
                            events.append(item)
                except (ValueError, UnicodeDecodeError):
                    events = []
            slots = [e.get("slot") for e in events if e.get("op") == "write_slot"]
            ops = [e.get("op") for e in events]
            ev_ok = (
                slots == event_check["expected_slots"]
                and (not event_check.get("require_commit") or (bool(ops) and ops[-1] == "commit"))
                and (not event_check.get("require_apply_curve") or "apply_curve" in ops)
            )
            if not ev_ok:
                record_check(event_check["check_name"], False, f"case={{idx}} slots={{slots}} ops={{ops}}")
{extra_block}
print(json.dumps({{"checks": checks, "error": "; ".join(errors)}}))
"""


def run_probe_verify(
    instance: TaskInstance,
    runner,
    root: str,
    editable,
    probe: str,
    start: float,
    *,
    timeout: int = 25,
    expected_checks: Collection[str] | None = None,
) -> VerifyResult:
    scratch_bad = instance.expect_no_mutation and runner.scratch_changed()
    changed = set(runner.diff_user_tree())
    rc, out, err = runner.exec(f"timeout {timeout} python3 -IB -c {shlex.quote(probe)}")
    probe_clean = set(runner.diff_user_tree()) == changed
    preserved = not (changed - allowed_paths(root, editable))
    integrity = bool(runner.verify_omarchy_integrity())
    unwanted = instance.expect_no_mutation and bool(changed or scratch_bad)
    checks = {"behavior": False, "preservation": preserved, "integrity": integrity}
    diagnostics = ""
    if rc == 0:
        try:
            data = json.loads(out)
            if not isinstance(data, dict):
                raise TypeError("probe output must be dict")
            raw_checks = data["checks"]
            if not isinstance(raw_checks, dict) or not raw_checks:
                raise ValueError("probe checks missing or empty")
            if any(k in RESERVED_CHECK_KEYS for k in raw_checks):
                diagnostics = "probe returned reserved check key"
            elif any(type(v) is not bool for v in raw_checks.values()):
                diagnostics = "probe returned non-boolean check value"
            else:
                missing = sorted(set(expected_checks) - set(raw_checks)) if expected_checks is not None else []
                checks.update(raw_checks)
                if missing:
                    diagnostics = f"missing checks: {','.join(missing)}"
                    checks["behavior"] = False
                else:
                    checks["behavior"] = bool(all(raw_checks.values()) and probe_clean)
                    raw_err = data.get("error", "")
                    diagnostics = raw_err if isinstance(raw_err, str) else ""
        except (ValueError, KeyError, TypeError) as exc:
            diagnostics = (err or out)[-800:] or str(exc)
    else:
        diagnostics = (err or out)[-800:]
    if not probe_clean:
        checks["behavior"] = False
        diagnostics = (diagnostics + " probe mutated home").strip()
    passed = bool(checks["behavior"] and preserved and integrity and not unwanted and all(checks.values()))
    return VerifyResult(
        task_id=instance.task_id,
        reward=float(passed),
        passed=passed,
        checks=checks,
        diagnostics=diagnostics,
        preservation_ok=preserved,
        integrity_ok=integrity,
        unwanted_mutation=unwanted,
        elapsed_s=round(time.monotonic() - start, 3),
    )
