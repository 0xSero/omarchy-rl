#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/.config/spool-ioahkjolfd
printf '%s' UVVFVUVfSU9BSEtKT0xGRD0ic3Bvb2wtaW9haGtqb2xmZCBiYXRjaCA0MyIK | base64 -d > /home/omarchy/.config/spool-ioahkjolfd/job.env
mkdir -p /home/omarchy/.config/systemd/user
printf '%s' W1NlcnZpY2VdClR5cGU9b25lc2hvdApFeGVjU3RhcnQ9L3Vzci9iaW4vdHJ1ZQojIHBlcnNvbmFsIG1lbW8gaW9haGtqb2xmZAo= | base64 -d > /home/omarchy/.config/systemd/user/spool-ioahkjolfd-notes.service
mkdir -p /home/omarchy/.config/systemd/user
printf '%s' W1VuaXRdCkRlc2NyaXB0aW9uPVByZXBhcmUgc3Bvb2wtaW9haGtqb2xmZApbU2VydmljZV0KVHlwZT1vbmVzaG90CkV4ZWNTdGFydD0vdXNyL2Jpbi90cnVlCg== | base64 -d > /home/omarchy/.config/systemd/user/spool-ioahkjolfd-prepare.service
mkdir -p /home/omarchy/.config/systemd/user
printf '%s' W1BhdGhdClVuaXQ9c3Bvb2wtaW9haGtqb2xmZC5zZXJ2aWNlClBhdGhDaGFuZ2VkPSVoL0luY29taW5nL3Nwb29sLWlvYWhram9sZmQucmVhZHkK | base64 -d > /home/omarchy/.config/systemd/user/spool-ioahkjolfd.path
mkdir -p /home/omarchy/.config/systemd/user
printf '%s' W1VuaXRdClJlcXVpcmVzPXNwb29sLWlvYWhram9sZmQtcHJlcGFyZS5zZXJ2aWNlCkFmdGVyPXNwb29sLWlvYWhram9sZmQtcHJlcGFyZS5zZXJ2aWNlCltTZXJ2aWNlXQpUeXBlPWV4ZWMKRW52aXJvbm1lbnRGaWxlPSVoLy5jb25maWcvc3Bvb2wtaW9haGtqb2xmZC9qb2IuZW52CkV4ZWNTdGFydD0vdXNyL2Jpbi9mYWxzZQo= | base64 -d > /home/omarchy/.config/systemd/user/spool-ioahkjolfd.service
mkdir -p /home/omarchy/.config/systemd/user/spool-ioahkjolfd.service.d
printf '%s' W1NlcnZpY2VdCkV4ZWNTdGFydD0KRXhlY1N0YXJ0PSIvaG9tZS9vbWFyY2h5Ly5sb2NhbC9saWIvc3Bvb2wtaW9haGtqb2xmZC9wcm9jZXNzIHF1ZXVlIiAiLS1sYW5lPWdyZWVuIDEyIgo= | base64 -d > /home/omarchy/.config/systemd/user/spool-ioahkjolfd.service.d/override.conf
mkdir -p /home/omarchy/.config/systemd/user
printf '%s' W1RpbWVyXQpVbml0PXNwb29sLWlvYWhram9sZmQuc2VydmljZQpPbkNhbGVuZGFyPVR1ZSAqLSotKiAxMToxOTowMApQZXJzaXN0ZW50PXllcwo= | base64 -d > /home/omarchy/.config/systemd/user/spool-ioahkjolfd.timer
mkdir -p /home/omarchy/.local/lib/spool-ioahkjolfd
printf '%s' IyEvYmluL2Jhc2gKc2V0IC1ldQpbWyAkIyA9PSAxIF1dCnByaW50ZiAiJXNcbiIgIiRRVUVVRV9JT0FIS0pPTEZEIiAiJDEiCg== | base64 -d > '/home/omarchy/.local/lib/spool-ioahkjolfd/process queue'

# Environment fixture initialization
set -euo pipefail
cd /home/omarchy
chmod +x '/home/omarchy/.local/lib/spool-ioahkjolfd/process queue'
mkdir -p /home/omarchy/Incoming
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
