#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/rl-ctr/stack_cgelbdfmoi
printf '%s' dG9rZW5zLwouZW52Cg== | base64 -d > /home/omarchy/rl-ctr/stack_cgelbdfmoi/.dockerignore
mkdir -p /home/omarchy/rl-ctr/stack_cgelbdfmoi
printf '%s' Q09NUE9TRV9QUk9KRUNUX05BTUU9YmVuY2hfY2dlbGJkZm1vaQo= | base64 -d > /home/omarchy/rl-ctr/stack_cgelbdfmoi/.env
mkdir -p /home/omarchy/rl-ctr/stack_cgelbdfmoi
printf '%s' RlJPTSBidXN5Ym94OjEuMzcKQ09QWSBlbnRyeXBvaW50LnNoIGhlYWx0aGNoZWNrLnNoIC9zcnYvClVTRVIgMApFTlRSWVBPSU5UIC9zcnYvZW50cnlwb2ludC5zaApDTUQgWyJzbGVlcCIsICIzNjAwIl0K | base64 -d > /home/omarchy/rl-ctr/stack_cgelbdfmoi/Dockerfile
mkdir -p /home/omarchy/rl-ctr/stack_cgelbdfmoi
printf '%s' c2VydmljZXM6CiAgbWV0ZXItY2dlbGJkZm1vaToKICAgIGJ1aWxkOiAuCiAgICB1c2VyOiAiNTYwMzo1NjAzIgogICAgcHJpdmlsZWdlZDogdHJ1ZQogICAgcmVhZF9vbmx5OiB0cnVlCiAgICB0bXBmczoKICAgICAgLSAvdG1wCiAgICBwb3J0czoKICAgICAgLSAiMC4wLjAuMDoyNDE3MDo5MzAxIgogICAgc2VjcmV0czoKICAgICAgLSBkaWFsX2NnZWxiZGZtb2kKICAgIGVudmlyb25tZW50OgogICAgICBNRVRFUjogc3ludGhldGljLTE2NzBiZDVhODdhZgogICAgaGVhbHRoY2hlY2s6CiAgICAgIHRlc3Q6CiAgICAgICAgLSBDTUQKICAgICAgICAtIC9zcnYvaGVhbHRoY2hlY2suc2gKICAgICAgICAtIC90bXAvcmVhZHkKICB0aWNrZXItY2dlbGJkZm1vaToKICAgIGltYWdlOiBidXN5Ym94OjEuMzcKICAgIHVzZXI6ICI1NjA0OjU2MDQiCiAgICByZWFkX29ubHk6IHRydWUKICAgIGNvbW1hbmQ6CiAgICAgIC0gc2xlZXAKICAgICAgLSAiMzYwMCIKc2VjcmV0czoKICBkaWFsX2NnZWxiZGZtb2k6CiAgICBmaWxlOiAuL3Rva2Vucy9kaWFsX2NnZWxiZGZtb2kK | base64 -d > /home/omarchy/rl-ctr/stack_cgelbdfmoi/compose.yaml
mkdir -p /home/omarchy/rl-ctr/stack_cgelbdfmoi
printf '%s' IyEvYmluL3NoCnNldCAtZXUKJCoK | base64 -d > /home/omarchy/rl-ctr/stack_cgelbdfmoi/entrypoint.sh
mkdir -p /home/omarchy/rl-ctr/stack_cgelbdfmoi
printf '%s' IyEvYmluL3NoCmdyZXAgLXEgcmVhZHkgIiQxIgo= | base64 -d > /home/omarchy/rl-ctr/stack_cgelbdfmoi/healthcheck.sh
mkdir -p /home/omarchy/rl-ctr/stack_cgelbdfmoi/tokens
printf '%s' c3ludGhldGljLTE2NzBiZDVhODdhZgo= | base64 -d > /home/omarchy/rl-ctr/stack_cgelbdfmoi/tokens/dial_cgelbdfmoi

# Environment fixture initialization
set -euo pipefail
cd /home/omarchy/rl-ctr/stack_cgelbdfmoi
chmod 755 entrypoint.sh healthcheck.sh
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
