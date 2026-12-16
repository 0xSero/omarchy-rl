#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/.config
printf '%s' W0RlZmF1bHQgQXBwbGljYXRpb25zXQojIFBlcnNvbmFsIGRlZmF1bHQgYWlsYWltZ29oZwp4LXNjaGVtZS1oYW5kbGVyL21lbW8tYWlsYWltZ29oZz1tZW1vLWFpbGFpbWdvaGcuZGVza3RvcDsKeC1zY2hlbWUtaGFuZGxlci9vbWEtYWlsYWltZ29oZz1tZW1vLWFpbGFpbWdvaGcuZGVza3RvcDsKCltBZGRlZCBBc3NvY2lhdGlvbnNdCngtc2NoZW1lLWhhbmRsZXIvb21hLWFpbGFpbWdvaGc9bHVtZW4tYWlsYWltZ29oZy5kZXNrdG9wOwoKW1JlbW92ZWQgQXNzb2NpYXRpb25zXQp4LXNjaGVtZS1oYW5kbGVyL29tYS1haWxhaW1nb2hnPWx1bWVuLWFpbGFpbWdvaGcuZGVza3RvcDsK | base64 -d > /home/omarchy/.config/mimeapps.list
mkdir -p /home/omarchy/.local/bin
printf '%s' IyEvYmluL2Jhc2gKc2V0IC1ldW8gcGlwZWZhaWwKZXhlYyAiL2hvbWUvb21hcmNoeS8ubG9jYWwvbGliL2x1bWVuLWFpbGFpbWdvaGcvY2FwdHVyZSIgIiRAIgo= | base64 -d > /home/omarchy/.local/bin/lumen-ailaimgohg
mkdir -p /home/omarchy/.local/lib/lumen-ailaimgohg
printf '%s' IyEvYmluL2Jhc2gKcHJpbnRmICIlc1wwIiAiJEAiCg== | base64 -d > /home/omarchy/.local/lib/lumen-ailaimgohg/capture
mkdir -p /home/omarchy/.local/share/applications
printf '%s' W0Rlc2t0b3AgRW50cnldClR5cGU9QXBwbGljYXRpb24KTmFtZT1sdW1lbi1haWxhaW1nb2hnCkV4ZWM9L2hvbWUvb21hcmNoeS8ubG9jYWwvYmluL2x1bWVuLWFpbGFpbWdvaGcgLS1jaGFubmVsPTU3MyAldQpNaW1lVHlwZT14LXNjaGVtZS1oYW5kbGVyL29tYS1haWxhaW1nb2hnOwpDYXRlZ29yaWVzPVV0aWxpdHk7ClRlcm1pbmFsPWZhbHNlCg== | base64 -d > /home/omarchy/.local/share/applications/lumen-ailaimgohg.desktop
mkdir -p /home/omarchy/.local/share/applications
printf '%s' W0Rlc2t0b3AgRW50cnldClR5cGU9QXBwbGljYXRpb24KTmFtZT1NZW1vCkV4ZWM9L3Vzci9iaW4vdHJ1ZSAldQpNaW1lVHlwZT14LXNjaGVtZS1oYW5kbGVyL21lbW8tYWlsYWltZ29oZzsK | base64 -d > /home/omarchy/.local/share/applications/memo-ailaimgohg.desktop

# Environment fixture initialization
set -euo pipefail
cd /home/omarchy
chmod +x /home/omarchy/.local/bin/lumen-ailaimgohg /home/omarchy/.local/lib/lumen-ailaimgohg/capture
update-desktop-database /home/omarchy/.local/share/applications
sed -i '\|^x-scheme-handler/oma-ailaimgohg=|d' /home/omarchy/.local/share/applications/mimeinfo.cache
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
