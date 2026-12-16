#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/retire-node
printf '%s' IyEvYmluL2Jhc2gKYWN0aXZlKCkgeyBkZWNsYXJlcyBub2RlOyB9CmlmIGFjdGl2ZTsgdGhlbgogIG1pc2UgdW51c2UgLWcgLS1uby1wcnVuZSBub2RlQGxhdGVzdApmaQo= | base64 -d > /home/omarchy/retire-node/retire-node.sh
