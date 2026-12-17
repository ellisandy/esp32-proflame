#!/bin/sh
# Fails if the remote serial from firmware/secrets.yaml appears anywhere in
# the tracked tree or the git history. Prints nothing about the serial.
set -e
root=$(cd "$(dirname "$0")/../.." && pwd)
secrets="$root/firmware/secrets.yaml"
[ -f "$secrets" ] || { echo "no firmware/secrets.yaml: skipped"; exit 0; }
hex=$(sed -n 's/^proflame_serial:[[:space:]]*"\{0,1\}0[xX]\([0-9a-fA-F]*\).*/\1/p' "$secrets" | tr 'A-F' 'a-f')
[ -n "$hex" ] && [ "$hex" != "000000" ] || { echo "no real serial configured: skipped"; exit 0; }
spaced=$(echo "$hex" | sed 's/\(..\)\(..\)\(..\)/\1 \2 \3/')
cd "$root"
if git grep -q -i -E "$hex|$spaced" -- . ; then echo "FAIL: serial found in the working tree"; exit 1; fi
if git grep -q -i -E "$hex|$spaced" $(git rev-list --all) -- . 2>/dev/null; then echo "FAIL: serial found in git history"; exit 1; fi
echo "ok: serial not in tree or history"
