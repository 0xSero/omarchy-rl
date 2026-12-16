#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/cursor-fixups-lempncafhi
printf '%s' cm9vdCA9IHRydWUKClsqXQppbmRlbnRfc3R5bGUgPSBzcGFjZQppbmRlbnRfc2l6ZSA9IDQKaW5zZXJ0X2ZpbmFsX25ld2xpbmUgPSB0cnVlCg== | base64 -d > /home/omarchy/cursor-fixups-lempncafhi/.editorconfig
mkdir -p /home/omarchy/cursor-fixups-lempncafhi
printf '%s' IyBhc3QgY3Vyc29yIHdvcmthcm91bmQKCmBwcm92aXNpb24uc2hgIGlzIHJ1biBvbmNlIHBlciB1c2VyIGR1cmluZyBwcm92aXNpb25pbmcgYW5kIGFnYWluIGFmdGVyIHVwZGF0ZXMuCkl0IHNvdXJjZXMgYGxpYi9zeXNmcy5zaGAgZm9yIHRoZSBoYXJkd2FyZSBjaGVjay4KCkVudmlyb25tZW50IG92ZXJyaWRlcywgdXNlZCBieSB0aGUgaW5zdGFsbGVyIHRlc3RzOgoKLSBgU1lTRlNfUk9PVGA6IHN5c2ZzIHRyZWUgdG8gaW5zcGVjdCAoZGVmYXVsdCBgL3N5c2ApCi0gYEhZUFJfTE9PS05GRUVMYDogSHlwcmxhbmQgbG9vay1hbmQtZmVlbCBmaWxlIChkZWZhdWx0IGB+Ly5jb25maWcvaHlwci9sb29rbmZlZWwubHVhYCkKCmBzYW1wbGUtc3lzZnMvYCBob2xkcyBhIHNtYWxsIGNhcHR1cmVkIHRyZWUgZnJvbSBhIHRlc3QgbWFjaGluZS4K | base64 -d > /home/omarchy/cursor-fixups-lempncafhi/README.md
mkdir -p /home/omarchy/cursor-fixups-lempncafhi/lib
printf '%s' IyBncHVfZHJpdmVzX2Rpc3BsYXkgU1lTRlMgRFJJVkVSCiMgU3VjY2VlZHMgd2hlbiBhIFBDSSBkZXZpY2UgYm91bmQgdG8gRFJJVkVSIGV4cG9zZXMgYXQgbGVhc3Qgb25lIERSTSBjb25uZWN0b3IuCiMgQSBjb25uZWN0b3IgY291bnRzIHdoZXRoZXIgb3Igbm90IGEgbW9uaXRvciBpcyBwbHVnZ2VkIGluIHJpZ2h0IG5vdy4KZ3B1X2RyaXZlc19kaXNwbGF5KCkgewogIGxvY2FsIHN5c2ZzPSQxIHdhbnQ9JDIgZGV2IGJvdW5kIGNvbm4KICBmb3IgZGV2IGluICIkc3lzZnMiL2J1cy9wY2kvZGV2aWNlcy8qOyBkbwogICAgW1sgLUwgJGRldi9kcml2ZXIgXV0gfHwgY29udGludWUKICAgIGJvdW5kPSQoYmFzZW5hbWUgIiQocmVhZGxpbmsgIiRkZXYvZHJpdmVyIikiKQogICAgW1sgJGJvdW5kID09ICIkd2FudCIgXV0gfHwgY29udGludWUKICAgIHJldHVybiAwCiAgZG9uZQogIHJldHVybiAxCn0K | base64 -d > /home/omarchy/cursor-fixups-lempncafhi/lib/sysfs.sh
mkdir -p /home/omarchy/cursor-fixups-lempncafhi/logs
printf '%s' W2RlYnVnXSBqdW5pcGVyOiBsb2FkZWQgcHJvZmlsZQpbZGVidWddIGdhcm5ldDogZm9udCBjYWNoZSB1cCB0byBkYXRlCltpbmZvXSBsdW1lbjogbm8gcGVuZGluZyBtaWdyYXRpb25zCltkZWJ1Z10gbmltYnVzOiB0aGVtZSB1bmNoYW5nZWQK | base64 -d > /home/omarchy/cursor-fixups-lempncafhi/logs/nimbus.log
mkdir -p /home/omarchy/cursor-fixups-lempncafhi
printf '%s' IyEvYmluL2Jhc2gKIyBBcHBseSB0aGUgYXN0IGN1cnNvciB3b3JrYXJvdW5kIHdoZW4gdGhhdCBHUFUgYWN0dWFsbHkgZHJpdmVzIGEgZGlzcGxheS4KIyBTWVNGU19ST09UIGFuZCBIWVBSX0xPT0tORkVFTCBvdmVycmlkZSB0aGUgcmVhbCBwYXRocyAoc2VlIFJFQURNRS5tZCkuCnNldCAtZXUKaGVyZT0kKGNkICIkKGRpcm5hbWUgIiR7QkFTSF9TT1VSQ0VbMF19IikiICYmIHB3ZCkKc291cmNlICIkaGVyZS9saWIvc3lzZnMuc2giCgpzeXNmcz0ke1NZU0ZTX1JPT1Q6LS9zeXN9CmNvbmY9JHtIWVBSX0xPT0tORkVFTDotJEhPTUUvLmNvbmZpZy9oeXByL2xvb2tuZmVlbC5sdWF9CmxpbmU9J2N1cnNvci5ub19oYXJkd2FyZV9jdXJzb3JzID0gdHJ1ZSAtLSBhc3QgY3Vyc29yIHdvcmthcm91bmQnCgppZiBncHVfZHJpdmVzX2Rpc3BsYXkgIiRzeXNmcyIgYXN0OyB0aGVuCiAgbWtkaXIgLXAgIiQoZGlybmFtZSAiJGNvbmYiKSIKICBpZiBbWyAtcyAkY29uZiAmJiAtbiAkKHRhaWwgLWMgMSAiJGNvbmYiKSBdXSAmJiAhIGdyZXAgLXF4RiAtLSAiJGxpbmUiICIkY29uZiI7IHRoZW4KICAgIHByaW50ZiAnXG4nID4+ICIkY29uZiIKICBmaQogIFtbIC1lICRjb25mIF1dIHx8IDogPiAiJGNvbmYiCiAgZ3JlcCAtcXhGIC0tICIkbGluZSIgIiRjb25mIiB8fCBwcmludGYgJyVzXG4nICIkbGluZSIgPiAiJGNvbmYiCmZpCg== | base64 -d > /home/omarchy/cursor-fixups-lempncafhi/provision.sh

# Environment fixture initialization
set -eu
base=/home/omarchy/cursor-fixups-lempncafhi/sample-sysfs
mkdir -p "$base/devices/pci0000:00/0000:a3:00.0" "$base/bus/pci/devices"
ln -s "../../../devices/pci0000:00/0000:a3:00.0" "$base/bus/pci/devices/0000:a3:00.0"
mkdir -p "$base/bus/pci/drivers/ast"
ln -s "../../../bus/pci/drivers/ast" "$base/devices/pci0000:00/0000:a3:00.0/driver"
mkdir -p "$base/devices/pci0000:00/0000:a3:00.0/drm/card163/card163-HDMI-A-1" && echo connected > "$base/devices/pci0000:00/0000:a3:00.0/drm/card163/card163-HDMI-A-1/status"
mkdir -p "$base/devices/pci0000:00/0000:ae:00.0" "$base/bus/pci/devices"
ln -s "../../../devices/pci0000:00/0000:ae:00.0" "$base/bus/pci/devices/0000:ae:00.0"
mkdir -p "$base/bus/pci/drivers/xe"
ln -s "../../../bus/pci/drivers/xe" "$base/devices/pci0000:00/0000:ae:00.0/driver"
mkdir -p "$base/devices/pci0000:00/0000:ae:00.0/drm/card174/card174-DVI-D-1" && echo disconnected > "$base/devices/pci0000:00/0000:ae:00.0/drm/card174/card174-DVI-D-1/status"
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
