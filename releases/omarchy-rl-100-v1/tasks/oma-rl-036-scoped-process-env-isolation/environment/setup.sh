#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/shell-start-djmemiheip/environment.d
printf '%s' R0RLX0JBQ0tFTkQ9eDExCg== | base64 -d > /home/omarchy/shell-start-djmemiheip/environment.d/toolkit.conf
mkdir -p /home/omarchy/shell-start-djmemiheip/extras
printf '%s' IyEvYmluL2Jhc2gKIyBQZXJzb25hbCBwcmVmZXJlbmNlOiBiaWdnZXIgY3Vyc29yIG9uIHRoZSBleHRlcm5hbCBkaXNwbGF5Cmh5cHJjdGwgc2V0Y3Vyc29yIEJpYmF0YS1Nb2Rlcm4tQ2xhc3NpYyAyOAo= | base64 -d > /home/omarchy/shell-start-djmemiheip/extras/cursor-size.sh
mkdir -p /home/omarchy/shell-start-djmemiheip/hypr
printf '%s' IyBMb2NhbCBvdmVycmlkZXMsIGxvYWRlZCBhZnRlciB0aGUgT21hcmNoeSBkZWZhdWx0cwpiaW5kZCA9IFNVUEVSIFNISUZULCBQLCBJbmRpZ28sIGV4ZWMsIG9tYXJjaHktbGF1bmNoLW9yLWZvY3VzIGp1bmlwZXIKYmluZGQgPSBTVVBFUiBBTFQsIFQsIFRvZ2dsZSBiYXIsIGV4ZWMsIHBraWxsIC1TSUdVU1IxIHdheWJhcgo= | base64 -d > /home/omarchy/shell-start-djmemiheip/hypr/bindings.conf
mkdir -p /home/omarchy/shell-start-djmemiheip/lib
printf '%s' bGF1bmNoKCkgewogIGRlc2t0b3AtcnVuICRACn0KCm5hdGl2ZSgpIHsKICBHREtfQkFDS0VORD13YXlsYW5kIGxhdW5jaCAiJEAiCn0K | base64 -d > /home/omarchy/shell-start-djmemiheip/lib/apps.sh
mkdir -p /home/omarchy/shell-start-djmemiheip/logs
printf '%s' W2luZm9dIGhhcmJvcjogZm9udCBjYWNoZSB1cCB0byBkYXRlCltpbmZvXSBjZWRhcjogbG9hZGVkIHByb2ZpbGUKW2luZm9dIGVtYmVyOiB0aGVtZSB1bmNoYW5nZWQKW2luZm9dIG9wYWw6IG5vIHBlbmRpbmcgbWlncmF0aW9ucwo= | base64 -d > /home/omarchy/shell-start-djmemiheip/logs/pine.log
mkdir -p /home/omarchy/shell-start-djmemiheip
printf '%s' IyEvYmluL2Jhc2gKc2V0IC1ldQpoZXJlPSQoZGlybmFtZSAiJDAiKQp1bnNldCBYREdfUlVOVElNRV9ESVIKc2V0IC1hCnNvdXJjZSAiJGhlcmUvZW52aXJvbm1lbnQuZC90b29sa2l0LmNvbmYiCnNldCArYQpzb3VyY2UgIiRoZXJlL2xpYi9hcHBzLnNoIgpsYXVuY2ggdHJheSAiJEAiCmxhdW5jaCBjbG9jayAiJEAiCm5hdGl2ZSBsb2NrLXNjcmVlbiAiJEAiCmxhdW5jaCBub3RpZmllciAiJEAiCm5hdGl2ZSBjbGlwYm9hcmQgIiRAIgo= | base64 -d > /home/omarchy/shell-start-djmemiheip/startup.sh
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
