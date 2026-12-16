#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/rl-ctr/stack_amhiiahdnp
printf '%s' dG9rZW5zLwouZW52Cg== | base64 -d > /home/omarchy/rl-ctr/stack_amhiiahdnp/.dockerignore
mkdir -p /home/omarchy/rl-ctr/stack_amhiiahdnp
printf '%s' Q09NUE9TRV9QUk9KRUNUX05BTUU9YmVuY2hfYW1oaWlhaGRucAo= | base64 -d > /home/omarchy/rl-ctr/stack_amhiiahdnp/.env
mkdir -p /home/omarchy/rl-ctr/stack_amhiiahdnp
printf '%s' RlJPTSBidXN5Ym94OjEuMzcKQ09QWSBlbnRyeXBvaW50LnNoIGhlYWx0aGNoZWNrLnNoIC9zcnYvClVTRVIgMApFTlRSWVBPSU5UIC9zcnYvZW50cnlwb2ludC5zaApDTUQgWyJzbGVlcCIsICIzNjAwIl0K | base64 -d > /home/omarchy/rl-ctr/stack_amhiiahdnp/Dockerfile
mkdir -p /home/omarchy/rl-ctr/stack_amhiiahdnp
printf '%s' c2VydmljZXM6CiAgbWV0ZXItYW1oaWlhaGRucDoKICAgIGJ1aWxkOiAuCiAgICB1c2VyOiAiMjMzOToyMzM5IgogICAgcHJpdmlsZWdlZDogdHJ1ZQogICAgcmVhZF9vbmx5OiB0cnVlCiAgICB0bXBmczoKICAgICAgLSAvdG1wCiAgICBwb3J0czoKICAgICAgLSAiMC4wLjAuMDoyNDAwMjo4MTU1IgogICAgc2VjcmV0czoKICAgICAgLSBkaWFsX2FtaGlpYWhkbnAKICAgIGVudmlyb25tZW50OgogICAgICBNRVRFUl9GSUxFOiAvcnVuL3NlY3JldHMvZGlhbF9hbWhpaWFoZG5wCiAgICBoZWFsdGhjaGVjazoKICAgICAgdGVzdDoKICAgICAgICAtIENNRAogICAgICAgIC0gL3Nydi9oZWFsdGhjaGVjay5zaAogICAgICAgIC0gL3RtcC9yZWFkeQogIHRpY2tlci1hbWhpaWFoZG5wOgogICAgaW1hZ2U6IGJ1c3lib3g6MS4zNwogICAgdXNlcjogIjIzNDA6MjM0MCIKICAgIHJlYWRfb25seTogdHJ1ZQogICAgY29tbWFuZDoKICAgICAgLSBzbGVlcAogICAgICAtICIzNjAwIgpzZWNyZXRzOgogIGRpYWxfYW1oaWlhaGRucDoKICAgIGZpbGU6IC4vdG9rZW5zL2RpYWxfYW1oaWlhaGRucAo= | base64 -d > /home/omarchy/rl-ctr/stack_amhiiahdnp/compose.yaml
mkdir -p /home/omarchy/rl-ctr/stack_amhiiahdnp
printf '%s' IyEvYmluL3NoCnNldCAtZXUKJCoK | base64 -d > /home/omarchy/rl-ctr/stack_amhiiahdnp/entrypoint.sh
mkdir -p /home/omarchy/rl-ctr/stack_amhiiahdnp
printf '%s' IyEvYmluL3NoCnNldCAtZXUKdGVzdCAtZiAiJDEiICYmIHRlc3QgIiQoY2F0IC0tICIkMSIpIiA9IHJlYWR5Cg== | base64 -d > /home/omarchy/rl-ctr/stack_amhiiahdnp/healthcheck.sh
mkdir -p /home/omarchy/rl-ctr/stack_amhiiahdnp/tokens
printf '%s' c3ludGhldGljLTM1ZmY2OTMwNmNjYQo= | base64 -d > /home/omarchy/rl-ctr/stack_amhiiahdnp/tokens/dial_amhiiahdnp

# Environment fixture initialization
set -euo pipefail
cd /home/omarchy/rl-ctr/stack_amhiiahdnp
chmod 755 entrypoint.sh healthcheck.sh
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
