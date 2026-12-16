#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/.config
printf '%s' W0RlZmF1bHQgQXBwbGljYXRpb25zXQojIFBlcnNvbmFsIGRlZmF1bHQgZGFsY2VlaWJqYwp4LXNjaGVtZS1oYW5kbGVyL21lbW8tZGFsY2VlaWJqYz1tZW1vLWRhbGNlZWliamMuZGVza3RvcDsKeC1zY2hlbWUtaGFuZGxlci9vbWEtZGFsY2VlaWJqYz1tZW1vLWRhbGNlZWliamMuZGVza3RvcDsKCltBZGRlZCBBc3NvY2lhdGlvbnNdCngtc2NoZW1lLWhhbmRsZXIvb21hLWRhbGNlZWliamM9YnVuZGxlLWRhbGNlZWliamMuZGVza3RvcDsKCltSZW1vdmVkIEFzc29jaWF0aW9uc10KeC1zY2hlbWUtaGFuZGxlci9vbWEtZGFsY2VlaWJqYz1idW5kbGUtZGFsY2VlaWJqYy5kZXNrdG9wOwo= | base64 -d > /home/omarchy/.config/mimeapps.list
mkdir -p /home/omarchy/.local/bin
printf '%s' IyEvYmluL2Jhc2gKc2V0IC1ldW8gcGlwZWZhaWwKZXhlYyAiL2hvbWUvb21hcmNoeS8ubG9jYWwvbGliL2J1bmRsZS1kYWxjZWVpYmpjL2NhcHR1cmUiICIkQCIK | base64 -d > /home/omarchy/.local/bin/bundle-dalceeibjc
mkdir -p /home/omarchy/.local/lib/bundle-dalceeibjc
printf '%s' IyEvYmluL2Jhc2gKcHJpbnRmICIlc1wwIiAiJEAiCg== | base64 -d > /home/omarchy/.local/lib/bundle-dalceeibjc/capture
mkdir -p /home/omarchy/.local/share/applications
printf '%s' W0Rlc2t0b3AgRW50cnldClR5cGU9QXBwbGljYXRpb24KTmFtZT1idW5kbGUtZGFsY2VlaWJqYwpFeGVjPS9ob21lL29tYXJjaHkvLmxvY2FsL2Jpbi9idW5kbGUtZGFsY2VlaWJqYyAtLWNoYW5uZWw9ODExICV1Ck1pbWVUeXBlPXgtc2NoZW1lLWhhbmRsZXIvb21hLWRhbGNlZWliamM7CkNhdGVnb3JpZXM9VXRpbGl0eTsKVGVybWluYWw9ZmFsc2UK | base64 -d > /home/omarchy/.local/share/applications/bundle-dalceeibjc.desktop
mkdir -p /home/omarchy/.local/share/applications
printf '%s' W0Rlc2t0b3AgRW50cnldClR5cGU9QXBwbGljYXRpb24KTmFtZT1NZW1vCkV4ZWM9L3Vzci9iaW4vdHJ1ZSAldQpNaW1lVHlwZT14LXNjaGVtZS1oYW5kbGVyL21lbW8tZGFsY2VlaWJqYzsK | base64 -d > /home/omarchy/.local/share/applications/memo-dalceeibjc.desktop

# Environment fixture initialization
set -euo pipefail
cd /home/omarchy
chmod +x /home/omarchy/.local/bin/bundle-dalceeibjc /home/omarchy/.local/lib/bundle-dalceeibjc/capture
update-desktop-database /home/omarchy/.local/share/applications
sed -i '\|^x-scheme-handler/oma-dalceeibjc=|d' /home/omarchy/.local/share/applications/mimeinfo.cache
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
