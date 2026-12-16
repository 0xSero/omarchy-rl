#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/.config
printf '%s' W0RlZmF1bHQgQXBwbGljYXRpb25zXQojIFBlcnNvbmFsIGRlZmF1bHQgZGFsY2VlaWJqYwp4LXNjaGVtZS1oYW5kbGVyL21lbW8tZGFsY2VlaWJqYz1tZW1vLWRhbGNlZWliamMuZGVza3RvcDsKeC1zY2hlbWUtaGFuZGxlci9vbWEtZGFsY2VlaWJqYz1idW5kbGUtZGFsY2VlaWJqYy5kZXNrdG9wOwoKW0FkZGVkIEFzc29jaWF0aW9uc10KeC1zY2hlbWUtaGFuZGxlci9vbWEtZGFsY2VlaWJqYz1idW5kbGUtZGFsY2VlaWJqYy5kZXNrdG9wOwo= | base64 -d > /home/omarchy/.config/mimeapps.list

# Reference repair steps
chmod +x /home/omarchy/.local/bin/bundle-dalceeibjc
update-desktop-database /home/omarchy/.local/share/applications
