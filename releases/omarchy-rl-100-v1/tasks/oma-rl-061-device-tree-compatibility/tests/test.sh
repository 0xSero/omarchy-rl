#!/usr/bin/env bash
set -euo pipefail
mkdir -p /logs/verifier
PYTHONPATH="${OMARCHY_GYM_ROOT:-/workspace}" python3 -B - <<'PY'
import json
from pathlib import Path
from core.registry import discover_envs

class LocalRunner:
    def exec(self, cmd: str, user: str = "root", timeout: int = 30):
        import subprocess
        full = cmd if user == "root" else f"su -s /bin/bash {user} -c {cmd!r}"
        p = subprocess.run(["bash", "-lc", full], capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr

spec = json.loads(Path("/tests/verify_spec.json").read_text())
env = discover_envs()[spec["env_family"]]
inst = env.generate(seed=spec["seed"], tier=spec["tier"])
res = env.verify(inst, LocalRunner())
reward = 1.0 if res.passed else 0.0
Path("/logs/verifier/reward.txt").write_text(f"{reward}\n")
Path("/logs/verifier/reward.json").write_text(json.dumps(res.to_dict(), indent=2, sort_keys=True) + "\n")
print(json.dumps({"task_id": res.task_id, "reward": reward, "passed": res.passed}))
PY
