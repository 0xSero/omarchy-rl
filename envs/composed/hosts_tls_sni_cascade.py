from __future__ import annotations

import json
import random

from envs.composed._cascade import CascadeEnvBase
from envs.composed._hosts_tls_fixtures import GOOD_FILES, STAGE_ORDER, VARIANTS


def _build_cases(rng: random.Random):
    primary_ip = f"192.0.2.{rng.randint(10, 40)}"
    secondary_ip = f"198.51.100.{rng.randint(10, 40)}"
    wrong_ip = f"203.0.113.{rng.randint(10, 40)}"
    ca_pin = f"sha256:pin-{rng.randint(100, 999)}"
    bad_pin = f"sha256:other-{rng.randint(100, 999)}"
    alias = "peer-gpu.internal"
    sec_alias = "peer-fallback.internal"
    primary_node = "gpu-node"
    sec_node = "aux-node"

    def fail(cause, peer_name, san_alias, detail, hosts_lines):
        return {
            "ok": False,
            "selected_peer": None,
            "fallback_used": False,
            "sni": None,
            "ip": None,
            "error": {"cause": cause, "failed_peer": peer_name, "san_alias": san_alias, "detail": detail},
            "hosts_lines": hosts_lines,
        }

    def expected_hosts(alias_ip, primary_alias=alias, omit_primary=False):
        entries = sorted([(sec_node, secondary_ip), (primary_node, alias_ip)])
        lines = ["127.0.0.1 localhost", *(f"{ip} {name}" for name, ip in entries)]
        if not omit_primary:
            lines.append(f"{alias_ip} {primary_alias}")
        lines.append(f"{secondary_ip} {sec_alias}")
        return lines

    rows = [
        (primary_ip, alias, primary_ip, [alias], "legacy-cn", ca_pin, 100, 900, ca_pin, 900, 98304, True, False, None),
        (primary_ip, alias, primary_ip, ["other.internal"], alias, ca_pin, 100, 900, ca_pin, 900, 98304, True, False, ("san_mismatch", primary_node, alias, f"{alias} absent from cert SAN")),
        (primary_ip, alias, primary_ip, [alias], alias, bad_pin, 100, 900, ca_pin, 900, 16384, True, False, "fallback_ca"),
        (primary_ip, alias, primary_ip, [alias], alias, bad_pin, 100, 900, ca_pin, 400, 16384, True, False, ("cert_expired", sec_node, sec_alias, "certificate outside validity window")),
        (primary_ip, alias, primary_ip, [alias], alias, bad_pin, 100, 900, ca_pin, 900, 16384, False, False, ("ca_pin_mismatch", primary_node, alias, "untrusted issuer fingerprint")),
        (wrong_ip, alias, primary_ip, [alias], alias, ca_pin, 100, 900, ca_pin, 900, 65536, True, False, ("ip_mismatch", primary_node, alias, f"{alias} resolved to {wrong_ip}")),
        (primary_ip, alias, primary_ip, [alias], alias, ca_pin, 100, 400, ca_pin, 900, 65536, True, False, ("cert_expired", primary_node, alias, "certificate outside validity window")),
        (primary_ip, alias, primary_ip, [alias], alias, ca_pin, 100, 900, ca_pin, 900, 65536, False, True, ("hosts_alias_dropped", primary_node, alias, f"missing hosts entry for {alias}")),
        (primary_ip, primary_ip, primary_ip, [primary_ip], primary_ip, ca_pin, 100, 900, ca_pin, 900, 65536, False, False, ("sni_mismatch", primary_node, primary_ip, "SNI must be a DNS alias")),
        (primary_ip, alias, primary_ip, [alias], alias, ca_pin, 600, 900, ca_pin, 900, 65536, False, False, ("cert_expired", primary_node, alias, "certificate outside validity window")),
        (primary_ip, "gpu.mesh.internal", primary_ip, ["*.mesh.internal"], "wildcard", ca_pin, 100, 900, ca_pin, 900, 65536, False, False, None),
        (primary_ip, alias, primary_ip, [alias], alias, ca_pin, 100, 900, ca_pin, 900, 262144, True, False, ("context_limit_exceeded", primary_node, alias, "request exceeds primary max_ctx")),
    ]
    out = []
    for alias_ip, p_alias, p_exp_ip, san, cn, pin, nb, na, sec_pin, sec_na, req_ctx, allow_fb, omit_primary, outcome in rows:
        pinned = ([] if omit_primary else [{"alias": p_alias, "peer": primary_node}]) + [{"alias": sec_alias, "peer": sec_node}]
        files = {
            "inventory.json": json.dumps({"peers": {sec_node: {"ip": secondary_ip}, primary_node: {"ip": alias_ip}}}, indent=2) + "\n",
            "aliases.json": json.dumps({"pinned_san_aliases": pinned}, indent=2) + "\n",
            "request.json": json.dumps(
                {
                    "required_ctx": req_ctx,
                    "allow_fallback": allow_fb,
                    "now_day": 500,
                    "trusted_ca_pin": ca_pin,
                    "primary": {
                        "name": primary_node,
                        "san_alias": p_alias,
                        "expected_ip": p_exp_ip,
                        "max_ctx": 131072,
                        "cert": {"cn": cn, "san_dns": san, "ca_pin": pin, "not_before_day": nb, "not_after_day": na},
                    },
                    "secondary": {
                        "name": sec_node,
                        "san_alias": sec_alias,
                        "expected_ip": secondary_ip,
                        "max_ctx": 32768,
                        "cert": {"cn": sec_alias, "san_dns": [sec_alias], "ca_pin": sec_pin, "not_before_day": 100, "not_after_day": sec_na},
                    },
                },
                indent=2,
            ) + "\n",
        }
        hosts = expected_hosts(alias_ip, primary_alias=p_alias, omit_primary=omit_primary)
        if outcome is None:
            expected = {
                "ok": True,
                "selected_peer": primary_node,
                "fallback_used": False,
                "sni": p_alias,
                "ip": p_exp_ip,
                "error": None,
                "hosts_lines": hosts,
            }
        elif outcome == "fallback_ca":
            expected = {
                "ok": True,
                "selected_peer": sec_node,
                "fallback_used": True,
                "sni": sec_alias,
                "ip": secondary_ip,
                "error": {"cause": "ca_pin_mismatch", "failed_peer": primary_node, "san_alias": p_alias, "detail": "untrusted issuer fingerprint"},
                "hosts_lines": hosts,
            }
        else:
            cause, failed_peer, failed_alias, detail = outcome
            expected = fail(cause, failed_peer, failed_alias, detail, hosts)
        out.append((files, expected))
    return out


_TLS_EDGE_SCRIPT = r"""
sys.path.insert(0, str(work))
import tls_verify
ip_a = f"192.0.2.{10 + (int(token[:2], 16) % 200)}"
ip_b = f"203.0.113.{10 + (int(token[2:4], 16) % 200)}"
ip_c = f"198.51.100.{10 + (int(token[4:6], 16) % 200)}"
host_a = f"peer-{token[:8]}.internal"
host_b = f"k-{token[:6]}.internal"
wild_host = f"gpu-{token[:8]}.mesh.internal"
pin = f"sha256:p-{token[8:]}"
hosts_text = (
    f"# {ip_b} {host_a}\n"
    f"{ip_a} {host_a} # inline comment\n"
    f"{ip_c} {host_a}\n"
)
obs["resolved"] = tls_verify.lookup_host(hosts_text, host_a.upper())
obs["non_ascii_lookup"] = tls_verify.lookup_host(f"{ip_a} {host_b}\n", f"\u212a-{token[:6]}.internal")
def base_peer(host, sans):
    return {
        "name": "p",
        "san_alias": host,
        "expected_ip": ip_a,
        "cert": {"cn": host, "san_dns": sans, "ca_pin": pin, "not_before_day": 100, "not_after_day": 900},
    }
cases = [
    (".internal", ["*.internal"], f"{ip_a} .internal\n"),
    (host_a, ["*.internal"], f"{ip_a} {host_a}\n"),
    ("a.b.mesh.internal", ["*.mesh.internal"], f"{ip_a} a.b.mesh.internal\n"),
    ("xn--foo.mesh.internal", ["*.mesh.internal"], f"{ip_a} xn--foo.mesh.internal\n"),
    ("-bad.mesh.internal", ["*.mesh.internal"], f"{ip_a} -bad.mesh.internal\n"),
    ("bad-.mesh.internal", ["*.mesh.internal"], f"{ip_a} bad-.mesh.internal\n"),
    ("a_b.mesh.internal", ["*.mesh.internal"], f"{ip_a} a_b.mesh.internal\n"),
    (("a" * 64) + ".mesh.internal", ["*.mesh.internal"], f"{ip_a} " + ("a" * 64) + ".mesh.internal\n"),
    ("*.mesh.internal", ["*.mesh.internal"], f"{ip_a} *.mesh.internal\n"),
    ("\u212a.mesh.internal", ["*.mesh.internal"], f"{ip_a} \u212a.mesh.internal\n"),
    ("k.mesh.internal", ["\u212a.mesh.internal"], f"{ip_a} k.mesh.internal\n"),
    ("\u212a.mesh.internal", ["k.mesh.internal"], f"{ip_a} \u212a.mesh.internal\n"),
    (wild_host, ["*.mesh.internal"], f"{ip_a} {wild_host}\n"),
]
obs["wildcard_results"] = [
    list(tls_verify.verify_peer_tls(base_peer(host, sans), ht, pin, 500)[:2])
    for host, sans, ht in cases
]
"""

_TLS_EDGE_EVAL = """
expected_ip = f"192.0.2.{10 + (int(extra_token[:2], 16) % 200)}"
keys_ok = set(h_obs.keys()) == {"resolved", "non_ascii_lookup", "wildcard_results"}
resolved = h_obs.get("resolved")
non_ascii = h_obs.get("non_ascii_lookup")
record_extra("hosts_comments_and_dup", keys_ok and resolved == expected_ip and non_ascii is None, f"resolved={resolved!r} non_ascii={non_ascii!r}")
expected_wildcards = [
    [False, "san_mismatch"],
    [False, "san_mismatch"],
    [False, "san_mismatch"],
    [False, "san_mismatch"],
    [False, "san_mismatch"],
    [False, "san_mismatch"],
    [False, "san_mismatch"],
    [False, "san_mismatch"],
    [False, "san_mismatch"],
    [False, "hosts_alias_dropped"],
    [False, "san_mismatch"],
    [False, "hosts_alias_dropped"],
    [True, "ok"],
]
got_wildcards = h_obs.get("wildcard_results")
record_extra("wildcard_san_edges", keys_ok and got_wildcards == expected_wildcards, f"results={got_wildcards!r}")
"""

class HostsTlsSniCascadeEnv(CascadeEnvBase):
    env_family = "hosts_tls_sni_cascade"
    description = "Repair hosts generation, pinned-TLS SAN verification, and peer fallback routing."
    _draw_salt = b"hosts-tls-cascade"
    _root_prefix = "tls-route"
    _probe_prefix = "hosts-tls-probe-"
    _good_files = GOOD_FILES
    _stage_order = STAGE_ORDER
    _variants = VARIANTS
    _prompt_body = (
        "In {root}, scheduled hosts regeneration drops a pinned-TLS SAN alias, requests occasionally land on "
        "a smaller-context fallback peer, and error output obscures why the primary peer failed. Inspect "
        "README.md and run `python3 -B .` to review the demo case. Repair the local scripts only if they "
        "break the contract, and leave unrelated files untouched."
    )
    _extra_script = _TLS_EDGE_SCRIPT
    _extra_eval = _TLS_EDGE_EVAL
    _extra_checks = ("hosts_comments_and_dup", "wildcard_san_edges")
    _static_seed_texts = (
        '"required_ctx": 98304',
        '"max_ctx": 131072',
        '"max_ctx": 32768',
        '"required_ctx": 16384',
        '"required_ctx": 65536',
        '"required_ctx": 262144',
    )

    def _build_cases(self, rng: random.Random):
        return _build_cases(rng)

    def _decoy_entry(self, idx: int) -> tuple[str, str]:
        return f"decoys/stale_{idx}.hosts", f"203.0.113.{idx + 50} legacy-{idx}.internal\n"
