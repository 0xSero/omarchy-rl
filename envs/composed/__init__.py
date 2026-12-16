"""Independent stage mutations with the existing behavioral sandbox verifier."""

import random

from core.firewall import ContaminationFirewall
from core.types import TaskInstance
from envs import _mutators as mutations
from envs._sampling import _draw, is_healthy
from envs.github_prs._wave2 import SymptomRepair, _LONG_DIGITS


class Cascade(SymptomRepair):
    """Each stage offers mutually exclusive faults in a distinct script."""

    def scene(self, seed, tier):
        if tier not in self.supported_tiers:
            raise ValueError("unsupported tier")
        key = _draw(self.env_family, seed, tier, b"cascade").hex()
        files = self.workspace(random.Random(key + "/workspace"))
        files.update(mutations.distractors(random.Random(key + "/decoys"), tier, taken=files))
        # The generic chain caps at three. Draw exactly one variant per selected stage.
        rng = random.Random(key + "/chain")
        faults = [rng.choice(stage) for stage in rng.sample(self.stages, tier)]
        world = dict(editable={stage[0].path for stage in self.stages})
        return key, world, files, faults, self.root, None

    def generate(self, seed, tier=1):
        _, world, files, drawn, root, _ = self.scene(seed, tier)
        healthy = is_healthy(self.env_family, seed, tier)
        faults = [] if healthy else drawn
        setup = mutations.compose(files, faults)

        def absolute(contents, paths):
            return {f"{root}/{p}": contents[p] for p in sorted(paths)}

        # Fully overwrite all affected stages so controls work from either
        # the starter or the reference, even when run back to back.
        affected = {m.path for m in faults}
        controls = [
            dict(name="residual:" + m.name, files=absolute(m.apply(files), affected), script="")
            for m in faults
        ]
        if faults:
            # Even a one-fault starter gets a distinct plausible failed repair.
            other = next(
                m for stage in self.stages for m in stage if m.path == faults[0].path and m != faults[0]
            )
            controls.insert(
                0,
                dict(name="wrong_fix:" + other.name, files=absolute(other.apply(files), affected), script=""),
            )
        split = "train" if seed >= 100000 else "val"
        task = TaskInstance(
            self.env_family,
            seed,
            tier,
            f"{self.env_family}:t{tier}:s{seed}",
            f"{self.symptom} In {root}, run `{self.preview}` to inspect the result. "
            "Fix the local scripts if needed. If everything works, leave all files untouched.",
            setup_files=absolute(setup, setup),
            setup_script=self.setup(world, root),
            reference_files=absolute(files, affected),
            flawed_controls=controls,
            metadata=dict(
                root=root,
                split=split,
                params=dict(faults=[m.name for m in faults], editable=sorted(world["editable"])),
            ),
            expect_no_mutation=healthy,
        )
        visible = "\n".join([task.prompt, *task.setup_files, *task.setup_files.values()])
        if _LONG_DIGITS.search(visible):
            raise ValueError((task.task_id, "possible seed leak"))
        report = ContaminationFirewall(split).check_instance(task)
        if report.reasons == ("seed_namespace",):
            task.metadata["split"] = "invalid"
        elif not report.passed:
            raise ValueError((task.task_id, report.reasons))
        return task
