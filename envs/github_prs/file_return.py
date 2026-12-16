"""https://github.com/omacom/omawrite/pull/106 resolves https://github.com/omacom/omawrite/issues/73
Merge 3f8c3b6591dbb25014cccf57cb56766a18029cf7.
"""

import random
from ._base import Repair


class FileReturn(Repair):
    env_family = "editor_file_return"
    description = "Recover editor reload state after unlink and recreation."
    origin = ("omacom/omawrite", 106)

    def delay(self, key):
        return random.Random(key.split("/")[0]).randrange(35, 2000)

    def program(self, key, tier):
        spec = (
            "For each open path, consume chronological [ms,path,exists] disk events. Ignore siblings. "
            "Coalesce target events less than delay ms apart, restarting the timer on each event. "
            "After each burst, including the last, emit [last_ms+delay,watch,reload_enabled] "
            "using 'folder',false when missing and 'file',true when present. Keep watching after removal."
        )
        code = """def run(item):
    delay = item["delay"]
    result = []
    for time, path, exists in item["events"]:
        if path != item["path"]:
            continue
        if result and time < result[-1][0]:
            result.pop()
        result.append([time + delay, "file" if exists else "folder", exists])
    return result
"""
        errors = [
            code.replace(
                "result.append", "if result and not result[-1][2]:\n            break\n        result.append"
            ),
            code.replace('"folder", exists', '"folder", True'),
            code.replace('"folder"', '"file"'),
        ]
        if tier >= 2:
            errors.append(code.replace("time <", "time =="))
        if tier >= 3:
            errors.append(code.replace('path != item["path"]', "False"))
        if tier >= 4:
            errors.append(code.replace("time <", "time <="))
        delay = str(self.delay(key))
        return (
            spec + f" Use delay = {delay} ms.",
            code.replace('item["delay"]', delay),
            [s.replace('item["delay"]', delay) for s in errors],
        )

    def cases(self, key, tier):
        rng = random.Random(key)
        for n in range(5):
            path = f"draft {rng.getrandbits(30)}.md"
            delay = self.delay(key)
            now = rng.randrange(500)
            events, expected = [], []
            states = [False, True] + [rng.choice([True, False]) for _ in range(rng.randrange(tier + 1))]
            if n:
                rng.shuffle(states)
            for index, present in enumerate(states):
                if tier >= 2 and index == 1:
                    for _ in range(rng.randint(2, 5)):
                        events.append([now, path, False])
                        now += rng.randrange(1, delay)
                events.append([now, path, present])
                expected.append([now + delay, "file" if present else "folder", present])
                if tier >= 3:
                    events.append([now + 1, path + ".tmp", not present])
                now += delay + (0 if tier == 4 and n == 0 else rng.randrange(1, 300))
            yield dict(path=path, events=events), expected
