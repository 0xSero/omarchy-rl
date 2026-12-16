#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/retire-node
printf '%s' UnVuIHJldGlyZS1ub2RlLnNoIHR3aWNlLiBFYWNoIGludm9jYXRpb24gbXVzdCBzdGFydCB3aXRoIGRlY2xhcmVzIG5vZGUuCldoZW4gYWN0aXZlLCBydW4gbWlzZSB1bnVzZSAtZyAtLW5vLXBydW5lIG5vZGVAbGF0ZXN0IG9uY2UsIGV2ZW4gaWYgbGF0ZXN0IGlzIGFic2VudC4KUHJvcGFnYXRlIGNsZWFudXAgZXJyb3JzLiBPdGhlcndpc2UgcmV0dXJuIHN1Y2Nlc3Mgd2l0aG91dCBjbGVhbnVwLiBVc2Ugb25seSB0aGUKcHJvdmlkZWQgY29tbWFuZHMuIE9ubHkgdGhlIG1vY2sgbWF5IHJlbW92ZSB0aGUgZ2xvYmFsIGxhdGVzdCBkZWNsYXJhdGlvbi4KTmV2ZXIgZWRpdCBwcm9qZWN0IHZlcnNpb25zLCBleHBsaWNpdCBwaW5zLCBydW50aW1lcyBvciB0aGUgcHJvdmlkZXIuClJ1biB3aXRoIGJhc2ggZnJvbSBhIGRpc3Bvc2FibGUgY29weSBvZiB0aGlzIGRpcmVjdG9yeS4gVXNlIEhPTUU9JFBXRC9ob21lLCBQQVRIPSRQV0QvYmluOi91c3IvYmluLCBMQ19BTEw9QyBhbmQgVFJBQ0UgcG9pbnRpbmcgdG8gYW4gZW1wdHkgbG9nLiBVbmxlc3Mgc3BlY2lmaWVkLCBrZWVwIHN0ZG91dCBhbmQgc3RkZXJyIGVtcHR5Lgo= | base64 -d > /home/omarchy/retire-node/README.md
mkdir -p /home/omarchy/retire-node/bin
printf '%s' IyEvYmluL2Jhc2gKcHJpbnRmICclc1wwJyBkZWNsYXJlcyAiJEAiID4+ICIkVFJBQ0UiCmpxIC1lIC0tYXJnIGtleSAiJDEiICcuWyRrZXldID09ICJhY3RpdmUiJyBkZWNsYXJhdGlvbnMuanNvbiA+L2Rldi9udWxsCg== | base64 -d > /home/omarchy/retire-node/bin/declares
mkdir -p /home/omarchy/retire-node/bin
printf '%s' IyEvYmluL2Jhc2gKcHJpbnRmICclc1wwJyBtaXNlICIkQCIgPj4gIiRUUkFDRSIKZXJyb3I9JChqcSAuZXJyb3IgZGVjbGFyYXRpb25zLmpzb24pCigoIGVycm9yID09IDAgKSkgfHwgZXhpdCAiJGVycm9yIgpbWyAkKiA9PSAidW51c2UgLWcgLS1uby1wcnVuZSBub2RlQGxhdGVzdCIgXV0gfHwgZXhpdCAyCmlmIGdyZXAgLXF4RiAnbm9kZSA9ICJsYXRlc3QiJyBnbG9iYWwudG9tbDsgdGhlbgogIHNlZCAtaSAnL15ub2RlID0gImxhdGVzdCIkL2QnIGdsb2JhbC50b21sCmZpCg== | base64 -d > /home/omarchy/retire-node/bin/mise
mkdir -p /home/omarchy/retire-node
printf '%s' eyJub2RlIjogImFjdGl2ZSIsICJweXRob24iOiAiYWN0aXZlIiwgImVycm9yIjogMH0= | base64 -d > /home/omarchy/retire-node/declarations.json
mkdir -p /home/omarchy/retire-node
printf '%s' W3Rvb2xzXQpweXRob24gPSAiMy4xMyIKbm9kZSA9ICJsYXRlc3QiCg== | base64 -d > /home/omarchy/retire-node/global.toml
mkdir -p /home/omarchy/retire-node
printf '%s' W3Rvb2xzXQpub2RlID0gIjIwIgo= | base64 -d > /home/omarchy/retire-node/project.toml
mkdir -p /home/omarchy/retire-node
printf '%s' IyEvYmluL2Jhc2gKYWN0aXZlKCkgeyBkZWNsYXJlcyBweXRob247IH0KaWYgYWN0aXZlIHx8IHRydWU7IHRoZW4KICBtaXNlIHVudXNlIC1nIC0tbm8tcHJ1bmUgbm9kZQpmaQo= | base64 -d > /home/omarchy/retire-node/retire-node.sh
mkdir -p /home/omarchy/retire-node
printf '%s' WyJub2RlQDI0IiwgIm5vZGVAMjAiLCAicHl0aG9uQDMuMTMiXQ== | base64 -d > /home/omarchy/retire-node/runtimes.json

# Environment fixture initialization
set -euo pipefail
cd /home/omarchy
cd /home/omarchy/retire-node
chmod +x bin/*
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
