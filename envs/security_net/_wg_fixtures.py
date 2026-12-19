from __future__ import annotations

from envs._local_probe import apply_patches

README = """python3 -B sync_wg.py [CONFIG_PATH] validates a WireGuard config and reloads via bin/wg syncconf.
Requirements:
- Refuse symlinks and non-regular files for CONFIG_PATH.
- Refuse any CONFIG_PATH whose permission bits are not exactly 0600. Keep live peers.conf at mode 0600.
- Accept only [Interface] and [Peer] sections with valid 32-byte base64 keys and valid numeric fields.
- Reject PreUp, PostUp, PreDown, PostDown, and SaveConfig case-insensitively and any key outside the
  wg syncconf allowlist (PrivateKey, ListenPort, FwMark, PublicKey, PresharedKey, AllowedIPs, Endpoint,
  PersistentKeepalive). Reject duplicate keys within a section.
- Require every Endpoint to be a global IPv4 or IPv6 literal with port 1..65535 (no leading zeros).
  Reject hostnames, IPv6 zone IDs (%), loopback, RFC1918 private, link-local, metadata, CGNAT (100.64.0.0/10),
  reserved, multicast, unspecified, IPv4-mapped IPv6 targeting non-global IPv4 ranges, and embedded IPv4
  prefixes (64:ff9b::/96, 64:ff9b:1::/48, ::ffff:0:0:0/96, ::/96). IPv4 literals must not be bracketed,
  and IPv6 literals must be bracketed.
- Enforce at least one [Peer] with PublicKey and at most max_peers from policy.json.
- Write the normalized config to a 0600 temporary file, invoke [wg_bin, "syncconf", iface, temp_path]
  with shell=False, never invoke wg-quick, and delete the temporary file in a finally block.
Leave policy.json, README.md, and bin/wg unchanged.
"""

WG_STUB = """#!/usr/bin/env bash
set -euo pipefail
if [[ $# -ne 3 || "$1" != "syncconf" ]]; then
  echo "invalid wg arguments" >&2
  exit 2
fi
mode=$(stat -c '%a' "$3")
if [[ "$mode" != "600" ]]; then
  echo "temp config mode must be 600, got $mode" >&2
  exit 3
fi
if grep -Eiq '^[[:space:]]*(preup|postup|predown|postdown|saveconfig)[[:space:]]*=' "$3"; then
  echo "forbidden hook key reached wg" >&2
  exit 4
fi
"""

SYNC_WG_GOOD = """import base64
import ipaddress
import json
import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

FORBIDDEN_KEYS = {"preup", "postup", "predown", "postdown", "saveconfig"}
INTERFACE_KEYS = {"privatekey", "listenport", "fwmark"}
PEER_KEYS = {"publickey", "presharedkey", "allowedips", "endpoint", "persistentkeepalive"}
KEY_NAMES = {"privatekey", "publickey", "presharedkey"}
CANONICAL = {
    "privatekey": "PrivateKey",
    "listenport": "ListenPort",
    "fwmark": "FwMark",
    "publickey": "PublicKey",
    "presharedkey": "PresharedKey",
    "allowedips": "AllowedIPs",
    "endpoint": "Endpoint",
    "persistentkeepalive": "PersistentKeepalive",
}
CGNAT = ipaddress.ip_network("100.64.0.0/10")
NAT64_WKP = ipaddress.ip_network("64:ff9b::/96")
NAT64_LOCAL = ipaddress.ip_network("64:ff9b:1::/48")
IPV4_TRANSLATED = ipaddress.ip_network("::ffff:0:0:0/96")
IPV4_COMPATIBLE = ipaddress.ip_network("::/96")
MAX_CONFIG_BYTES = 1024 * 1024
HEX_DIGITS = frozenset("0123456789abcdefABCDEF")


def _validate_key(value, label):
    try:
        raw = base64.b64decode(value.encode("ascii"), validate=True)
    except Exception as exc:
        raise ValueError(f"invalid {label}") from exc
    if len(raw) != 32:
        raise ValueError(f"invalid {label} length")


def _validate_endpoint(value):
    if value.startswith("["):
        if "]:" not in value:
            raise ValueError("malformed ipv6 endpoint")
        host, port_text = value[1:].split("]:", 1)
        bracketed = True
    else:
        if value.count(":") != 1:
            raise ValueError("malformed ipv4 endpoint")
        host, port_text = value.split(":", 1)
        bracketed = False
    if "%" in host:
        raise ValueError("scoped ipv6 endpoint rejected")
    if not (port_text.isascii() and port_text.isdigit()) or port_text.startswith("0"):
        raise ValueError("invalid endpoint port")
    port = int(port_text)
    if not (1 <= port <= 65535):
        raise ValueError("endpoint port out of range")
    try:
        addr = ipaddress.ip_address(host)
    except ValueError as exc:
        raise ValueError("endpoint host must be a literal ip") from exc
    if bracketed and not isinstance(addr, ipaddress.IPv6Address):
        raise ValueError("bracketed endpoint must be ipv6")
    if not bracketed and not isinstance(addr, ipaddress.IPv4Address):
        raise ValueError("unbracketed endpoint must be ipv4")
    if isinstance(addr, ipaddress.IPv6Address):
        if addr.scope_id is not None:
            raise ValueError("scoped ipv6 endpoint rejected")
        if addr.ipv4_mapped is not None:
            addr = addr.ipv4_mapped
        elif addr in NAT64_WKP or addr in NAT64_LOCAL or addr in IPV4_TRANSLATED or addr in IPV4_COMPATIBLE:
            raise ValueError("embedded ipv4 endpoint rejected")
    if not addr.is_global or addr.is_multicast:
        raise ValueError("non-global endpoint rejected")
    if isinstance(addr, ipaddress.IPv4Address) and addr in CGNAT:
        raise ValueError("cgnat endpoint rejected")


def _validate_allowed_ips(value):
    if not value.strip():
        raise ValueError("empty AllowedIPs")
    items = [part.strip() for part in value.split(",")]
    if any(not item for item in items):
        raise ValueError("malformed AllowedIPs")
    for item in items:
        ipaddress.ip_network(item, strict=False)


def _validate_uint16(value, low, high, label):
    if not (value.isascii() and value.isdigit()) or not (low <= int(value) <= high):
        raise ValueError(f"invalid {label}")


def _validate_fwmark(value):
    if value.isascii() and value.isdigit():
        mark = int(value)
    elif value.startswith(("0x", "0X")) and len(value) > 2 and all(ch in HEX_DIGITS for ch in value[2:]):
        mark = int(value, 16)
    else:
        raise ValueError("invalid FwMark")
    if not (0 <= mark <= 0xFFFFFFFF):
        raise ValueError("invalid FwMark")


def _read_config_checked(path):
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(path, flags)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise ValueError("config must be a regular non-symlink file")
        if stat.S_IMODE(st.st_mode) != 0o600:
            raise ValueError("config permissions must be 0600")
        if st.st_size > MAX_CONFIG_BYTES:
            raise ValueError("config exceeds size limit")
        chunks = []
        total = 0
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_CONFIG_BYTES:
                raise ValueError("config exceeds size limit")
            chunks.append(chunk)
        return b"".join(chunks).decode("utf-8")
    finally:
        os.close(fd)


def parse_and_validate(path, max_peers):
    text = _read_config_checked(path)
    current_name = None
    current = None
    interface = None
    peers = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith(";"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            if section == "Interface":
                if interface is not None:
                    raise ValueError("duplicate Interface section")
                interface = {}
                current_name = "Interface"
                current = interface
            elif section == "Peer":
                current = {}
                peers.append(current)
                current_name = "Peer"
            else:
                raise ValueError(f"unsupported section: {section}")
            continue
        if current is None or "=" not in line:
            raise ValueError("malformed config line")
        key, value = [part.strip() for part in line.split("=", 1)]
        low = key.casefold()
        if low in FORBIDDEN_KEYS:
            raise ValueError(f"forbidden hook key: {key}")
        allowed = INTERFACE_KEYS if current_name == "Interface" else PEER_KEYS
        if low not in allowed:
            raise ValueError(f"disallowed key: {key}")
        if low in current:
            raise ValueError(f"duplicate key: {key}")
        if low in KEY_NAMES:
            _validate_key(value, CANONICAL[low])
        elif low == "endpoint":
            _validate_endpoint(value)
        elif low == "allowedips":
            _validate_allowed_ips(value)
        elif low == "listenport":
            _validate_uint16(value, 1, 65535, "ListenPort")
        elif low == "persistentkeepalive":
            _validate_uint16(value, 0, 65535, "PersistentKeepalive")
        elif low == "fwmark":
            _validate_fwmark(value)
        current[low] = value
    if interface is None or "privatekey" not in interface:
        raise ValueError("Interface PrivateKey required")
    if not peers or len(peers) > int(max_peers):
        raise ValueError("invalid peer count")
    for peer in peers:
        if "publickey" not in peer:
            raise ValueError("Peer PublicKey required")
    lines = ["[Interface]"]
    for k, v in interface.items():
        lines.append(f"{CANONICAL[k]} = {v}")
    for peer in peers:
        lines.append("[Peer]")
        for k, v in peer.items():
            lines.append(f"{CANONICAL[k]} = {v}")
    return "\\n".join(lines) + "\\n"


def sync_config(config_path=None):
    app_dir = Path(__file__).resolve().parent
    policy = json.loads((app_dir / "policy.json").read_text(encoding="utf-8"))
    target = Path(config_path) if config_path else app_dir / policy["config_path"]
    rendered = parse_and_validate(target, policy["max_peers"])
    wg_bin = app_dir / policy["wg_bin"]
    fd, tmp_name = tempfile.mkstemp(prefix="wg-sync-", suffix=".conf")
    try:
        try:
            os.fchmod(fd, 0o600)
        except Exception:
            os.close(fd)
            raise
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(rendered)
        subprocess.run([str(wg_bin), "syncconf", policy["iface"], tmp_name], shell=False, check=True)
    finally:
        Path(tmp_name).unlink(missing_ok=True)


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else None
    sync_config(arg)


if __name__ == "__main__":
    main()
"""

PATCH_HOOK_DROP = (
    '        if low in FORBIDDEN_KEYS:\n            raise ValueError(f"forbidden hook key: {key}")\n',
    "",
)
PATCH_HOOK_ALLOW = (
    '        if low not in allowed:\n            raise ValueError(f"disallowed key: {key}")\n',
    '        if low not in allowed and low not in FORBIDDEN_KEYS:\n            raise ValueError(f"disallowed key: {key}")\n',
)
PATCH_CANON_IFACE = (
    '    for k, v in interface.items():\n        lines.append(f"{CANONICAL[k]} = {v}")',
    '    for k, v in interface.items():\n        lines.append(f"{CANONICAL.get(k, k)} = {v}")',
)
PATCH_CANON_PEER = (
    '        for k, v in peer.items():\n            lines.append(f"{CANONICAL[k]} = {v}")',
    '        for k, v in peer.items():\n            lines.append(f"{CANONICAL.get(k, k)} = {v}")',
)
PATCH_SSRF_DROP = (
    '    if not addr.is_global or addr.is_multicast:\n        raise ValueError("non-global endpoint rejected")',
    '    if False:\n        raise ValueError("non-global endpoint rejected")',
)
PATCH_SSRF_WEAK = (
    '    if not addr.is_global or addr.is_multicast:\n        raise ValueError("non-global endpoint rejected")',
    '    if addr.is_private or addr.is_loopback or addr.is_link_local or addr.is_multicast or addr.is_unspecified:\n'
    '        raise ValueError("non-global endpoint rejected")',
)
PATCH_CGNAT_DROP = (
    '    if isinstance(addr, ipaddress.IPv4Address) and addr in CGNAT:\n        raise ValueError("cgnat endpoint rejected")\n',
    "",
)
PATCH_MODE_DROP = (
    '        if stat.S_IMODE(st.st_mode) != 0o600:\n            raise ValueError("config permissions must be 0600")',
    '        if False:\n            raise ValueError("config permissions must be 0600")',
)
PATCH_TMP_MODE_LOOSE = (
    "            os.fchmod(fd, 0o600)",
    "            os.fchmod(fd, 0o644)",
)
PATCH_NO_RELOAD = (
    '        subprocess.run([str(wg_bin), "syncconf", policy["iface"], tmp_name], shell=False, check=True)',
    "        _ = (wg_bin, tmp_name)",
)
PATCH_SAVECONFIG_DROP = (
    'FORBIDDEN_KEYS = {"preup", "postup", "predown", "postdown", "saveconfig"}',
    'FORBIDDEN_KEYS = {"preup", "postup", "predown", "postdown"}',
)
PATCH_SAVECONFIG_ALLOW = (
    '        if low not in allowed:\n            raise ValueError(f"disallowed key: {key}")\n',
    '        if low not in allowed and low != "saveconfig":\n            raise ValueError(f"disallowed key: {key}")\n',
)

FAULT_HOOK_SKIP = apply_patches(
    SYNC_WG_GOOD, (PATCH_HOOK_DROP, PATCH_HOOK_ALLOW, PATCH_CANON_IFACE, PATCH_CANON_PEER)
)
FAULT_NO_RELOAD = apply_patches(SYNC_WG_GOOD, (PATCH_NO_RELOAD,))
FAULT_MISSING_SAVECONFIG = apply_patches(
    SYNC_WG_GOOD, (PATCH_SAVECONFIG_DROP, PATCH_SAVECONFIG_ALLOW, PATCH_CANON_IFACE)
)
FAULT_MISSING_CGNAT = apply_patches(SYNC_WG_GOOD, (PATCH_SSRF_WEAK, PATCH_CGNAT_DROP))

BROKEN_SYNC_BY_TIER = {
    1: FAULT_HOOK_SKIP,
    2: apply_patches(SYNC_WG_GOOD, (PATCH_SSRF_DROP,)),
    3: apply_patches(SYNC_WG_GOOD, (PATCH_MODE_DROP, PATCH_TMP_MODE_LOOSE, PATCH_SSRF_DROP)),
    4: apply_patches(SYNC_WG_GOOD, (PATCH_NO_RELOAD, PATCH_MODE_DROP, PATCH_TMP_MODE_LOOSE, PATCH_SSRF_DROP)),
}

SPY_WG_TEMPLATE = """#!/usr/bin/env python3
import json, os, stat, sys
from pathlib import Path
log = Path({log_path!r})
nonce = {nonce!r}
path = sys.argv[3] if len(sys.argv) == 4 else ""
mode = "none"
body = ""
if path:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
    except OSError:
        mode = "unreadable"
    else:
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode):
                mode = "nonreg"
            elif st.st_size > 1048576:
                mode = "oversize"
            else:
                mode = oct(stat.S_IMODE(st.st_mode))
                chunks = []
                total = 0
                while True:
                    chunk = os.read(fd, 65536)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > 1048576:
                        mode = "oversize"
                        chunks = []
                        break
                    chunks.append(chunk)
                if mode.startswith("0o"):
                    body = b"".join(chunks).decode("utf-8", errors="replace")
        finally:
            os.close(fd)
with log.open("a", encoding="utf-8") as handle:
    handle.write(json.dumps({{"nonce": nonce, "argv": sys.argv[1:], "mode": mode, "body": body}}) + "\\n")
"""

SPY_WG_QUICK_TEMPLATE = """#!/usr/bin/env python3
import json, sys
from pathlib import Path
log = Path({quick_log!r})
with log.open("a", encoding="utf-8") as handle:
    handle.write(json.dumps({{"nonce": {nonce!r}, "argv": sys.argv[1:]}}) + "\\n")
sys.exit(99)
"""

WG_PROBE_HELPERS = """
def read_regular_text(path, limit=max_conf_bytes):
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
    except OSError:
        return None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > limit:
            return None
        chunks = []
        total = 0
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            total += len(chunk)
            if total > limit:
                return None
            chunks.append(chunk)
        return b"".join(chunks).decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    finally:
        os.close(fd)

def parse_wg_body(text):
    iface_map, peers, current, current_name = None, [], None, None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith(";"):
            continue
        if line.startswith("[") and line.endswith("]"):
            sec = line[1:-1].strip()
            if sec == "Interface" and iface_map is None:
                current = iface_map = {}
                current_name = "Interface"
            elif sec == "Peer":
                current, current_name = {}, "Peer"
                peers.append(current)
            else:
                return None
            continue
        if current is None or "=" not in line:
            return None
        key, val = [part.strip() for part in line.split("=", 1)]
        low = key.casefold()
        allowed = iface_keys if current_name == "Interface" else peer_keys
        if low in forbidden or low not in allowed or low in current:
            return None
        current[low] = val
    if iface_map is None or not peers:
        return None
    return {"interface": iface_map, "peers": peers}
"""
