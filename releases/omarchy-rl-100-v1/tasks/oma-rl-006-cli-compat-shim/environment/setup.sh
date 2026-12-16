#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/cli_compat_shim-ciojfpedkm
printf '%s' c2V0IC1ldQpjYXNlICIkezEtfSIgaW4KICBoZWxwKSBlY2hvICdzaG93IGhlbHAnIDs7CiAgc2hvdykgY2F0IHNwbGFzaCA7OwogIGxvZ298c2V0LWJnfHBhaW50KSBlY2hvICdkZXByZWNhdGVkOiB1c2UgY29sb3JzLnRvbWwnICA7OwogICopIGV4aXQgMTI3IDs7CmVzYWMK | base64 -d > /home/omarchy/cli_compat_shim-ciojfpedkm/helper.sh
mkdir -p /home/omarchy/cli_compat_shim-ciojfpedkm
printf '%s' Z2JnbGlpZG4K | base64 -d > /home/omarchy/cli_compat_shim-ciojfpedkm/splash
mkdir -p /home/omarchy/cli_compat_shim-ciojfpedkm
printf '%s' c2V0IC1lCmJhc2ggaGVscGVyLnNoIGxvZ28gIm9sZCBsb2dvLnBuZyIKYmFzaCBoZWxwZXIuc2ggc2V0LWJnICJvbGQgbG9nby5wbmciCmJhc2ggaGVscGVyLnNoIHBhaW50ICJvbGQgbG9nby5wbmciCmVjaG8gcmVmcmVzaGVkCg== | base64 -d > /home/omarchy/cli_compat_shim-ciojfpedkm/theme-set
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
