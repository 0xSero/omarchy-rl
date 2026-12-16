#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/.config/hypr/rl_profile_ainehocmdn
printf '%s' aGwudW5iaW5kKCJTVVBFUiArIENUUkwgKyBQIikKaGwuYmluZCgiU1VQRVIgKyBDVFJMICsgUCIsIGhsLmRzcC5leGVjX2NtZCgiZm9vdCIpKQo= | base64 -d > /home/omarchy/.config/hypr/rl_profile_ainehocmdn/fallback.lua
mkdir -p /home/omarchy/.config/hypr/rl_profile_ainehocmdn
printf '%s' ZG9maWxlKCIvaG9tZS9vbWFyY2h5Ly5jb25maWcvaHlwci9ybF9wcm9maWxlX2FpbmVob2NtZG4vcGVyc29uYWwubHVhIikKZG9maWxlKCIvaG9tZS9vbWFyY2h5Ly5jb25maWcvaHlwci9ybF9wcm9maWxlX2FpbmVob2NtZG4vcGxhY2VtZW50Lmx1YSIpCmRvZmlsZSgiL2hvbWUvb21hcmNoeS8uY29uZmlnL2h5cHIvcmxfcHJvZmlsZV9haW5laG9jbWRuL2ZhbGxiYWNrLmx1YSIpCg== | base64 -d > /home/omarchy/.config/hypr/rl_profile_ainehocmdn/hyprland.lua
mkdir -p /home/omarchy/.config/hypr/rl_profile_ainehocmdn
printf '%s' LS0gUGVyc29uYWwgbm90ZSBhaW5laG9jbWRuOiBrZWVwIHRoaXMgY29tbWVudCB2ZXJiYXRpbS4KaGwudW5iaW5kKCJTVVBFUiArIENUUkwgKyBQIikKaGwuYmluZCgiU1VQRVIgKyBDVFJMICsgUCIsIGhsLmRzcC5leGVjX2NtZCgiaHlwcmN0bCBkaXNwYXRjaCB3b3Jrc3BhY2UgMTMiKSkK | base64 -d > /home/omarchy/.config/hypr/rl_profile_ainehocmdn/keys.lua
mkdir -p /home/omarchy/.config/hypr/rl_profile_ainehocmdn
printf '%s' aGwuYmluZCgiU1VQRVIgKyBGMTEiLCBobC5kc3AuZXhlY19jbWQoImZvb3QgLS10aXRsZT1ub3RlcyIpKQo= | base64 -d > /home/omarchy/.config/hypr/rl_profile_ainehocmdn/personal.lua
mkdir -p /home/omarchy/.config/hypr/rl_profile_ainehocmdn
printf '%s' aGwubW9uaXRvcih7IG91dHB1dCA9ICJEUC00IiwgbW9kZSA9ICJwcmVmZXJyZWQiLCBwb3NpdGlvbiA9ICJhdXRvIiwgc2NhbGUgPSAxLjI1IH0pCmhsLndvcmtzcGFjZV9ydWxlKHsgd29ya3NwYWNlID0gIjEzIiwgbW9uaXRvciA9ICJEUC00IiB9KQpobC53aW5kb3dfcnVsZSh7IG1hdGNoID0geyBjbGFzcyA9ICJeT3JiaXRhaW5laG9jbWRuJCIgfSwgd29ya3NwYWNlID0gIjEzIHNpbGVudCIgfSkKZG9maWxlKCIvaG9tZS9vbWFyY2h5Ly5jb25maWcvaHlwci9ybF9wcm9maWxlX2FpbmVob2NtZG4va2V5cy5sdWEiKQo= | base64 -d > /home/omarchy/.config/hypr/rl_profile_ainehocmdn/placement.lua

# Environment fixture initialization
set -euo pipefail
cd /home/omarchy
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
