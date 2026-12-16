#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/editor-bridge-nejdkjfanm
printf '%s' UnVuIGJhc2ggbm90ZXMuc2ggb3BlbiBQQVRIIHRvIHNlbGVjdCBhIGRvY3VtZW50LiBQYXNzIGl0cyBvdXRwdXQgYXMgUEFUSCB0byBzYXZlLgo= | base64 -d > /home/omarchy/editor-bridge-nejdkjfanm/README.md
mkdir -p /home/omarchy/editor-bridge-nejdkjfanm/lib
printf '%s' Y2hlY2tfcGF0aCgpIHsKICBsb2NhbCBwPSQxCiAgaWYgW1sgLWQgJHAgXV07IHRoZW4KICAgIGVjaG8gImRpcmVjdG9yeTogJHAiID4mMgogICAgZXhpdCA2CiAgZWxpZiBbWyAtZSAkcCAmJiAhIC1yICRwIF1dOyB0aGVuCiAgICBlY2hvICJ1bnJlYWRhYmxlOiAkcCIgPiYyCiAgICBleGl0IDQKICBmaQp9Cg== | base64 -d > /home/omarchy/editor-bridge-nejdkjfanm/lib/open.sh
mkdir -p /home/omarchy/editor-bridge-nejdkjfanm
printf '%s' IyEvYmluL2Jhc2gKc2V0IC1ldQpzb3VyY2UgIiQoZGlybmFtZSAiJDAiKS9saWIvb3Blbi5zaCIKcGF0aD0kMgpjaGVja19wYXRoICIkcGF0aCIKY2FzZSAkMSBpbgogIG9wZW4pIFtbIC1lICRwYXRoIF1dIHx8IHRvdWNoIC0tICIkcGF0aCIKICAgICAgICBwcmludGYgJyVzXG4nICIkcGF0aCIgOzsKICBzYXZlKSBta2RpciAtcCAtLSAiJChkaXJuYW1lIC0tICIkcGF0aCIpIgogICAgICAgIGNhdCA+ICIkcGF0aCIgOzsKICAqKSBleGl0IDEgOzsKZXNhYwo= | base64 -d > /home/omarchy/editor-bridge-nejdkjfanm/notes.sh
mkdir -p /home/omarchy/editor-bridge-nejdkjfanm/theme
printf '%s' YWNjZW50ID0gIiNjNWVlZDIiCmZvcmVncm91bmQgPSAiIzE1ZDJmZiIgICMgc2xhdGUKYmFja2dyb3VuZCA9ICIjY2NmM2U5Igo= | base64 -d > /home/omarchy/editor-bridge-nejdkjfanm/theme/colors.toml
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
