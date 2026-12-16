#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/.bashrc.d
printf '%s' ZXhwb3J0IFNJQkxJTkdfT0NHQkdGQ09LTz1wcmVzZXJ2ZWQK | base64 -d > /home/omarchy/.bashrc.d/20-sibling.sh
mkdir -p /home/omarchy/.bashrc.d
printf '%s' c291cmNlICIvaG9tZS9vbWFyY2h5Ly5jb25maWcvZW52aXJvbm1lbnQuZC8zMC1hdGxhcy1vY2diZ2Zjb2tvLmNvbmYiCnNvdXJjZSAiL2hvbWUvb21hcmNoeS8uY29uZmlnL2Vudmlyb25tZW50LmQvODUtYXRsYXMtb2NnYmdmY29rby5jb25mIgpleHBvcnQgUFJPRklMRV9PQ0dCR0ZDT0tPCmV4cG9ydCBQQVRIPSIvaG9tZS9vbWFyY2h5Ly5sb2NhbC9iaW46L2hvbWUvb21hcmNoeS8uY2FjaGUvYXRsYXMtb2NnYmdmY29rby9zaGltczokUEFUSCIK | base64 -d > /home/omarchy/.bashrc.d/76-atlas-ocgbgfcoko.sh
mkdir -p /home/omarchy/.cache/atlas-ocgbgfcoko/shims
printf '%s' IyEvYmluL2Jhc2gKZWNobyBvYnNvbGV0ZQpleGl0IDkK | base64 -d > /home/omarchy/.cache/atlas-ocgbgfcoko/shims/atlas-ocgbgfcoko
mkdir -p /home/omarchy/.config/environment.d
printf '%s' UFJPRklMRV9PQ0dCR0ZDT0tPPXNhbmQtMzQ1Cg== | base64 -d > /home/omarchy/.config/environment.d/30-atlas-ocgbgfcoko.conf
mkdir -p /home/omarchy/.config/environment.d
printf '%s' UFJPRklMRV9PQ0dCR0ZDT0tPPWxlZ2FjeQo= | base64 -d > /home/omarchy/.config/environment.d/85-atlas-ocgbgfcoko.conf
mkdir -p /home/omarchy/.local/lib/atlas-ocgbgfcoko
printf '%s' IyEvYmluL2Jhc2gKc2V0IC1ldQpwcmludGYgIiVzXDAiICIkUFJPRklMRV9PQ0dCR0ZDT0tPIiAiJEAiCg== | base64 -d > '/home/omarchy/.local/lib/atlas-ocgbgfcoko/real tool'
mkdir -p /home/omarchy/dotfiles/atlas-ocgbgfcoko/bin
printf '%s' IyEvYmluL2Jhc2gKc2V0IC1ldW8gcGlwZWZhaWwKZXhlYyAiL2hvbWUvb21hcmNoeS8ubG9jYWwvbGliL2F0bGFzLW9jZ2JnZmNva28vcmVhbCB0b29sIiAkQAo= | base64 -d > /home/omarchy/dotfiles/atlas-ocgbgfcoko/bin/atlas-ocgbgfcoko

# Environment fixture initialization
set -euo pipefail
cd /home/omarchy
mkdir -p /home/omarchy/.local/bin
chmod +x /home/omarchy/dotfiles/atlas-ocgbgfcoko/bin/atlas-ocgbgfcoko '/home/omarchy/.local/lib/atlas-ocgbgfcoko/real tool' /home/omarchy/.cache/atlas-ocgbgfcoko/shims/atlas-ocgbgfcoko
ln -sfn ../../dotfiles/atlas-ocgbgfcoko/bin/atlas-ocgbgfcoko /home/omarchy/.local/bin/atlas-ocgbgfcoko
printf '\n%s\n' 'for f in "/home/omarchy/.bashrc.d"/*.sh; do source "$f"; done; unset f' | tee -a /home/omarchy/.bashrc /home/omarchy/.bash_profile >/dev/null
ln -sfn ./atlas-ocgbgfcoko /home/omarchy/.local/bin/atlas-ocgbgfcoko
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
