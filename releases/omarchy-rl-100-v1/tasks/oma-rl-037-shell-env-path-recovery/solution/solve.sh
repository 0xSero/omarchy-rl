#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/.bashrc.d
printf '%s' c291cmNlICIvaG9tZS9vbWFyY2h5Ly5jb25maWcvZW52aXJvbm1lbnQuZC8zMC1hdGxhcy1vY2diZ2Zjb2tvLmNvbmYiCnNvdXJjZSAiL2hvbWUvb21hcmNoeS8uY29uZmlnL2Vudmlyb25tZW50LmQvODUtYXRsYXMtb2NnYmdmY29rby5jb25mIgpleHBvcnQgUFJPRklMRV9PQ0dCR0ZDT0tPCmlmIFtbICRQQVRIICE9ICIvaG9tZS9vbWFyY2h5Ly5sb2NhbC9iaW46L2hvbWUvb21hcmNoeS8uY2FjaGUvYXRsYXMtb2NnYmdmY29rby9zaGltczoiKiBdXTsgdGhlbgogIGRpcnM9IjokUEFUSDoiCiAgZGlycz0ke2RpcnMvIjovaG9tZS9vbWFyY2h5Ly5sb2NhbC9iaW46Ii86fQogIGV4cG9ydCBQQVRIPSIvaG9tZS9vbWFyY2h5Ly5sb2NhbC9iaW46L2hvbWUvb21hcmNoeS8uY2FjaGUvYXRsYXMtb2NnYmdmY29rby9zaGltczoke2RpcnM6MTotMX0iCiAgdW5zZXQgZGlycwpmaQo= | base64 -d > /home/omarchy/.bashrc.d/76-atlas-ocgbgfcoko.sh
mkdir -p /home/omarchy/.config/environment.d
printf '%s' IyBleHRyYSBwcm9maWxlIG9jZ2JnZmNva28K | base64 -d > /home/omarchy/.config/environment.d/85-atlas-ocgbgfcoko.conf
mkdir -p /home/omarchy/dotfiles/atlas-ocgbgfcoko/bin
printf '%s' IyEvYmluL2Jhc2gKc2V0IC1ldW8gcGlwZWZhaWwKZXhlYyAiL2hvbWUvb21hcmNoeS8ubG9jYWwvbGliL2F0bGFzLW9jZ2JnZmNva28vcmVhbCB0b29sIiAiJEAiCg== | base64 -d > /home/omarchy/dotfiles/atlas-ocgbgfcoko/bin/atlas-ocgbgfcoko

# Reference repair steps
ln -sfn ../../dotfiles/atlas-ocgbgfcoko/bin/atlas-ocgbgfcoko /home/omarchy/.local/bin/atlas-ocgbgfcoko
