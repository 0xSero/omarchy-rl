#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/desktop-boot-lkhjbibkfe/environment.d
printf '%s' RURJVE9SPW52aW0K | base64 -d > /home/omarchy/desktop-boot-lkhjbibkfe/environment.d/desktop.conf
mkdir -p /home/omarchy/desktop-boot-lkhjbibkfe/lib
printf '%s' IyBMb2NhbCBsb2dpbiBwcm9maWxlClhER19DVVJSRU5UX0RFU0tUT1A9SHlwcmxhbmQK | base64 -d > /home/omarchy/desktop-boot-lkhjbibkfe/lib/exports.sh
mkdir -p /home/omarchy/desktop-boot-lkhjbibkfe/notes
printf '%s' IyBIaXN0b3J5CgotIE1vdmVkIHRoZSBxdWFydHoga2V5YmluZGluZyB0byBTVVBFUitCLgotIFJlbmFtZWQgdGhlIGFtYmVyIHByb2ZpbGU7IG9sZCBuYW1lIGtlcHQgYXMgYW4gYWxpYXMuCi0gQ2xlYW5lZCB1cCBzdGFsZSBjb21tZW50cyBpbiB0aGUgaGVscGVycy4K | base64 -d > /home/omarchy/desktop-boot-lkhjbibkfe/notes/HISTORY.md
mkdir -p /home/omarchy/desktop-boot-lkhjbibkfe
printf '%s' IyEvYmluL2Jhc2gKc2V0IC1ldQpzb3VyY2UgIiQoZGlybmFtZSAiJDAiKS9saWIvZXhwb3J0cy5zaCIKc3lzdGVtY3RsIC0tdXNlciBpbXBvcnQtZW52aXJvbm1lbnQgWERHX0NVUlJFTlRfREVTS1RPUApleGVjIGRlc2t0b3Atc2Vzc2lvbiAkQAo= | base64 -d > /home/omarchy/desktop-boot-lkhjbibkfe/start-session.sh
mkdir -p /home/omarchy/desktop-boot-lkhjbibkfe/systemd/user
printf '%s' W1VuaXRdCkRlc2NyaXB0aW9uPWZpbGUtaW5kZXgKCltTZXJ2aWNlXQpFeGVjU3RhcnQ9L3Vzci9iaW4vZmlsZS1pbmRleAo= | base64 -d > /home/omarchy/desktop-boot-lkhjbibkfe/systemd/user/file-index.service
mkdir -p /home/omarchy/desktop-boot-lkhjbibkfe/systemd/user/file-index.service.d
printf '%s' W1VuaXRdCkNvbmRpdGlvbkVudmlyb25tZW50PVhER19DVVJSRU5UX0RFU0tUT1A9SHlwcmxhbmQK | base64 -d > /home/omarchy/desktop-boot-lkhjbibkfe/systemd/user/file-index.service.d/session.conf
mkdir -p /home/omarchy/desktop-boot-lkhjbibkfe/theme
printf '%s' YWNjZW50ID0gIiM3NGE0OTMiCmZvcmVncm91bmQgPSAiIzk1ZGMyOSIgICMganVuaXBlcgpiYWNrZ3JvdW5kID0gIiNjN2EwYmMiCg== | base64 -d > /home/omarchy/desktop-boot-lkhjbibkfe/theme/colors.toml
mkdir -p /home/omarchy/desktop-boot-lkhjbibkfe/waybar
printf '%s' I2Nsb2NrIHsgbWFyZ2luOiAwIDZweDsgfQojdHJheSB7IHBhZGRpbmc6IDAgMnB4OyB9Cg== | base64 -d > /home/omarchy/desktop-boot-lkhjbibkfe/waybar/style.css
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
