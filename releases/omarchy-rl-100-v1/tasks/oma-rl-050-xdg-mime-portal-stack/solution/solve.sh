#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/.config
printf '%s' W0RlZmF1bHQgQXBwbGljYXRpb25zXQojIFBlcnNvbmFsIGRlZmF1bHQgYWlsYWltZ29oZwp4LXNjaGVtZS1oYW5kbGVyL21lbW8tYWlsYWltZ29oZz1tZW1vLWFpbGFpbWdvaGcuZGVza3RvcDsKeC1zY2hlbWUtaGFuZGxlci9vbWEtYWlsYWltZ29oZz1sdW1lbi1haWxhaW1nb2hnLmRlc2t0b3A7CgpbQWRkZWQgQXNzb2NpYXRpb25zXQp4LXNjaGVtZS1oYW5kbGVyL29tYS1haWxhaW1nb2hnPWx1bWVuLWFpbGFpbWdvaGcuZGVza3RvcDsK | base64 -d > /home/omarchy/.config/mimeapps.list

# Reference repair steps
chmod +x /home/omarchy/.local/bin/lumen-ailaimgohg
update-desktop-database /home/omarchy/.local/share/applications
