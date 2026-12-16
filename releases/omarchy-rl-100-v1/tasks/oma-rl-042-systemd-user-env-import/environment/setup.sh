#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/desktop-boot-kgelfhfjof
printf '%s' cm9vdCA9IHRydWUKClsqXQppbmRlbnRfc3R5bGUgPSBzcGFjZQppbmRlbnRfc2l6ZSA9IDIKaW5zZXJ0X2ZpbmFsX25ld2xpbmUgPSB0cnVlCg== | base64 -d > /home/omarchy/desktop-boot-kgelfhfjof/.editorconfig
mkdir -p /home/omarchy/desktop-boot-kgelfhfjof/environment.d
printf '%s' RURJVE9SPW52aW0KWERHX1NFU1NJT05fVFlQRT13YXlsYW5kCg== | base64 -d > /home/omarchy/desktop-boot-kgelfhfjof/environment.d/desktop.conf
mkdir -p /home/omarchy/desktop-boot-kgelfhfjof/lib
printf '%s' dW5zZXQgV0FZTEFORF9ESVNQTEFZCmV4cG9ydCBYREdfU0VTU0lPTl9UWVBFPXVua25vd24K | base64 -d > /home/omarchy/desktop-boot-kgelfhfjof/lib/exports.sh
mkdir -p /home/omarchy/desktop-boot-kgelfhfjof
printf '%s' IyEvYmluL2Jhc2gKc2V0IC1ldQpzb3VyY2UgIiQoZGlybmFtZSAiJDAiKS9saWIvZXhwb3J0cy5zaCIKc3lzdGVtY3RsIC0tdXNlciBpbXBvcnQtZW52aXJvbm1lbnQgWERHX1NFU1NJT05fVFlQRQpleGVjIGRlc2t0b3Atc2Vzc2lvbiAkQAo= | base64 -d > /home/omarchy/desktop-boot-kgelfhfjof/login.sh
mkdir -p /home/omarchy/desktop-boot-kgelfhfjof/systemd/user
printf '%s' W1VuaXRdCkRlc2NyaXB0aW9uPWNsaXBib2FyZC1zeW5jCgpbU2VydmljZV0KRXhlY1N0YXJ0PS91c3IvYmluL2NsaXBib2FyZC1zeW5jCg== | base64 -d > /home/omarchy/desktop-boot-kgelfhfjof/systemd/user/clipboard-sync.service
mkdir -p /home/omarchy/desktop-boot-kgelfhfjof/systemd/user/clipboard-sync.service.d
printf '%s' W1VuaXRdCkNvbmRpdGlvbkVudmlyb25tZW50PVhER19TRVNTSU9OX1RZUEU9d2F5bGFuZAo= | base64 -d > /home/omarchy/desktop-boot-kgelfhfjof/systemd/user/clipboard-sync.service.d/session.conf
mkdir -p /home/omarchy/desktop-boot-kgelfhfjof/theme
printf '%s' YWNjZW50ID0gIiMzMGFjZGMiCmZvcmVncm91bmQgPSAiI2QxZTA2NCIgICMgYmFzYWx0CmJhY2tncm91bmQgPSAiIzIwYTU3NCIK | base64 -d > /home/omarchy/desktop-boot-kgelfhfjof/theme/colors.toml
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
