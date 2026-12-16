#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/shell-start-djmemiheip/lib
printf '%s' bGF1bmNoKCkgewogIGRlc2t0b3AtcnVuICIkQCIKfQoKbmF0aXZlKCkgewogIEdES19CQUNLRU5EPXdheWxhbmQgbGF1bmNoICIkQCIKfQo= | base64 -d > /home/omarchy/shell-start-djmemiheip/lib/apps.sh
mkdir -p /home/omarchy/shell-start-djmemiheip
printf '%s' IyEvYmluL2Jhc2gKc2V0IC1ldQpoZXJlPSQoZGlybmFtZSAiJDAiKQpzZXQgLWEKc291cmNlICIkaGVyZS9lbnZpcm9ubWVudC5kL3Rvb2xraXQuY29uZiIKc2V0ICthCnNvdXJjZSAiJGhlcmUvbGliL2FwcHMuc2giCmxhdW5jaCB0cmF5ICIkQCIKbGF1bmNoIGNsb2NrICIkQCIKbmF0aXZlIGxvY2stc2NyZWVuICIkQCIKbGF1bmNoIG5vdGlmaWVyICIkQCIKbGF1bmNoIGNsaXBib2FyZCAiJEAiCg== | base64 -d > /home/omarchy/shell-start-djmemiheip/startup.sh
