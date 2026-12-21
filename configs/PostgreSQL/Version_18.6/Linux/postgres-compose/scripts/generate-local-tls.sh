#!/usr/bin/env sh
set -eu

here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
generator="$here/generate-local-tls.py"
if [ ! -f "$generator" ]; then
  generator="$here/../../../../../../scripts/generate-local-tls.py"
fi
cd "$here/.."
exec python3 "$generator" postgresql "$@"
