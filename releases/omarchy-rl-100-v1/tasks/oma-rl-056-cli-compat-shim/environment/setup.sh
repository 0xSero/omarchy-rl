#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/cli_compat_shim-cmioifeobk
printf '%s' c2V0IC1ldQpjYXNlICIkezEtfSIgaW4KICBoZWxwKSBlY2hvICdzaG93IGhlbHAnIDs7CiAgc2hvdykgY2F0IHNwbGFzaCA7OwogIGxvZ298c3BsYXNoLXNldHxib290LWFydHxzZXQtYmcpIGVjaG8gJ2RlcHJlY2F0ZWQ6IHVzZSBjb2xvcnMudG9tbCcgPiYyIDs7CiAgKikgZXhpdCAxMjcgOzsKZXNhYwo= | base64 -d > /home/omarchy/cli_compat_shim-cmioifeobk/helper.sh
mkdir -p /home/omarchy/cli_compat_shim-cmioifeobk
printf '%s' aG1lYWlmZ2wK | base64 -d > /home/omarchy/cli_compat_shim-cmioifeobk/splash
mkdir -p /home/omarchy/cli_compat_shim-cmioifeobk
printf '%s' c2V0IC1lCmJhc2ggaGVscGVyLnNoIGxvZ28gIm9sZCBsb2dvLnBuZyIKYmFzaCBoZWxwZXIuc2ggc3BsYXNoLXNldCAib2xkIGxvZ28ucG5nIgpiYXNoIGhlbHBlci5zaCBib290LWFydCAib2xkIGxvZ28ucG5nIgpiYXNoIGhlbHBlci5zaCBzZXQtYmcgIm9sZCBsb2dvLnBuZyIKZWNobyByZWZyZXNoZWQK | base64 -d > /home/omarchy/cli_compat_shim-cmioifeobk/theme-set
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
