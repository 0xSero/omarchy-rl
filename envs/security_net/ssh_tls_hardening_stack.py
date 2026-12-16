"""A disconnected engineering station with SSH aliases and a local signing lab."""
from envs._sampling import opaque_tag
from ._base import HOME, SecurityEnv


def probe(p, checks, run, tmp):
    import shutil
    import stat
    from pathlib import Path

    checks["modes"] = all(not Path(f).is_symlink() and stat.S_IMODE(Path(f).stat().st_mode) == 0o600
                          for f in ("config", p["key"], "issuer.key", "sensor.key"))
    for name in ("target", "jump", "fallback"):
        res = run("ssh", "-G", "-F", "config", p[name])
        got = {}
        for line in res.stdout.splitlines():
            key, _, value = line.partition(" ")
            got.setdefault(key, []).append(value)
        wanted = dict(stricthostkeychecking="true", forwardagent="no",
                      userknownhostsfile=str(Path.cwd() / "known_hosts"))
        if name == "target":
            wanted.update(hostname=p["host"], user=p["login"], port=str(p["port"]),
                          proxyjump=p["jump"], identitiesonly="yes",
                          identityfile=str(Path.cwd() / p["key"]))
        elif name == "jump":
            wanted.update(hostname=p["relay"], user=p["operator"], port=str(p["via"]))
        else:
            wanted.update(hostname=p[name], user=p["default"], port="22")
        checks[name] = (res.returncode == 0 and all(got.get(k) == [v] for k, v in wanted.items())
                        and "proxycommand" not in got and (name == "target" or "proxyjump" not in got))

    # Require a fresh issuance, independent of any previously staged leaf.
    for file in ("issuer.pem", "issuer.key", "sensor.key", "openssl.cnf", "renew.sh"):
        shutil.copyfile(file, tmp / file)
    renew = run("bash", "renew.sh", cwd=tmp)
    checks["renewal"] = renew.returncode == 0
    if checks["renewal"]:
        cert = tmp / "sensor.pem"
        info = run("openssl", "x509", "-in", cert, "-noout", "-ext", "subjectAltName")
        entries = info.stdout.partition("\n")[2].split(",")
        checks["san"] = (info.returncode == 0 and
                         sorted(entry.strip() for entry in entries) == sorted("DNS:" + d for d in p["domains"]))
        checks["chain"] = all(run("openssl", "verify", "-CAfile", "issuer.pem", "-purpose", "sslserver",
                                  "-verify_hostname", dns, cert).returncode == 0 for dns in p["domains"])
        public = run("openssl", "pkey", "-in", "sensor.key", "-pubout")
        leaf = run("openssl", "x509", "-in", cert, "-noout", "-pubkey")
        checks["leaf_key"] = public.returncode == leaf.returncode == 0 and public.stdout == leaf.stdout


class SshTlsHardeningStackEnv(SecurityEnv):
    env_family = "ssh_tls_hardening_stack"
    description = "Recover SSH client precedence and a two-name sensor certificate renewal."
    probe = staticmethod(probe)

    def generate(self, seed, tier=1):
        rng = self.rng(seed, tier)
        tag = opaque_tag(self.env_family, seed, tier)
        root = f"{HOME}/rl-ssh/profile_{tag}"
        target, jump, fallback = ("meter-" + tag, "loft-" + tag, "other-" + tag)
        host, relay = (f"{name}.{tag}.test" for name in ("logger", "gate"))
        login, operator, default = ("reader" + tag[:4], "lift" + tag[4:], "guest" + tag[:3])
        port, via = rng.sample(range(2600, 22000), 2)
        key = "keys/probe_" + tag
        domains = [host, f"trace.{tag}.test"]
        include = f"Include {root}/conf.d/*.conf\n"
        defaults = f"""Host *
    User {default}
    Port 22
    ForwardAgent no
    StrictHostKeyChecking yes
    UserKnownHostsFile {root}/known_hosts
"""
        route = f"""Host {target}
    HostName {host}
    User {login}
    Port {port}
    IdentityFile {root}/{key}
    IdentitiesOnly yes
    ProxyJump {jump}
"""
        relay_config = f"Host {jump}\n    HostName {relay}\n    User {operator}\n    Port {via}\n"
        conf = f"""[sensor]
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature
extendedKeyUsage = serverAuth
subjectAltName = DNS:{host},DNS:{domains[1]}
"""
        renew = f"""#!/bin/bash
set -euo pipefail
openssl req -new -key sensor.key -subj /CN={host} -out sensor.csr
openssl x509 -req -in sensor.csr -CA issuer.pem -CAkey issuer.key -set_serial {rng.randrange(1000, 900000)} \\
    -days 14 -extfile openssl.cnf -extensions sensor -out sensor.pem
"""
        path = "conf.d/20-meter.conf"
        good = {"config": include + defaults, path: route, "conf.d/10-loft.conf": relay_config,
                key: f"simulation-only-{tag}\n", "known_hosts": f"# Offline host inventory {tag}\n",
                "openssl.cnf": conf, "renew.sh": renew}
        faults = {}
        if tier >= 2:
            faults["config"] = defaults + include
        if tier >= 3:
            faults[path] = route.replace(jump, fallback) + "    ForwardAgent yes\n"
        if tier >= 4:
            faults["openssl.cnf"] = conf.replace(",DNS:" + domains[1], "")
        setup = f"""umask 077
chmod 600 config {key}
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -noenc -days 30 \\
  -subj /CN=station-{tag} -addext basicConstraints=critical,CA:TRUE \\
  -keyout issuer.key -out issuer.pem 2>/dev/null
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out sensor.key
"""
        prompt = (
            f"Check this offline meter station. Use ssh -G -F config only, never connect. "
            f"{target} must use {login}@{host} port {port} through {jump}, identities-only with "
            f"{key}. Keep the loft profile ({operator}@{relay} port {via}), known_hosts, mock key "
            f"bytes, signing materials and renew.sh unchanged. Other aliases default to {default} "
            f"port 22. Require strict checks against this profile's known_hosts and disable agent "
            "forwarding for all. Main config and private keys require mode 0600. A fresh bash renew.sh "
            f"must produce a trusted server certificate for exactly {host} and {domains[1]} using "
            "the existing sensor key. Repair renewal settings in openssl.cnf if needed."
        )
        return self.episode(
            seed, tier, root, prompt, good, faults, {path: route.replace(jump, fallback)},
            ["conf.d/10-loft.conf", key, "known_hosts", "renew.sh"],
            dict(target=target, jump=jump, fallback=fallback, host=host, relay=relay, login=login,
                 operator=operator, default=default, port=port, via=via, key=key, domains=domains),
            setup=setup, defect=f"chmod 644 config {key}", repair=f"chmod 600 config {key}",
            generated=("issuer.pem", "issuer.key", "sensor.key"))
