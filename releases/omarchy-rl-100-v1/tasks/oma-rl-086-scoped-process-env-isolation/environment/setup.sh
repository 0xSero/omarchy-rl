#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/desktop-spawns-nbpmpniieo
printf '%s' IyEvYmluL2Jhc2gKc2V0IC1ldQpoZXJlPSQoZGlybmFtZSAiJDAiKQpzZXQgLWEKc291cmNlICIkaGVyZS9lbnZpcm9ubWVudC5kL3Rvb2xraXQuY29uZiIKc2V0ICthCnNvdXJjZSAiJGhlcmUvbGliL3NwYXduLnNoIgpsYXVuY2ggY2xvY2sgIiRAIgpuYXRpdmUgd2VsY29tZSAiJEAiCmxhdW5jaCBjbGlwYm9hcmQgIiRAIgpsYXVuY2ggbm90aWZpZXIgIiRAIgpsYXVuY2ggbGF1bmNoZXIgIiRAIgpsYXVuY2ggcGFuZWwgIiRAIgo= | base64 -d > /home/omarchy/desktop-spawns-nbpmpniieo/autostart.sh
mkdir -p /home/omarchy/desktop-spawns-nbpmpniieo/environment.d
printf '%s' R0RLX0JBQ0tFTkQ9eDExCg== | base64 -d > /home/omarchy/desktop-spawns-nbpmpniieo/environment.d/toolkit.conf
mkdir -p /home/omarchy/desktop-spawns-nbpmpniieo/hypr
printf '%s' IyBMb2NhbCBvdmVycmlkZXMsIGxvYWRlZCBhZnRlciB0aGUgT21hcmNoeSBkZWZhdWx0cwpiaW5kZCA9IFNVUEVSIFNISUZULCBCLCBLZWxwLCBleGVjLCBvbWFyY2h5LWxhdW5jaC1vci1mb2N1cyBnYXJuZXQKYmluZGQgPSBTVVBFUiBBTFQsIFksIFRvZ2dsZSBiYXIsIGV4ZWMsIHBraWxsIC1TSUdVU1IxIHdheWJhcgo= | base64 -d > /home/omarchy/desktop-spawns-nbpmpniieo/hypr/bindings.conf
mkdir -p /home/omarchy/desktop-spawns-nbpmpniieo/lib
printf '%s' bGF1bmNoKCkgewogIGRlc2t0b3AtcnVuICIkQCIKfQoKbmF0aXZlKCkgewogIEdES19CQUNLRU5EPXdheWxhbmQgbGF1bmNoICIkQCIKfQo= | base64 -d > /home/omarchy/desktop-spawns-nbpmpniieo/lib/spawn.sh
mkdir -p /home/omarchy/desktop-spawns-nbpmpniieo/logs
printf '%s' W2luZm9dIGp1bmlwZXI6IHJlZnJlc2hlZCBpY29uIGNhY2hlCltpbmZvXSBhbWJlcjogbm8gcGVuZGluZyBtaWdyYXRpb25zCltkZWJ1Z10gc2xhdGU6IGtleWJvYXJkIGxheW91dCByZXN0b3JlZApbaW5mb10gcXVhcnR6OiBza2lwcGVkIG9wdGlvbmFsIHBsdWdpbgo= | base64 -d > /home/omarchy/desktop-spawns-nbpmpniieo/logs/amber.log
mkdir -p /home/omarchy/desktop-spawns-nbpmpniieo/theme
printf '%s' YWNjZW50ID0gIiNlNGNiNDMiCmZvcmVncm91bmQgPSAiIzRmY2QzZiIgICMgYW1iZXIKYmFja2dyb3VuZCA9ICIjZWJlMmFhIgo= | base64 -d > /home/omarchy/desktop-spawns-nbpmpniieo/theme/colors.toml
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
