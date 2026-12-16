#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/.config/relay-gjajfaimgi
printf '%s' UVVFVUVfR0pBSkZBSU1HST0icmVsYXktZ2phamZhaW1naSBiYXRjaCA3OSIK | base64 -d > /home/omarchy/.config/relay-gjajfaimgi/job.env
mkdir -p /home/omarchy/.config/systemd/user
printf '%s' W1VuaXRdCkRlc2NyaXB0aW9uPVByZXBhcmUgcmVsYXktZ2phamZhaW1naQpbU2VydmljZV0KVHlwZT1vbmVzaG90CkV4ZWNTdGFydD0vdXNyL2Jpbi90cnVlCg== | base64 -d > /home/omarchy/.config/systemd/user/relay-gjajfaimgi-prepare.service
mkdir -p /home/omarchy/.config/systemd/user
printf '%s' W1BhdGhdClVuaXQ9cmVsYXktZ2phamZhaW1naS5zZXJ2aWNlClBhdGhDaGFuZ2VkPSVoL0luY29taW5nL3JlbGF5LWdqYWpmYWltZ2kucmVhZHkK | base64 -d > /home/omarchy/.config/systemd/user/relay-gjajfaimgi.path
mkdir -p /home/omarchy/.config/systemd/user/relay-gjajfaimgi.service.d
printf '%s' W1NlcnZpY2VdCkV4ZWNTdGFydD0KRXhlY1N0YXJ0PSIvaG9tZS9vbWFyY2h5Ly5sb2NhbC9saWIvcmVsYXktZ2phamZhaW1naS9wcm9jZXNzIHF1ZXVlIiAiLS1sYW5lPXNpbHZlciAyNyIK | base64 -d > /home/omarchy/.config/systemd/user/relay-gjajfaimgi.service.d/override.conf
mkdir -p /home/omarchy/.config/systemd/user
printf '%s' W1RpbWVyXQpVbml0PXJlbGF5LWdqYWpmYWltZ2kuc2VydmljZQpPbkNhbGVuZGFyPUZyaSAqLSotKiAyMToyNTowMApQZXJzaXN0ZW50PXllcwo= | base64 -d > /home/omarchy/.config/systemd/user/relay-gjajfaimgi.timer
