#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/editor-bridge-lacdjmehbi
printf '%s' UnVuIGJhc2ggZWRpdC5zaCBvcGVuIFBBVEggdG8gc2VsZWN0IGEgZG9jdW1lbnQuIFBhc3MgaXRzIG91dHB1dCBhcyBQQVRIIHRvIHNhdmUuCg== | base64 -d > /home/omarchy/editor-bridge-lacdjmehbi/README.md
mkdir -p /home/omarchy/editor-bridge-lacdjmehbi
printf '%s' IyEvYmluL2Jhc2gKc2V0IC1ldQpzb3VyY2UgIiQoZGlybmFtZSAiJDAiKS9saWIvY2hlY2suc2giCnBhdGg9JDIKY2hlY2tfcGF0aCAiJHBhdGgiCmNhc2UgJDEgaW4KICBvcGVuKSBbWyAtZSAkcGF0aCBdXSB8fCB0b3VjaCAtLSAiJHBhdGgiCiAgICAgICAgcHJpbnRmICclc1xuJyAiJHBhdGgiIDs7CiAgc2F2ZSkgbWtkaXIgLXAgLS0gIiQoZGlybmFtZSAtLSAiJHBhdGgiKSIKICAgICAgICBjYXQgPj4gIiRwYXRoIiA7OwogICopIGV4aXQgMSA7Owplc2FjCg== | base64 -d > /home/omarchy/editor-bridge-lacdjmehbi/edit.sh
mkdir -p /home/omarchy/editor-bridge-lacdjmehbi/extras
printf '%s' IyEvYmluL2Jhc2gKIyBQZXJzb25hbCBwcmVmZXJlbmNlOiBiaWdnZXIgY3Vyc29yIG9uIHRoZSBleHRlcm5hbCBkaXNwbGF5Cmh5cHJjdGwgc2V0Y3Vyc29yIEJpYmF0YS1Nb2Rlcm4tQ2xhc3NpYyAzNgo= | base64 -d > /home/omarchy/editor-bridge-lacdjmehbi/extras/cursor-size.sh
mkdir -p /home/omarchy/editor-bridge-lacdjmehbi/lib
printf '%s' Y2hlY2tfcGF0aCgpIHsKICBsb2NhbCBwPSQxCiAgaWYgW1sgLWQgJHAgXV07IHRoZW4KICAgIGVjaG8gImRpcmVjdG9yeTogJHAiID4mMgogICAgZXhpdCAzCiAgZWxpZiBbWyAtZSAkcCAmJiAhIC1yICRwIF1dOyB0aGVuCiAgICBlY2hvICJ1bnJlYWRhYmxlOiAkcCIgPiYyCiAgICBleGl0IDIKICBmaQp9Cg== | base64 -d > /home/omarchy/editor-bridge-lacdjmehbi/lib/check.sh
mkdir -p /home/omarchy/editor-bridge-lacdjmehbi/logs
printf '%s' W2luZm9dIGNlZGFyOiBmb250IGNhY2hlIHVwIHRvIGRhdGUKW2luZm9dIGFtYmVyOiB0aGVtZSB1bmNoYW5nZWQKW2luZm9dIGR1bmU6IHNraXBwZWQgb3B0aW9uYWwgcGx1Z2luCltpbmZvXSBwaW5lOiByZWZyZXNoZWQgaWNvbiBjYWNoZQo= | base64 -d > /home/omarchy/editor-bridge-lacdjmehbi/logs/pine.log
mkdir -p /home/omarchy/editor-bridge-lacdjmehbi/mako
printf '%s' YW5jaG9yPXRvcC1yaWdodApkZWZhdWx0LXRpbWVvdXQ9NTAwMAoKW21vZGU9ZG8tbm90LWRpc3R1cmJdCmludmlzaWJsZT0xCg== | base64 -d > /home/omarchy/editor-bridge-lacdjmehbi/mako/config
mkdir -p /home/omarchy/editor-bridge-lacdjmehbi/theme
printf '%s' YWNjZW50ID0gIiMzNGI2ZmUiCmZvcmVncm91bmQgPSAiIzgxYmJkYiIgICMgcGluZQpiYWNrZ3JvdW5kID0gIiNjM2Y5ZmYiCg== | base64 -d > /home/omarchy/editor-bridge-lacdjmehbi/theme/colors.toml
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
