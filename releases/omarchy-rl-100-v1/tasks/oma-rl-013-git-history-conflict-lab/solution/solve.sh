#!/usr/bin/env bash
set -euo pipefail

# Reference repair steps
set -eu
cd /home/omarchy/rl-git/repo_fnbmhdglid
sed -i "/^<<<<<<< /,/^>>>>>>> /c\OFFSETS = {'drift': 9, 'tide': 13}" loom_5472/steps.py
git add loom_5472/steps.py
git commit -qm 'Integrate drift and tide'
git revert --no-edit $(git log -1 --format=%H --grep='^Tune conversion constants$')
