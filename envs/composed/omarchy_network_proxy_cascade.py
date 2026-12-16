"""Offline user-service rehearsal for split DNS and per-client routing."""

from envs import _mutators as M
from .omarchy_dev_toolchain_cascade import SplitCascade


class NetworkProxyCascade(SplitCascade):
    env_family = "omarchy_network_proxy_cascade"
    description = "Diagnose inconsistent access after changing networks on Omarchy 4.6."
    root = "/home/omarchy/connection-check"
    symptom = "After changing networks on Omarchy 4.6, some downloads and internal sites seem unreachable."
    preview = "python3 -B ."

    validation_edits = (
        ("profile.py", 'key, value = line.split("=", 1)\n                settings[key] = value',
         'settings.update([line.split("=", 1)])'),
        ("service.py", '{key: settings[key] for key in keys if key in settings}',
         '{key: value for key, value in settings.items() if key in keys}'),
        ("client.py", 'return environ[scheme.upper() + "_PROXY"]',
         'key = f"{scheme.upper()}_PROXY"\n    return environ[key]'),
        ("route.py", 'if host == zone or host.endswith("." + zone):',
         'if host != zone and not host.endswith("." + zone):\n            continue\n        else:'),
    )

    stages = (
        (
            M.edit("profile.py", "sorted(paths)", "sorted(paths, reverse=True)",
                   name="old_profile_wins", category="config_section"),
            M.edit("profile.py", 'glob("*.conf")', 'glob("10-*.conf")',
                   name="base_only", category="guard_scope"),
        ),
        (
            M.edit("service.py", '"NO_PROXY", ', "", name="lost_bypass", category="user_manager_env"),
            M.edit("service.py", '"VPN_DNS", ', "", name="lost_dns", category="user_manager_env"),
        ),
        (
            M.edit("client.py", 'client == "git"', 'client == "curl"',
                   name="misplaced_override", category="env_scope_leak"),
            M.edit("client.py", 'scheme.upper()', '"HTTP"',
                   name="plain_only", category="config_section"),
        ),
        (
            M.widen_guard("route.py", 'host.endswith("." + zone)', 'host.endswith(zone)', name="suffix_leak"),
            M.widen_guard("route.py", 'host.endswith("." + zone)', 'host.startswith(zone)', name="miss_subdomain"),
        ),
    )

    def workspace(self, rng):
        return {
            "README.md": """python3 -B . [PROFILE] prints the service's offline connection plan.
Load environment.d/*.conf in lexical order (last assignment wins). Pass only
the profile settings to the worker. Use HTTP_PROXY or HTTPS_PROXY by URL,
with GIT_PROXY overriding either for Git when set. Never proxy loopback.
NO_PROXY lists internal DNS zones, including their subdomains, ignoring case.
Use VPN_DNS for these, local DNS for loopback and proxy DNS for everything
else. Print CLIENT HOST NEXT_HOP DNS for each request. No network I/O.
""",
            "__main__.py": """import sys
from pathlib import Path
from profile import load
from service import launch

base = Path(sys.argv[1] if sys.argv[1:] else "demo")
launch(base, load(base))
""",
            "profile.py": """def load(base):
    settings = {}
    paths = (base / "environment.d").glob("*.conf")
    for path in sorted(paths):
        for line in path.read_text().splitlines():
            if line and not line.startswith("#"):
                key, value = line.split("=", 1)
                settings[key] = value
    return settings
""",
            "service.py": """import subprocess, sys

def launch(base, settings):
    keys = ("HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "VPN_DNS", "GIT_PROXY")
    env = {key: settings[key] for key in keys if key in settings}
    subprocess.run([sys.executable, "-B", "worker.py", base / "requests"], env=env, check=True)
""",
            "worker.py": """from pathlib import Path
import sys
from urllib.parse import urlsplit
from client import proxy
from route import route

for line in Path(sys.argv[1]).read_text().splitlines():
    client, url = line.split()
    target = urlsplit(url)
    print(client, target.hostname, *route(target.hostname, proxy(client, target.scheme)))
""",
            "client.py": """from os import environ

def proxy(client, scheme):
    if client == "git" and environ.get("GIT_PROXY"):
        return environ["GIT_PROXY"]
    return environ[scheme.upper() + "_PROXY"]
""",
            "route.py": """from os import getenv

def route(host, proxy):
    if host in ("localhost", "127.0.0.1", "::1"):
        return "direct", "local"
    for zone in getenv("NO_PROXY", "").lower().split(","):
        if host == zone or host.endswith("." + zone):
            return "direct", getenv("VPN_DNS", "local")
    return proxy, "proxy"
""",
            **{"demo/" + p: v for p, v in self.profile(rng, True)[0].items()},
        }

    @staticmethod
    def profile(rng, override):
        zone = rng.choice(["studio.test", "office.test", "lab.test"])
        dns = f"10.8.0.{rng.randrange(2, 99)}"
        plain, secure, git = [f"http://edge.test:{n}" for n in rng.sample(range(8000, 9000), 3)]
        requests = [
            ("curl", "https://localhost:9000", "direct", "local"),
            ("curl", "http://[::1]/health", "direct", "local"),
            ("curl", "http://127.0.0.1/status", "direct", "local"),
            ("git", "http://code.test", git if override else plain, "proxy"),
            ("git", f"https://repo.{zone}/src", "direct", dns),
            ("curl", f"https://{zone.upper()}", "direct", dns),
            ("pacman", "https://pkg.lan.test/db", "direct", dns),
            ("curl", f"https://other{zone}/", secure, "proxy"),
            ("pacman", "http://mirror.test", plain, "proxy"),
            ("git", "https://code.test", git if override else secure, "proxy"),
        ]
        rng.shuffle(requests)
        files = {
            "environment.d/10-default.conf": "HTTP_PROXY=old\nHTTPS_PROXY=old\n",
            "environment.d/80-work.conf": (
                f"HTTP_PROXY={plain}\nHTTPS_PROXY={secure}\nNO_PROXY={zone.upper()},lan.test\nVPN_DNS={dns}\n"
                + (f"GIT_PROXY={git}\n" if override else "")
            ),
            "requests": "".join(f"{client} {url}\n" for client, url, _, _ in requests),
        }
        from urllib.parse import urlsplit

        return files, "".join(f"{c} {urlsplit(u).hostname} {hop} {ns}\n" for c, u, hop, ns in requests)

    driver = r"""
def run(case):
    with scratch() as tmp:
        base = Path(tmp) / "work profile"
        (base / "environment.d").mkdir(parents=True)
        for path, text in case["files"].items():
            (base / path).write_text(text)
        before = tree(base)
        rc, out, _ = call(["python3", "-B", ".", base],
                          env=dict(os.environ, GIT_PROXY="stale", HTTPS_PROXY="stale"))
        return [rc, out, before == tree(base)]
"""

    def cases(self, world, rng, tier):
        cases = []
        for override in (True, False):
            files, plan = self.profile(rng, override)
            cases.append((dict(files=files), [0, plan, True]))
        return cases
