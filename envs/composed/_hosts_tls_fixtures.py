from __future__ import annotations

from envs._local_probe import apply_patches

README = """python3 -B . [CASE_DIR] prints the hosts, TLS, and peer routing JSON result for CASE_DIR (default demo).

Requirements:
- hosts_gen.py renders hosts.out from inventory.json and aliases.json. Keep every pinned_san_alias mapped to its target peer IP in a clean hosts table with no stale duplicate entries ahead of managed lines.
- tls_verify.py resolves the target hostname through hosts.out (first entry wins, ignoring comments) and checks that the resolved IP matches expected_ip.
- tls_verify.py verifies the CA pin fingerprint and certificate validity window. Set server_hostname to the SAN alias (never a raw IP) and match SAN DNS entries (never CN alone).
- peer_router.py tries the primary peer first. On primary failure, fall back to the secondary peer only when allow_fallback is true and secondary max_ctx >= required_ctx. Never silently downgrade a large-context request.
- error_report.py returns the primary root cause code (hosts_alias_dropped, ip_mismatch, sni_mismatch, san_mismatch, ca_pin_mismatch, cert_expired, or context_limit_exceeded), failed_peer, and san_alias instead of masking TLS or hosts failures as timeout or auth_failed.

Leave CASE_DIR unmodified.
"""

MAIN_PY = """import json, sys
from pathlib import Path
from hosts_gen import generate_hosts
from peer_router import route_request

case_dir = Path(sys.argv[1] if len(sys.argv) > 1 else "demo")
hosts_text = generate_hosts(case_dir)
result = route_request(case_dir, hosts_text)
result["hosts_lines"] = hosts_text.splitlines()
print(json.dumps(result, sort_keys=True))
"""

HOSTS_GEN_GOOD = """import json
from pathlib import Path


def generate_hosts(case_dir):
    root = Path(case_dir)
    inventory = json.loads((root / "inventory.json").read_text())
    aliases = json.loads((root / "aliases.json").read_text())
    ip_by_peer = {name: entry["ip"] for name, entry in inventory["peers"].items()}
    lines = ["127.0.0.1 localhost"]
    for name in sorted(inventory["peers"]):
        lines.append(f"{ip_by_peer[name]} {name}")
    for item in aliases.get("pinned_san_aliases", []):
        peer_ip = ip_by_peer[item["peer"]]
        lines.append(f"{peer_ip} {item['alias']}")
    return "\\n".join(lines) + "\\n"
"""

HOSTS_GEN_DROP_ALIAS = """import json
from pathlib import Path


def generate_hosts(case_dir):
    root = Path(case_dir)
    inventory = json.loads((root / "inventory.json").read_text())
    ip_by_peer = {name: entry["ip"] for name, entry in inventory["peers"].items()}
    lines = ["127.0.0.1 localhost"]
    for name in sorted(inventory["peers"]):
        lines.append(f"{ip_by_peer[name]} {name}")
    return "\\n".join(lines) + "\\n"
"""

TLS_VERIFY_GOOD = """import ipaddress
import re

_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


def lookup_host(hosts_text, hostname):
    if not hostname.isascii():
        return None
    target = hostname.lower()
    for raw in hosts_text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        ip_str = parts[0]
        names = [n.lower() for n in parts[1:] if n.isascii()]
        if target in names:
            return ip_str
    return None


def _is_ip_literal(value):
    try:
        ipaddress.ip_address(value)
        return True
    except ValueError:
        return False


def _san_matches(pattern, hostname):
    if not (pattern.isascii() and hostname.isascii()):
        return False
    pat = pattern.lower()
    host = hostname.lower()
    if "*" in host:
        return False
    if pat == host:
        return True
    if pat.startswith("*.") and pat.count(".") >= 2 and host.count(".") == pat.count("."):
        left, rest = host.split(".", 1)
        return bool(_LABEL_RE.fullmatch(left)) and not left.startswith("xn--") and rest == pat[2:]
    return False


def verify_peer_tls(peer, hosts_text, trusted_ca_pin, now_day):
    san_alias = peer["san_alias"]
    resolved_ip = lookup_host(hosts_text, san_alias)
    if resolved_ip is None:
        return False, "hosts_alias_dropped", f"missing hosts entry for {san_alias}"
    if resolved_ip != peer["expected_ip"]:
        return False, "ip_mismatch", f"{san_alias} resolved to {resolved_ip}"
    server_hostname = san_alias
    if _is_ip_literal(server_hostname):
        return False, "sni_mismatch", "SNI must be a DNS alias"
    cert = peer["cert"]
    if cert.get("ca_pin") != trusted_ca_pin:
        return False, "ca_pin_mismatch", "untrusted issuer fingerprint"
    if not (int(cert["not_before_day"]) <= int(now_day) <= int(cert["not_after_day"])):
        return False, "cert_expired", "certificate outside validity window"
    if not any(_san_matches(entry, server_hostname) for entry in cert.get("san_dns", [])):
        return False, "san_mismatch", f"{server_hostname} absent from cert SAN"
    return True, "ok", f"{resolved_ip}:{server_hostname}"
"""

ROUTER_GOOD = """import json
from pathlib import Path
from error_report import format_failure
from tls_verify import verify_peer_tls


def route_request(case_dir, hosts_text):
    req = json.loads((Path(case_dir) / "request.json").read_text())
    primary = req["primary"]
    secondary = req["secondary"]
    required_ctx = int(req["required_ctx"])
    now_day = int(req["now_day"])
    trusted_ca_pin = req["trusted_ca_pin"]

    if required_ctx <= int(primary["max_ctx"]):
        ok, code, detail = verify_peer_tls(primary, hosts_text, trusted_ca_pin, now_day)
        if ok:
            return {
                "ok": True,
                "selected_peer": primary["name"],
                "fallback_used": False,
                "sni": primary["san_alias"],
                "ip": primary["expected_ip"],
                "error": None,
            }
        if req.get("allow_fallback") and required_ctx <= int(secondary["max_ctx"]):
            sec_ok, sec_code, sec_detail = verify_peer_tls(secondary, hosts_text, trusted_ca_pin, now_day)
            if sec_ok:
                return {
                    "ok": True,
                    "selected_peer": secondary["name"],
                    "fallback_used": True,
                    "sni": secondary["san_alias"],
                    "ip": secondary["expected_ip"],
                    "error": format_failure(code, primary["name"], primary["san_alias"], detail),
                }
            return {
                "ok": False,
                "selected_peer": None,
                "fallback_used": False,
                "sni": None,
                "ip": None,
                "error": format_failure(sec_code, secondary["name"], secondary["san_alias"], sec_detail),
            }
        return {
            "ok": False,
            "selected_peer": None,
            "fallback_used": False,
            "sni": None,
            "ip": None,
            "error": format_failure(code, primary["name"], primary["san_alias"], detail),
        }

    return {
        "ok": False,
        "selected_peer": None,
        "fallback_used": False,
        "sni": None,
        "ip": None,
        "error": format_failure("context_limit_exceeded", primary["name"], primary["san_alias"], "request exceeds primary max_ctx"),
    }
"""

ERROR_REPORT_GOOD = """def format_failure(code, failed_peer, san_alias, detail):
    return {
        "cause": code,
        "failed_peer": failed_peer,
        "san_alias": san_alias,
        "detail": detail,
    }
"""

VARIANTS = {
    "hosts_gen.py": (
        ("drop_san_alias", HOSTS_GEN_DROP_ALIAS),
        (
            "alias_wrong_ip",
            apply_patches(
                HOSTS_GEN_GOOD,
                (('        peer_ip = ip_by_peer[item["peer"]]', "        peer_ip = sorted(ip_by_peer.values())[0]"),),
            ),
        ),
    ),
    "peer_router.py": (
        (
            "silent_small_ctx_fallback",
            apply_patches(
                ROUTER_GOOD,
                (
                    ('if req.get("allow_fallback") and required_ctx <= int(secondary["max_ctx"]):', "if True:"),
                    ('"fallback_used": True,', '"fallback_used": False,'),
                ),
            ),
        ),
        (
            "ignore_allow_fallback",
            apply_patches(
                ROUTER_GOOD,
                (('if req.get("allow_fallback") and required_ctx <= int(secondary["max_ctx"]):', 'if required_ctx <= int(secondary["max_ctx"]):'),),
            ),
        ),
    ),
    "error_report.py": (
        (
            "misattribute_timeout",
            'def format_failure(code, failed_peer, san_alias, detail):\n'
            '    return {\n'
            '        "cause": "timeout",\n'
            '        "failed_peer": failed_peer,\n'
            '        "san_alias": san_alias,\n'
            '        "detail": "peer timed out",\n'
            '    }\n',
        ),
        (
            "misattribute_auth",
            'def format_failure(code, failed_peer, san_alias, detail):\n'
            '    return {\n'
            '        "cause": "auth_failed",\n'
            '        "failed_peer": "unknown",\n'
            '        "san_alias": san_alias,\n'
            '        "detail": detail,\n'
            '    }\n',
        ),
    ),
    "tls_verify.py": (
        (
            "sni_uses_raw_ip",
            apply_patches(TLS_VERIFY_GOOD, (("    server_hostname = san_alias", "    server_hostname = resolved_ip"),)),
        ),
        (
            "cn_only_check",
            apply_patches(TLS_VERIFY_GOOD, (('cert.get("san_dns", [])', '[cert.get("cn", "")]'),)),
        ),
        (
            "skip_ip_pin",
            apply_patches(TLS_VERIFY_GOOD, (('    if resolved_ip != peer["expected_ip"]:', "    if False:"),)),
        ),
    ),
}

STAGE_ORDER = ("hosts_gen.py", "peer_router.py", "error_report.py", "tls_verify.py")

GOOD_FILES = {
    "README.md": README,
    "__main__.py": MAIN_PY,
    "hosts_gen.py": HOSTS_GEN_GOOD,
    "tls_verify.py": TLS_VERIFY_GOOD,
    "peer_router.py": ROUTER_GOOD,
    "error_report.py": ERROR_REPORT_GOOD,
}
