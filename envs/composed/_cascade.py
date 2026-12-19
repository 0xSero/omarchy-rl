from __future__ import annotations

import random
import time

from core.types import TaskInstance, VerifyResult
from envs._local_probe import abs_map, build_case_probe, finalize_instance, run_probe_verify
from envs._sampling import _draw, is_healthy, opaque_tag


class CascadeEnvBase:
    env_family: str = ""
    description: str = ""
    supported_tiers = (1, 2, 3, 4)

    _draw_salt: bytes = b""
    _root_prefix: str = ""
    _probe_prefix: str = ""
    _good_files: dict[str, str] = {}
    _stage_order: tuple[str, ...] = ()
    _variants: dict[str, tuple[tuple[str, str], ...]] = {}
    _prompt_body: str = ""
    _allow_none_expected: bool = False
    _extra_script: str = ""
    _extra_eval: str = ""
    _extra_checks: tuple[str, ...] = ()
    _probe_override_files: dict[str, str] | None = None
    _case_event_check: dict | None = None
    _long_digits_re = None
    _static_seed_texts: tuple[str, ...] = ()

    def _build_cases(self, rng: random.Random) -> list[tuple[dict[str, str], dict | None]]:
        raise NotImplementedError

    def _decoy_entry(self, idx: int) -> tuple[str, str]:
        raise NotImplementedError

    def _scene(self, seed: int, tier: int):
        if tier not in self.supported_tiers:
            raise ValueError("unsupported tier")
        key = _draw(self.env_family, seed, tier, self._draw_salt).hex()
        rng = random.Random(key)
        tag = opaque_tag(self.env_family, seed, tier)
        root = f"/home/omarchy/{self._root_prefix}-{tag}"
        demo_case, _ = self._build_cases(random.Random(key + "/demo"))[0]
        good = dict(self._good_files)
        for rel, content in demo_case.items():
            good[f"demo/{rel}"] = content
        for idx in range(tier):
            d_path, d_text = self._decoy_entry(idx)
            good[d_path] = d_text
        faults = []
        for path in self._stage_order[:tier]:
            name, code = rng.choice(self._variants[path])
            faults.append((path, name, code))
        return key, root, good, faults

    def generate(self, seed: int, tier: int = 1) -> TaskInstance:
        _, root, good, faults = self._scene(seed, tier)
        healthy = is_healthy(self.env_family, seed, tier)
        active_faults = [] if healthy else faults
        setup = dict(good)
        for path, _, code in active_faults:
            setup[path] = code
        affected = [path for path, _, _ in active_faults]
        if healthy:
            first_stage = self._stage_order[0]
            controls = [
                {"name": "unwanted_edit", "files": {f"{root}/{first_stage}": setup[first_stage] + "\n"}, "script": ""}
            ]
        else:
            controls = []
            first_path, first_name, _ = active_faults[0]
            alt_name, alt_code = next(item for item in self._variants[first_path] if item[0] != first_name)
            wrong = dict(good)
            wrong[first_path] = alt_code
            controls.append({"name": f"wrong_fix:{alt_name}", "files": abs_map(root, wrong, affected), "script": ""})
            for path, name, code in active_faults:
                residual = dict(good)
                residual[path] = code
                controls.append({"name": f"residual:{name}", "files": abs_map(root, residual, affected), "script": ""})
        protected = sorted(k for k in good if k not in self._stage_order)
        split = "train" if seed >= 100_000 else "val"
        task = TaskInstance(
            env_family=self.env_family,
            seed=seed,
            tier=tier,
            task_id=f"{self.env_family}:t{tier}:s{seed}",
            prompt=self._prompt_body.format(root=root),
            setup_files=abs_map(root, setup, setup.keys()),
            setup_script="",
            reference_files={} if healthy else abs_map(root, good, affected),
            flawed_controls=controls,
            metadata={
                "root": root,
                "split": split,
                "protected": protected,
                "params": {"editable": sorted(self._stage_order), "faults": [n for _, n, _ in active_faults]},
            },
            expect_no_mutation=healthy,
        )
        return finalize_instance(task, split, long_digits_re=self._long_digits_re, static_texts=self._static_seed_texts)

    def verify(self, instance: TaskInstance, runner) -> VerifyResult:
        start = time.monotonic()
        key, root, _, _ = self._scene(instance.seed, instance.tier)
        if root != instance.metadata["root"]:
            raise ValueError("instance root mismatch")
        rel_root = root.removeprefix("/home/omarchy/")
        cases = self._build_cases(random.Random(key + "/verify"))
        payload = [{"files": files, "expected": expected} for files, expected in cases]
        editable = [] if instance.expect_no_mutation else list(self._stage_order)
        expected_checks = ["all_cases", *(f"case_{i}" for i in range(len(payload))), *self._extra_checks]
        if self._case_event_check is not None:
            expected_checks.append(self._case_event_check["check_name"])
        probe = build_case_probe(
            rel_root,
            payload,
            self._probe_prefix,
            allow_none_expected=self._allow_none_expected,
            extra_script=self._extra_script,
            extra_eval=self._extra_eval,
            extra_checks=self._extra_checks,
            probe_override_files=self._probe_override_files,
            case_event_check=self._case_event_check,
        )
        return run_probe_verify(instance, runner, root, editable, probe, start, expected_checks=expected_checks)
