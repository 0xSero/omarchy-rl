"""https://github.com/omacom/omarchy/pull/22135 resolves https://github.com/omacom/omarchy/issues/21942
Merge 4516a7a9ec7c9f1c2448d666dae4a22c13f1e708.
"""

import random
from ._base import Repair


class OptionalMigration(Repair):
    env_family = "optional_tool_migration"
    description = "Plan mandatory installs even after a user removes the optional shim manager."
    origin = ("omacom/omarchy", 22135)

    def owner(self, key):
        rng = random.Random(key.split("/")[0])
        return f"distro-{rng.choice(['edge', 'stable', 'lab'])}-{rng.randrange(10000)}"

    def program(self, key, tier):
        spec = (
            "Jobs are [id,package,manager,owners]. For each queue, return an ordered action log. Skip completed ids. For each new id "
            "emit install:package, then retire:package only for a present manager and a nonempty list of "
            "exclusively distro owners, then mark:id. A missing manager skips cleanup only. "
            "If the manager reports error, stop after install without marking. Never rerun a marked id."
        )
        code = """def run(queue):
    done = set(queue["done"])
    log = []
    for key, package, manager, owners in queue["jobs"]:
        if key in done:
            continue
        log.append("install:" + package)
        if manager == "error":
            break
        if manager == "present" and owners and set(owners) == {"distro"}:
            log.append("retire:" + package)
        done.add(key)
        log.append("mark:" + key)
    return log
"""
        errors = [
            code.replace('== "error"', '!= "present"'),
            code.replace('manager == "present" and ', ""),
            code.replace("if key in done:", 'if key in done or manager == "absent":'),
        ]
        if tier >= 2:
            errors.append(code.replace('set(owners) == {"distro"}', '"distro" in owners'))
        if tier >= 3:
            errors.append(code.replace("done.add(key)", "pass"))
        if tier >= 4:
            errors.append(code.replace('== "error"', '== "fatal"'))
        owner = self.owner(key)
        return (
            spec.replace("distro", owner),
            code.replace("distro", owner),
            [s.replace("distro", owner) for s in errors],
        )

    def cases(self, key, tier):
        rng = random.Random(key)
        for _ in range(5):
            jobs, expected = [], []

            def add(manager, owners, skipped=False):
                ident = "".join(rng.choices("abcdefghijklmnopqrstuvwxyz", k=10))
                pkg = rng.choice(["sync", "export", "lint"]) + str(rng.randrange(10000))
                jobs.append([ident, pkg, manager, [self.owner(key) if x == "distro" else x for x in owners]])
                if not skipped:
                    expected.append("install:" + pkg)
                    if manager == "present" and owners == ["distro"]:
                        expected.append("retire:" + pkg)
                    if manager != "error":
                        expected.append("mark:" + ident)
                return ident

            done = []
            for state in rng.sample(["absent", "present"], 2):
                add(state, ["distro"])
            for _ in range(rng.randrange(4)):
                add(rng.choice(["present", "absent"]), ["distro"])
            if tier >= 2:
                add("present", rng.sample(["user", "distro"], 2))
                add("present", [])
                add("present", ["user"])
            if tier >= 3:
                done.append(add("absent", [], True))
                jobs.append(jobs[0])
            if tier >= 4:
                add("error", [])
                add("present", ["distro"], True)
            yield dict(jobs=jobs, done=done), expected
