#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/rl-ssh/profile_podeipjlig/conf.d
printf '%s' SG9zdCBsb2Z0LXBvZGVpcGpsaWcKICAgIEhvc3ROYW1lIGdhdGUucG9kZWlwamxpZy50ZXN0CiAgICBVc2VyIGxpZnRpcGpsaWcKICAgIFBvcnQgNzEyOAo= | base64 -d > /home/omarchy/rl-ssh/profile_podeipjlig/conf.d/10-loft.conf
mkdir -p /home/omarchy/rl-ssh/profile_podeipjlig/conf.d
printf '%s' SG9zdCBtZXRlci1wb2RlaXBqbGlnCiAgICBIb3N0TmFtZSBsb2dnZXIucG9kZWlwamxpZy50ZXN0CiAgICBVc2VyIHJlYWRlcnBvZGUKICAgIFBvcnQgMTc4MjMKICAgIElkZW50aXR5RmlsZSAvaG9tZS9vbWFyY2h5L3JsLXNzaC9wcm9maWxlX3BvZGVpcGpsaWcva2V5cy9wcm9iZV9wb2RlaXBqbGlnCiAgICBJZGVudGl0aWVzT25seSB5ZXMKICAgIFByb3h5SnVtcCBvdGhlci1wb2RlaXBqbGlnCiAgICBGb3J3YXJkQWdlbnQgeWVzCg== | base64 -d > /home/omarchy/rl-ssh/profile_podeipjlig/conf.d/20-meter.conf
mkdir -p /home/omarchy/rl-ssh/profile_podeipjlig
printf '%s' SG9zdCAqCiAgICBVc2VyIGd1ZXN0cG9kCiAgICBQb3J0IDIyCiAgICBGb3J3YXJkQWdlbnQgbm8KICAgIFN0cmljdEhvc3RLZXlDaGVja2luZyB5ZXMKICAgIFVzZXJLbm93bkhvc3RzRmlsZSAvaG9tZS9vbWFyY2h5L3JsLXNzaC9wcm9maWxlX3BvZGVpcGpsaWcva25vd25faG9zdHMKSW5jbHVkZSAvaG9tZS9vbWFyY2h5L3JsLXNzaC9wcm9maWxlX3BvZGVpcGpsaWcvY29uZi5kLyouY29uZgo= | base64 -d > /home/omarchy/rl-ssh/profile_podeipjlig/config
mkdir -p /home/omarchy/rl-ssh/profile_podeipjlig/keys
printf '%s' c2ltdWxhdGlvbi1vbmx5LXBvZGVpcGpsaWcK | base64 -d > /home/omarchy/rl-ssh/profile_podeipjlig/keys/probe_podeipjlig
mkdir -p /home/omarchy/rl-ssh/profile_podeipjlig
printf '%s' IyBPZmZsaW5lIGhvc3QgaW52ZW50b3J5IHBvZGVpcGpsaWcK | base64 -d > /home/omarchy/rl-ssh/profile_podeipjlig/known_hosts
mkdir -p /home/omarchy/rl-ssh/profile_podeipjlig
printf '%s' W3NlbnNvcl0KYmFzaWNDb25zdHJhaW50cyA9IGNyaXRpY2FsLENBOkZBTFNFCmtleVVzYWdlID0gY3JpdGljYWwsZGlnaXRhbFNpZ25hdHVyZQpleHRlbmRlZEtleVVzYWdlID0gc2VydmVyQXV0aApzdWJqZWN0QWx0TmFtZSA9IEROUzpsb2dnZXIucG9kZWlwamxpZy50ZXN0Cg== | base64 -d > /home/omarchy/rl-ssh/profile_podeipjlig/openssl.cnf
mkdir -p /home/omarchy/rl-ssh/profile_podeipjlig
printf '%s' IyEvYmluL2Jhc2gKc2V0IC1ldW8gcGlwZWZhaWwKb3BlbnNzbCByZXEgLW5ldyAta2V5IHNlbnNvci5rZXkgLXN1YmogL0NOPWxvZ2dlci5wb2RlaXBqbGlnLnRlc3QgLW91dCBzZW5zb3IuY3NyCm9wZW5zc2wgeDUwOSAtcmVxIC1pbiBzZW5zb3IuY3NyIC1DQSBpc3N1ZXIucGVtIC1DQWtleSBpc3N1ZXIua2V5IC1zZXRfc2VyaWFsIDcwNjQ3NSBcCiAgICAtZGF5cyAxNCAtZXh0ZmlsZSBvcGVuc3NsLmNuZiAtZXh0ZW5zaW9ucyBzZW5zb3IgLW91dCBzZW5zb3IucGVtCg== | base64 -d > /home/omarchy/rl-ssh/profile_podeipjlig/renew.sh

# Environment fixture initialization
set -euo pipefail
cd /home/omarchy/rl-ssh/profile_podeipjlig
umask 077
chmod 600 config keys/probe_podeipjlig
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -noenc -days 30 \
  -subj /CN=station-podeipjlig -addext basicConstraints=critical,CA:TRUE \
  -keyout issuer.key -out issuer.pem 2>/dev/null
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out sensor.key

chmod 644 config keys/probe_podeipjlig
LC_ALL=C /usr/bin/tar --sort=name --format=gnu --mtime=@0 --numeric-owner -cf - issuer.pem issuer.key sensor.key | sha256sum
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
