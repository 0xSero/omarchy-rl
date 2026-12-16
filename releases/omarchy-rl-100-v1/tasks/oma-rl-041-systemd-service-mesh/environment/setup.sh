#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/.config/relay-gjajfaimgi
printf '%s' T0xEX1FVRVVFPSJyZWxheS1namFqZmFpbWdpIGJhdGNoIDc5Igo= | base64 -d > /home/omarchy/.config/relay-gjajfaimgi/job.env
mkdir -p /home/omarchy/.config/systemd/user
printf '%s' W1NlcnZpY2VdClR5cGU9b25lc2hvdApFeGVjU3RhcnQ9L3Vzci9iaW4vdHJ1ZQojIHBlcnNvbmFsIG1lbW8gZ2phamZhaW1naQo= | base64 -d > /home/omarchy/.config/systemd/user/relay-gjajfaimgi-notes.service
mkdir -p /home/omarchy/.config/systemd/user
printf '%s' W1VuaXRdCkFmdGVyPXJlbGF5LWdqYWpmYWltZ2kuc2VydmljZQpEZXNjcmlwdGlvbj1QcmVwYXJlIHJlbGF5LWdqYWpmYWltZ2kKW1NlcnZpY2VdClR5cGU9b25lc2hvdApFeGVjU3RhcnQ9L3Vzci9iaW4vdHJ1ZQo= | base64 -d > /home/omarchy/.config/systemd/user/relay-gjajfaimgi-prepare.service
mkdir -p /home/omarchy/.config/systemd/user
printf '%s' W1BhdGhdClVuaXQ9cmVsYXktZ2phamZhaW1naS5zZXJ2aWNlClBhdGhDaGFuZ2VkPSVoL0luY29taW5nL3JlbGF5LWdqYWpmYWltZ2kub2xkCg== | base64 -d > /home/omarchy/.config/systemd/user/relay-gjajfaimgi.path
mkdir -p /home/omarchy/.config/systemd/user
printf '%s' W1VuaXRdClJlcXVpcmVzPXJlbGF5LWdqYWpmYWltZ2ktcHJlcGFyZS5zZXJ2aWNlCkFmdGVyPXJlbGF5LWdqYWpmYWltZ2ktcHJlcGFyZS5zZXJ2aWNlCltTZXJ2aWNlXQpUeXBlPWV4ZWMKRW52aXJvbm1lbnRGaWxlPSVoLy5jb25maWcvcmVsYXktZ2phamZhaW1naS9qb2IuZW52CkV4ZWNTdGFydD0vdXNyL2Jpbi9mYWxzZQo= | base64 -d > /home/omarchy/.config/systemd/user/relay-gjajfaimgi.service
mkdir -p /home/omarchy/.config/systemd/user/relay-gjajfaimgi.service.d
printf '%s' W1NlcnZpY2VdCkV4ZWNTdGFydD0iL2hvbWUvb21hcmNoeS8ubG9jYWwvbGliL3JlbGF5LWdqYWpmYWltZ2kvcHJvY2VzcyBxdWV1ZSIgIi0tbGFuZT1zaWx2ZXIgMjciCg== | base64 -d > /home/omarchy/.config/systemd/user/relay-gjajfaimgi.service.d/override.conf
mkdir -p /home/omarchy/.config/systemd/user
printf '%s' W1RpbWVyXQpVbml0PXJlbGF5LWdqYWpmYWltZ2kuc2VydmljZQpPbkNhbGVuZGFyPUZyaSAqLSotKiAyMToyNTowMApQZXJzaXN0ZW50PW5vCg== | base64 -d > /home/omarchy/.config/systemd/user/relay-gjajfaimgi.timer
mkdir -p /home/omarchy/.local/lib/relay-gjajfaimgi
printf '%s' IyEvYmluL2Jhc2gKc2V0IC1ldQpbWyAkIyA9PSAxIF1dCnByaW50ZiAiJXNcbiIgIiRRVUVVRV9HSkFKRkFJTUdJIiAiJDEiCg== | base64 -d > '/home/omarchy/.local/lib/relay-gjajfaimgi/process queue'

# Environment fixture initialization
set -euo pipefail
cd /home/omarchy
chmod +x '/home/omarchy/.local/lib/relay-gjajfaimgi/process queue'
mkdir -p /home/omarchy/Incoming
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
