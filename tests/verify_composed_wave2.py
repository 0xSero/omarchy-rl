"""Cycle 8 CPU-only controls. Share the original cascade audit and sandbox guards."""

import uuid
from concurrent.futures import ThreadPoolExecutor

import verify_composed_envs as live

FAMILIES = ("omarchy_network_proxy_cascade", "omarchy_dev_toolchain_cascade")
PREFIX = "oma-comp8-"


def leftovers():
    return live.remote("docker", "ps", "-a", "--filter", "name=^/" + PREFIX, "--format", "{{.Names}}")


def main():
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    assert live.IMAGE == "omarchy-sandbox:4.6"
    assert live.remote("hostname") == live.HOST and not leftovers()
    registry = live.discover_envs()
    jobs = live.audit({name: registry[name] for name in FAMILIES})
    # exercise removes only the exact container it created, even on failure.
    original = live.PREFIX
    live.PREFIX = PREFIX + uuid.uuid4().hex + "-"
    try:
        with ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(live.exercise, jobs))
    finally:
        live.PREFIX = original
        remaining = leftovers()
        assert not remaining, remaining
    assert len(results) == 40 and sum(results) == 8
    print("40/40 controls, 8/8 Tier-4 residual faults rejected, 0 leftover oma-comp8-* containers")


if __name__ == "__main__":
    main()
