#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/match-board
printf '%s' UnVuIG1hdGNoLWJvYXJkLnNoIFFVRVJZLi4uIGluIHRoaXMgZGlyZWN0b3J5LiBVc2UgdGhlIGZpcnN0IHJlYWRhYmxlCmNvbXBhdGlibGUgZmlsZSAocHJvYyBiZWZvcmUgc3lzKSwgZXZlbiB3aGVuIGVtcHR5LiBNYXRjaCBhbnkgY29tcGxldGUgTlVMIGZpZWxkCmxpdGVyYWxseSBhZ2FpbnN0IGFueSBxdWVyeSB3aXRoIEMtbG9jYWxlIGNhc2UgZm9sZGluZy4gU2lsZW50IGV4aXQgMCBmb3IgYSBtYXRjaCwKMSBvdGhlcndpc2UsIGluY2x1ZGluZyBhYnNlbnQgc291cmNlcyBhbmQgbm8gcXVlcmllcy4KUnVuIHdpdGggYmFzaCBmcm9tIGEgZGlzcG9zYWJsZSBjb3B5IG9mIHRoaXMgZGlyZWN0b3J5LiBVc2UgSE9NRT0kUFdEL2hvbWUsIFBBVEg9JFBXRC9iaW46L3Vzci9iaW4sIExDX0FMTD1DIGFuZCBUUkFDRSBwb2ludGluZyB0byBhbiBlbXB0eSBsb2cuIFVubGVzcyBzcGVjaWZpZWQsIGtlZXAgc3Rkb3V0IGFuZCBzdGRlcnIgZW1wdHkuCg== | base64 -d > /home/omarchy/match-board/README.md
mkdir -p /home/omarchy/match-board
printf '%s' IyEvYmluL2Jhc2gKZXhwb3J0IExDX0FMTD1DCnNob3B0IC1zIG5vY2FzZW1hdGNoCmZvciBzcmMgaW4gcHJvYy9kZXZpY2UtdHJlZS9jb21wYXRpYmxlIHN5cy9maXJtd2FyZS9kZXZpY2V0cmVlL2Jhc2UvY29tcGF0aWJsZTsgZG8KICBbWyAtciAkc3JjIF1dIHx8IGNvbnRpbnVlCiAgd2hpbGUgSUZTPSByZWFkIC1yIC1kICcnIGlkOyBkbwogICAgZm9yIHF1ZXJ5IGluICIkQCI7IGRvCiAgICAgIFtbICRpZCA9PSAiJHF1ZXJ5IiBdXSAmJiBleGl0IDAKICAgIGRvbmUKICBkb25lIDwgIiRzcmMiCiAgYnJlYWsKZG9uZQpleGl0IDEK | base64 -d > /home/omarchy/match-board/match-board.sh
mkdir -p /home/omarchy/match-board/proc/device-tree
printf '%s' bGFiLGVsbTcwLXBybwBsYWIsZWxtNzAqAA== | base64 -d > /home/omarchy/match-board/proc/device-tree/compatible
mkdir -p /home/omarchy/match-board
printf '%s' bGFiLGVsbTcwCkxBQixlbG03MCoK | base64 -d > /home/omarchy/match-board/queries.txt
mkdir -p /home/omarchy/match-board/sys/firmware/devicetree/base
printf '%s' bGFiLGVsbTcwAA== | base64 -d > /home/omarchy/match-board/sys/firmware/devicetree/base/compatible

# Environment fixture initialization
set -euo pipefail
cd /home/omarchy
cd /home/omarchy/match-board
:
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
