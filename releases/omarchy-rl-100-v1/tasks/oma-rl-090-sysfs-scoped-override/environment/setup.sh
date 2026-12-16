#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/gpu-provision-fieemobphp
printf '%s' IyBhc3QgY3Vyc29yIHF1aXJrCgpgc2V0dXAtZ3B1LnNoYCBpcyBydW4gb25jZSBwZXIgdXNlciBkdXJpbmcgcHJvdmlzaW9uaW5nIGFuZCBhZ2FpbiBhZnRlciB1cGRhdGVzLgpJdCBzb3VyY2VzIGBsaWIvc3lzZnMuc2hgIGZvciB0aGUgaGFyZHdhcmUgY2hlY2suCgpFbnZpcm9ubWVudCBvdmVycmlkZXMsIHVzZWQgYnkgdGhlIGluc3RhbGxlciB0ZXN0czoKCi0gYFNZU0ZTX1JPT1RgOiBzeXNmcyB0cmVlIHRvIGluc3BlY3QgKGRlZmF1bHQgYC9zeXNgKQotIGBIWVBSX0xPT0tORkVFTGA6IEh5cHJsYW5kIGxvb2stYW5kLWZlZWwgZmlsZSAoZGVmYXVsdCBgfi8uY29uZmlnL2h5cHIvbG9va25mZWVsLmx1YWApCgpgc2FtcGxlLXN5c2ZzL2AgaG9sZHMgYSBzbWFsbCBjYXB0dXJlZCB0cmVlIGZyb20gYSB0ZXN0IG1hY2hpbmUuCg== | base64 -d > /home/omarchy/gpu-provision-fieemobphp/README.md
mkdir -p /home/omarchy/gpu-provision-fieemobphp/hypr
printf '%s' IyBMb2NhbCBvdmVycmlkZXMsIGxvYWRlZCBhZnRlciB0aGUgT21hcmNoeSBkZWZhdWx0cwpiaW5kZCA9IFNVUEVSIFNISUZULCBQLCBFbWJlciwgZXhlYywgb21hcmNoeS1sYXVuY2gtb3ItZm9jdXMgbHVtZW4KYmluZGQgPSBTVVBFUiBBTFQsIFosIFRvZ2dsZSBiYXIsIGV4ZWMsIHBraWxsIC1TSUdVU1IxIHdheWJhcgo= | base64 -d > /home/omarchy/gpu-provision-fieemobphp/hypr/bindings.conf
mkdir -p /home/omarchy/gpu-provision-fieemobphp/lib
printf '%s' IyBncHVfZHJpdmVzX2Rpc3BsYXkgU1lTRlMgRFJJVkVSCiMgU3VjY2VlZHMgd2hlbiBhIFBDSSBkZXZpY2UgYm91bmQgdG8gRFJJVkVSIGV4cG9zZXMgYXQgbGVhc3Qgb25lIERSTSBjb25uZWN0b3IuCiMgQSBjb25uZWN0b3IgY291bnRzIHdoZXRoZXIgb3Igbm90IGEgbW9uaXRvciBpcyBwbHVnZ2VkIGluIHJpZ2h0IG5vdy4KZ3B1X2RyaXZlc19kaXNwbGF5KCkgewogIGxvY2FsIHN5c2ZzPSQxIHdhbnQ9JDIgZGV2IGJvdW5kIGNvbm4KICBmb3IgZGV2IGluICIkc3lzZnMiL2J1cy9wY2kvZGV2aWNlcy8qOyBkbwogICAgW1sgLUwgJGRldi9kcml2ZXIgXV0gfHwgY29udGludWUKICAgIGJvdW5kPSQoYmFzZW5hbWUgIiQocmVhZGxpbmsgIiRkZXYvZHJpdmVyIikiKQogICAgW1sgJGJvdW5kID09ICIkd2FudCIgXV0gfHwgY29udGludWUKICAgIGZvciBjb25uIGluICIkZGV2Ii9kcm0vY2FyZCovY2FyZCotKjsgZG8KICAgICAgW1sgLWQgJGNvbm4gXV0gJiYgcmV0dXJuIDAKICAgIGRvbmUKICBkb25lCiAgcmV0dXJuIDEKfQo= | base64 -d > /home/omarchy/gpu-provision-fieemobphp/lib/sysfs.sh
mkdir -p /home/omarchy/gpu-provision-fieemobphp/logs
printf '%s' W2luZm9dIG1lc2E6IHJlZnJlc2hlZCBpY29uIGNhY2hlCltkZWJ1Z10gZmpvcmQ6IG5vIHBlbmRpbmcgbWlncmF0aW9ucwpbZGVidWddIG5pbWJ1czoga2V5Ym9hcmQgbGF5b3V0IHJlc3RvcmVkCltpbmZvXSBkdW5lOiBza2lwcGVkIG9wdGlvbmFsIHBsdWdpbgo= | base64 -d > /home/omarchy/gpu-provision-fieemobphp/logs/harbor.log
mkdir -p /home/omarchy/gpu-provision-fieemobphp
printf '%s' IyEvYmluL2Jhc2gKIyBBcHBseSB0aGUgYXN0IGN1cnNvciBxdWlyayB3aGVuIHRoYXQgR1BVIGFjdHVhbGx5IGRyaXZlcyBhIGRpc3BsYXkuCiMgU1lTRlNfUk9PVCBhbmQgSFlQUl9MT09LTkZFRUwgb3ZlcnJpZGUgdGhlIHJlYWwgcGF0aHMgKHNlZSBSRUFETUUubWQpLgpzZXQgLWV1CmhlcmU9JChjZCAiJChkaXJuYW1lICIke0JBU0hfU09VUkNFWzBdfSIpIiAmJiBwd2QpCnNvdXJjZSAiJGhlcmUvbGliL3N5c2ZzLnNoIgoKc3lzZnM9JHtTWVNGU19ST09UOi0vc3lzfQpjb25mPSR7SFlQUl9MT09LTkZFRUw6LSRIT01FLy5jb25maWcvaHlwci9sb29rbmZlZWwubHVhfQpsaW5lPSdjdXJzb3Iubm9faGFyZHdhcmVfY3Vyc29ycyA9IHRydWUgLS0gYXN0IGN1cnNvciBxdWlyaycKCmlmIGdwdV9kcml2ZXNfZGlzcGxheSAiJHN5c2ZzIiBhc3Q7IHRoZW4KICBta2RpciAtcCAiJChkaXJuYW1lICIkY29uZiIpIgogIGlmIFtbIC1zICRjb25mICYmIC1uICQodGFpbCAtYyAxICIkY29uZiIpIF1dICYmICEgZ3JlcCAtcXhGIC0tICIkbGluZSIgIiRjb25mIjsgdGhlbgogICAgcHJpbnRmICdcbicgPj4gIiRjb25mIgogIGZpCiAgW1sgLWUgJGNvbmYgXV0gfHwgOiA+ICIkY29uZiIKICBwcmludGYgJyVzXG4nICIkbGluZSIgPiAiJGNvbmYiCmZpCg== | base64 -d > /home/omarchy/gpu-provision-fieemobphp/setup-gpu.sh

# Environment fixture initialization
set -eu
base=/home/omarchy/gpu-provision-fieemobphp/sample-sysfs
mkdir -p "$base/devices/pci0000:00/0000:71:00.0" "$base/bus/pci/devices"
ln -s "../../../devices/pci0000:00/0000:71:00.0" "$base/bus/pci/devices/0000:71:00.0"
mkdir -p "$base/bus/pci/drivers/xe"
ln -s "../../../bus/pci/drivers/xe" "$base/devices/pci0000:00/0000:71:00.0/driver"
mkdir -p "$base/devices/pci0000:00/0000:71:00.0/drm/card113/card113-DVI-D-1" && echo disconnected > "$base/devices/pci0000:00/0000:71:00.0/drm/card113/card113-DVI-D-1/status"
mkdir -p "$base/devices/pci0000:00/0000:c2:00.0" "$base/bus/pci/devices"
ln -s "../../../devices/pci0000:00/0000:c2:00.0" "$base/bus/pci/devices/0000:c2:00.0"
mkdir -p "$base/bus/pci/drivers/ast"
ln -s "../../../bus/pci/drivers/ast" "$base/devices/pci0000:00/0000:c2:00.0/driver"
mkdir -p "$base/devices/pci0000:00/0000:c2:00.0/drm/card194/card194-DP-1" && echo connected > "$base/devices/pci0000:00/0000:c2:00.0/drm/card194/card194-DP-1/status"
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
