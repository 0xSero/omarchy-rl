#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/rl-ssh/profile_dhhmdljiaf/conf.d
printf '%s' SG9zdCBsb2Z0LWRoaG1kbGppYWYKICAgIEhvc3ROYW1lIGdhdGUuZGhobWRsamlhZi50ZXN0CiAgICBVc2VyIGxpZnRkbGppYWYKICAgIFBvcnQgMTA5NTQK | base64 -d > /home/omarchy/rl-ssh/profile_dhhmdljiaf/conf.d/10-loft.conf
mkdir -p /home/omarchy/rl-ssh/profile_dhhmdljiaf/conf.d
printf '%s' SG9zdCBtZXRlci1kaGhtZGxqaWFmCiAgICBIb3N0TmFtZSBsb2dnZXIuZGhobWRsamlhZi50ZXN0CiAgICBVc2VyIHJlYWRlcmRoaG0KICAgIFBvcnQgNzY4MwogICAgSWRlbnRpdHlGaWxlIC9ob21lL29tYXJjaHkvcmwtc3NoL3Byb2ZpbGVfZGhobWRsamlhZi9rZXlzL3Byb2JlX2RoaG1kbGppYWYKICAgIElkZW50aXRpZXNPbmx5IHllcwogICAgUHJveHlKdW1wIG90aGVyLWRoaG1kbGppYWYKICAgIEZvcndhcmRBZ2VudCB5ZXMK | base64 -d > /home/omarchy/rl-ssh/profile_dhhmdljiaf/conf.d/20-meter.conf
mkdir -p /home/omarchy/rl-ssh/profile_dhhmdljiaf
printf '%s' SG9zdCAqCiAgICBVc2VyIGd1ZXN0ZGhoCiAgICBQb3J0IDIyCiAgICBGb3J3YXJkQWdlbnQgbm8KICAgIFN0cmljdEhvc3RLZXlDaGVja2luZyB5ZXMKICAgIFVzZXJLbm93bkhvc3RzRmlsZSAvaG9tZS9vbWFyY2h5L3JsLXNzaC9wcm9maWxlX2RoaG1kbGppYWYva25vd25faG9zdHMKSW5jbHVkZSAvaG9tZS9vbWFyY2h5L3JsLXNzaC9wcm9maWxlX2RoaG1kbGppYWYvY29uZi5kLyouY29uZgo= | base64 -d > /home/omarchy/rl-ssh/profile_dhhmdljiaf/config
mkdir -p /home/omarchy/rl-ssh/profile_dhhmdljiaf/keys
printf '%s' c2ltdWxhdGlvbi1vbmx5LWRoaG1kbGppYWYK | base64 -d > /home/omarchy/rl-ssh/profile_dhhmdljiaf/keys/probe_dhhmdljiaf
mkdir -p /home/omarchy/rl-ssh/profile_dhhmdljiaf
printf '%s' IyBPZmZsaW5lIGhvc3QgaW52ZW50b3J5IGRoaG1kbGppYWYK | base64 -d > /home/omarchy/rl-ssh/profile_dhhmdljiaf/known_hosts
mkdir -p /home/omarchy/rl-ssh/profile_dhhmdljiaf
printf '%s' W3NlbnNvcl0KYmFzaWNDb25zdHJhaW50cyA9IGNyaXRpY2FsLENBOkZBTFNFCmtleVVzYWdlID0gY3JpdGljYWwsZGlnaXRhbFNpZ25hdHVyZQpleHRlbmRlZEtleVVzYWdlID0gc2VydmVyQXV0aApzdWJqZWN0QWx0TmFtZSA9IEROUzpsb2dnZXIuZGhobWRsamlhZi50ZXN0Cg== | base64 -d > /home/omarchy/rl-ssh/profile_dhhmdljiaf/openssl.cnf
mkdir -p /home/omarchy/rl-ssh/profile_dhhmdljiaf
printf '%s' IyEvYmluL2Jhc2gKc2V0IC1ldW8gcGlwZWZhaWwKb3BlbnNzbCByZXEgLW5ldyAta2V5IHNlbnNvci5rZXkgLXN1YmogL0NOPWxvZ2dlci5kaGhtZGxqaWFmLnRlc3QgLW91dCBzZW5zb3IuY3NyCm9wZW5zc2wgeDUwOSAtcmVxIC1pbiBzZW5zb3IuY3NyIC1DQSBpc3N1ZXIucGVtIC1DQWtleSBpc3N1ZXIua2V5IC1zZXRfc2VyaWFsIDc0MzkwNCBcCiAgICAtZGF5cyAxNCAtZXh0ZmlsZSBvcGVuc3NsLmNuZiAtZXh0ZW5zaW9ucyBzZW5zb3IgLW91dCBzZW5zb3IucGVtCg== | base64 -d > /home/omarchy/rl-ssh/profile_dhhmdljiaf/renew.sh

# Environment fixture initialization
set -euo pipefail
cd /home/omarchy/rl-ssh/profile_dhhmdljiaf
umask 077
chmod 600 config keys/probe_dhhmdljiaf
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -noenc -days 30 \
  -subj /CN=station-dhhmdljiaf -addext basicConstraints=critical,CA:TRUE \
  -keyout issuer.key -out issuer.pem 2>/dev/null
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out sensor.key

chmod 644 config keys/probe_dhhmdljiaf
LC_ALL=C /usr/bin/tar --sort=name --format=gnu --mtime=@0 --numeric-owner -cf - issuer.pem issuer.key sensor.key | sha256sum
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
