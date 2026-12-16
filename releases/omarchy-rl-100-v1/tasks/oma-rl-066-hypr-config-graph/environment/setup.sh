#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/.config/hypr/rl_profile_bidnbplbdi
printf '%s' aGwudW5iaW5kKCJTVVBFUiArIENUUkwgKyBTIikKaGwuYmluZCgiU1VQRVIgKyBDVFJMICsgUyIsIGhsLmRzcC5leGVjX2NtZCgiZm9vdCIpKQo= | base64 -d > /home/omarchy/.config/hypr/rl_profile_bidnbplbdi/fallback.lua
mkdir -p /home/omarchy/.config/hypr/rl_profile_bidnbplbdi
printf '%s' ZG9maWxlKCIvaG9tZS9vbWFyY2h5Ly5jb25maWcvaHlwci9ybF9wcm9maWxlX2JpZG5icGxiZGkvcGVyc29uYWwubHVhIikKZG9maWxlKCIvaG9tZS9vbWFyY2h5Ly5jb25maWcvaHlwci9ybF9wcm9maWxlX2JpZG5icGxiZGkvZmFsbGJhY2subHVhIikKZG9maWxlKCIvaG9tZS9vbWFyY2h5Ly5jb25maWcvaHlwci9ybF9wcm9maWxlX2JpZG5icGxiZGkvb3V0cHV0cy5sdWEiKQo= | base64 -d > /home/omarchy/.config/hypr/rl_profile_bidnbplbdi/hyprland.lua
mkdir -p /home/omarchy/.config/hypr/rl_profile_bidnbplbdi
printf '%s' LS0gUGVyc29uYWwgbm90ZSBiaWRuYnBsYmRpOiBrZWVwIHRoaXMgY29tbWVudCB2ZXJiYXRpbS4KaGwudW5iaW5kKCJTVVBFUiArIENUUkwgKyBTIikKaGwuYmluZCgiU1VQRVIgKyBDVFJMICsgUyIsIGhsLmRzcC5leGVjX2NtZCgiaHlwcmN0bCBkaXNwYXRjaCB3b3Jrc3BhY2UgMiIpKQo= | base64 -d > /home/omarchy/.config/hypr/rl_profile_bidnbplbdi/keys.lua
mkdir -p /home/omarchy/.config/hypr/rl_profile_bidnbplbdi
printf '%s' aGwubW9uaXRvcih7IG91dHB1dCA9ICJIRE1JLUEtMSIsIG1vZGUgPSAicHJlZmVycmVkIiwgcG9zaXRpb24gPSAiYXV0byIsIHNjYWxlID0gMiB9KQpobC53b3Jrc3BhY2VfcnVsZSh7IHdvcmtzcGFjZSA9ICIyIiwgbW9uaXRvciA9ICJIRE1JLUEtMSIgfSkKaGwud2luZG93X3J1bGUoeyBtYXRjaCA9IHsgY2xhc3MgPSAiXlByaXNtYmlkbmJwbGJkaSQiIH0sIHdvcmtzcGFjZSA9ICIyIHNpbGVudCIgfSkKZG9maWxlKCIvaG9tZS9vbWFyY2h5Ly5jb25maWcvaHlwci9ybF9wcm9maWxlX2JpZG5icGxiZGkva2V5cy5sdWEiKQo= | base64 -d > /home/omarchy/.config/hypr/rl_profile_bidnbplbdi/outputs.lua
mkdir -p /home/omarchy/.config/hypr/rl_profile_bidnbplbdi
printf '%s' aGwuYmluZCgiU1VQRVIgKyBGMTEiLCBobC5kc3AuZXhlY19jbWQoImZvb3QgLS10aXRsZT1ub3RlcyIpKQo= | base64 -d > /home/omarchy/.config/hypr/rl_profile_bidnbplbdi/personal.lua

# Environment fixture initialization
set -euo pipefail
cd /home/omarchy
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
