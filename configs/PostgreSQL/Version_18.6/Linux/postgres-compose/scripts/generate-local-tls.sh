#!/usr/bin/env sh
set -eu

here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
generator="$here/generate-local-tls.py"
if [ ! -f "$generator" ]; then
  generator="$here/../../../../../../scripts/generate-local-tls.py"
fi
cd "$here/.."
for arg in "$@"; do
  case "$arg" in
    -h|--help) exec python3 "$generator" postgresql --help ;;
  esac
done
python3 "$generator" postgresql "$@"

SSL_DIR_ABS="$(cd "${SSL_DIR:-./ssl}" && pwd)"
POSTGRES_VERSION="${POSTGRES_VERSION:-18.7}"
if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
  if ! docker run --rm \
    -v "$SSL_DIR_ABS/server.key:/ssl/server.key" \
    -v "$SSL_DIR_ABS/server.crt:/ssl/server.crt" \
    -v "$SSL_DIR_ABS/ca.crt:/ssl/ca.crt" \
    --entrypoint sh \
    "postgres:$POSTGRES_VERSION" \
    -c 'chown postgres:postgres /ssl/server.key /ssl/server.crt /ssl/ca.crt && chmod 600 /ssl/server.key && chmod 644 /ssl/server.crt /ssl/ca.crt'; then
    echo "Could not adjust ownership through Docker; verify server.key permissions before starting TLS mode."
  fi
else
  echo "Docker is not reachable; verify server.key ownership for the postgres user before starting TLS mode."
fi
