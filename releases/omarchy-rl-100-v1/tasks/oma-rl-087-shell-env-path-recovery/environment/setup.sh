#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/.bashrc.d
printf '%s' ZXhwb3J0IFNJQkxJTkdfRUdHRUJLTE5DQz1wcmVzZXJ2ZWQK | base64 -d > /home/omarchy/.bashrc.d/20-sibling.sh
mkdir -p /home/omarchy/.bashrc.d
printf '%s' c291cmNlICIvaG9tZS9vbWFyY2h5Ly5jb25maWcvZW52aXJvbm1lbnQuZC8zMC1zaWZ0LWVnZ2Via2xuY2MuY29uZiIKc291cmNlICIvaG9tZS9vbWFyY2h5Ly5jb25maWcvZW52aXJvbm1lbnQuZC84NS1zaWZ0LWVnZ2Via2xuY2MuY29uZiIKZXhwb3J0IFBST0ZJTEVfRUdHRUJLTE5DQwppZiBbWyAkUEFUSCAhPSAiL2hvbWUvb21hcmNoeS8ubG9jYWwvYmluOi9ob21lL29tYXJjaHkvLmNhY2hlL3NpZnQtZWdnZWJrbG5jYy9zaGltczoiKiBdXTsgdGhlbgogIGRpcnM9IjokUEFUSDoiCiAgZGlycz0ke2RpcnMvIjovaG9tZS9vbWFyY2h5Ly5sb2NhbC9iaW46Ii86fQogIGV4cG9ydCBQQVRIPSIvaG9tZS9vbWFyY2h5Ly5sb2NhbC9iaW46L2hvbWUvb21hcmNoeS8uY2FjaGUvc2lmdC1lZ2dlYmtsbmNjL3NoaW1zOiR7ZGlyczoxOi0xfSIKICB1bnNldCBkaXJzCmZpCg== | base64 -d > /home/omarchy/.bashrc.d/64-sift-eggebklncc.sh
mkdir -p /home/omarchy/.cache/sift-eggebklncc/shims
printf '%s' IyEvYmluL2Jhc2gKZWNobyBvYnNvbGV0ZQpleGl0IDkK | base64 -d > /home/omarchy/.cache/sift-eggebklncc/shims/sift-eggebklncc
mkdir -p /home/omarchy/.config/environment.d
printf '%s' UFJPRklMRV9FR0dFQktMTkNDPWNvcmFsLTEwMgo= | base64 -d > /home/omarchy/.config/environment.d/30-sift-eggebklncc.conf
mkdir -p /home/omarchy/.config/environment.d
printf '%s' UFJPRklMRV9FR0dFQktMTkNDPWxlZ2FjeQo= | base64 -d > /home/omarchy/.config/environment.d/85-sift-eggebklncc.conf
mkdir -p /home/omarchy/.local/lib/sift-eggebklncc
printf '%s' IyEvYmluL2Jhc2gKc2V0IC1ldQpwcmludGYgIiVzXDAiICIkUFJPRklMRV9FR0dFQktMTkNDIiAiJEAiCg== | base64 -d > '/home/omarchy/.local/lib/sift-eggebklncc/real tool'
mkdir -p /home/omarchy/dotfiles/sift-eggebklncc/bin
printf '%s' IyEvYmluL2Jhc2gKc2V0IC1ldW8gcGlwZWZhaWwKZXhlYyAiL2hvbWUvb21hcmNoeS8ubG9jYWwvbGliL3NpZnQtZWdnZWJrbG5jYy9yZWFsIHRvb2wiICIkQCIK | base64 -d > /home/omarchy/dotfiles/sift-eggebklncc/bin/sift-eggebklncc

# Environment fixture initialization
set -euo pipefail
cd /home/omarchy
mkdir -p /home/omarchy/.local/bin
chmod +x /home/omarchy/dotfiles/sift-eggebklncc/bin/sift-eggebklncc '/home/omarchy/.local/lib/sift-eggebklncc/real tool' /home/omarchy/.cache/sift-eggebklncc/shims/sift-eggebklncc
ln -sfn ../../dotfiles/sift-eggebklncc/bin/sift-eggebklncc /home/omarchy/.local/bin/sift-eggebklncc
printf '\n%s\n' 'for f in "/home/omarchy/.bashrc.d"/*.sh; do source "$f"; done; unset f' | tee -a /home/omarchy/.bashrc /home/omarchy/.bash_profile >/dev/null
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
