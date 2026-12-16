#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/session-workbench
printf '%s' YmFzaCBsb2dpbiBbUFJPRklMRV0gcHJpbnRzIHRoZSBIeXBybGFuZCBzdGFydHVwIHBsYW4gd2l0aG91dCBzdGFydGluZyBzZXJ2aWNlcy4KU291cmNlIGVudi5kLyouY29uZiBpbiBvcmRlciBhbmQgZXhwb3J0IHRoZSBmaW5hbCB2YWx1ZXMgdG8gY2hpbGQgcHJvY2Vzc2VzLgpSZXF1aXJlIEh5cHJsYW5kIG9uIFdheWxhbmQsIGEgZGlzcGxheSwgYW5kIGJvdGggeGRnLWRlc2t0b3AtcG9ydGFsIGFuZCBpdHMKSHlwcmxhbmQgYmFja2VuZCBhY3RpdmUuIFRoZSBidW5kbGVkIHN5c3RlbWN0bCByZWFkcyBQUk9GSUxFL3VuaXRzLgpFbWl0IG9uZSBleGVjLW9uY2UgcGVyIGFwcHMubGlzdCBlbnRyeSwgaW4gb3JkZXIsIHdpdGggV0FZTEFORF9ESVNQTEFZLgpXaGVuIGVuYWJsZWQsIHN0YXJ0IGh5cHJpZGxlIHdpdGggdGhlIHByb2ZpbGUncyBsb2NrIGFuZCBpZGxlIGRlbGF5cywgaW4gdGhhdApvcmRlci4gUmVxdWlyZSAwIDwgbG9jayA8IGlkbGUuIERpc2FibGVkIHBvbGljeSBvbWl0cyBvbmx5IGh5cHJpZGxlLgpJbnZhbGlkIHNldHRpbmdzIG9yIHVuYXZhaWxhYmxlIHNlcnZpY2VzIG11c3QgZmFpbCB3aXRob3V0IGEgcGFydGlhbCBwbGFuLgo= | base64 -d > /home/omarchy/session-workbench/README.md
mkdir -p /home/omarchy/session-workbench
printf '%s' c2V0IC1ldQp3aGlsZSByZWFkIC1yIGFwcDsgZG8KICBwcmludGYgJ2V4ZWMtb25jZSA9IGVudiBXQVlMQU5EX0RJU1BMQVk9JXMgJXNcbicgIiRXQVlMQU5EX0RJU1BMQVkiICIkYXBwIgpkb25lIDwgIiRQUk9GSUxFL2FwcHMubGlzdCIK | base64 -d > /home/omarchy/session-workbench/autostart.sh
mkdir -p /home/omarchy/session-workbench/bin
printf '%s' IyEvYmluL2Jhc2gKW1sgJDEgPT0gLS11c2VyICYmICQyID09IGlzLWFjdGl2ZSAmJiAkMyA9PSAtLXF1aWV0IF1dIHx8IGV4aXQgMgpncmVwIC1xeCBhY3RpdmUgIiRQUk9GSUxFL3VuaXRzLyQ0Igo= | base64 -d > /home/omarchy/session-workbench/bin/systemctl
mkdir -p /home/omarchy/session-workbench/demo
printf '%s' d2F5YmFyCndhbGtlciAtLWdhcHBsaWNhdGlvbi1zZXJ2aWNlCm1ha28K | base64 -d > /home/omarchy/session-workbench/demo/apps.list
mkdir -p /home/omarchy/session-workbench/demo/env.d
printf '%s' WERHX0NVUlJFTlRfREVTS1RPUD1IeXBybGFuZApYREdfU0VTU0lPTl9UWVBFPXdheWxhbmQKV0FZTEFORF9ESVNQTEFZPXdheWxhbmQtMAo= | base64 -d > /home/omarchy/session-workbench/demo/env.d/10-base.conf
mkdir -p /home/omarchy/session-workbench/demo/env.d
printf '%s' V0FZTEFORF9ESVNQTEFZPXdheWxhbmQtMwpJRExFX1BPTElDWT1lbmFibGVkCkxPQ0tfU0VDT05EUz0yNDAKSURMRV9TRUNPTkRTPTQyMAo= | base64 -d > '/home/omarchy/session-workbench/demo/env.d/80-local desk.conf'
mkdir -p /home/omarchy/session-workbench/demo/units
printf '%s' YWN0aXZlCg== | base64 -d > /home/omarchy/session-workbench/demo/units/xdg-desktop-portal-hyprland.service
mkdir -p /home/omarchy/session-workbench/demo/units
printf '%s' YWN0aXZlCg== | base64 -d > /home/omarchy/session-workbench/demo/units/xdg-desktop-portal.service
mkdir -p /home/omarchy/session-workbench
printf '%s' c2V0IC1ldW8gcGlwZWZhaWwKZXhwb3J0IFBST0ZJTEU9JHsxOi1kZW1vfQpleHBvcnQgUEFUSD0iJFBXRC9iaW46JFBBVEgiCnNvdXJjZSBwcm9maWxlLnNoCmJhc2ggcmVhZHkuc2gKcG9saWN5PSQoYmFzaCBwb2xpY3kuc2gpCmJhc2ggYXV0b3N0YXJ0LnNoCmlmIFtbIC1uICRwb2xpY3kgXV07IHRoZW4gcHJpbnRmICclc1xuJyAiJHBvbGljeSI7IGZpCg== | base64 -d > /home/omarchy/session-workbench/login
mkdir -p /home/omarchy/session-workbench/notes
printf '%s' IyBIaXN0b3J5CgotIE1vdmVkIHRoZSBsdW1lbiBrZXliaW5kaW5nIHRvIFNVUEVSK0wuCi0gUmVuYW1lZCB0aGUgb3BhbCBwcm9maWxlOyBvbGQgbmFtZSBrZXB0IGFzIGFuIGFsaWFzLgotIENsZWFuZWQgdXAgc3RhbGUgY29tbWVudHMgaW4gdGhlIGhlbHBlcnMuCg== | base64 -d > /home/omarchy/session-workbench/notes/HISTORY.md
mkdir -p /home/omarchy/session-workbench
printf '%s' c2V0IC1ldQppZiBbWyAkSURMRV9QT0xJQ1kgPT0gZW5hYmxlZCBdXTsgdGhlbgogIGxvY2s9JExPQ0tfU0VDT05EUwogIGlkbGU9JElETEVfU0VDT05EUwogIFtbICRsb2NrID1+IF5bMS05XVswLTldKiQgJiYgJGlkbGUgPX4gXlsxLTldWzAtOV0qJCBdXQogICgoIDAgPCBsb2NrICYmIGxvY2sgPCBpZGxlICkpCiAgcHJpbnRmICdleGVjLW9uY2UgPSBlbnYgTE9DS19TRUNPTkRTPSVzIElETEVfU0VDT05EUz0lcyBoeXByaWRsZVxuJyAiJGxvY2siICIkaWRsZSIKZWxzZQogIFtbICRJRExFX1BPTElDWSA9PSBkaXNhYmxlZCBdXQpmaQo= | base64 -d > /home/omarchy/session-workbench/policy.sh
mkdir -p /home/omarchy/session-workbench
printf '%s' c2V0IC1hCmZvciBwcm9maWxlIGluICIkUFJPRklMRSIvZW52LmQvKi5jb25mOyBkbwogIHNvdXJjZSAiJHByb2ZpbGUiCmRvbmUKc2V0ICthCg== | base64 -d > /home/omarchy/session-workbench/profile.sh
mkdir -p /home/omarchy/session-workbench
printf '%s' c2V0IC1ldQpbWyAkWERHX1NFU1NJT05fVFlQRSA9PSB3YXlsYW5kICYmICRYREdfQ1VSUkVOVF9ERVNLVE9QID09IEh5cHJsYW5kICYmIC1uICRXQVlMQU5EX0RJU1BMQVkgXV0KZm9yIHVuaXQgaW4geGRnLWRlc2t0b3AtcG9ydGFsIHhkZy1kZXNrdG9wLXBvcnRhbC1oeXBybGFuZDsgZG8KICBzeXN0ZW1jdGwgLS11c2VyIGlzLWFjdGl2ZSAtLXF1aWV0ICIkdW5pdC5zZXJ2aWNlIgpkb25lCg== | base64 -d > /home/omarchy/session-workbench/ready.sh

# Environment fixture initialization
chmod +x /home/omarchy/session-workbench/bin/systemctl
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
