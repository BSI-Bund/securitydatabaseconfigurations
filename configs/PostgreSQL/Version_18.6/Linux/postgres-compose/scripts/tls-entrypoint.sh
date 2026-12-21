#!/usr/bin/env sh
set -eu

# Bind mounts can expose host-specific owners and modes. PostgreSQL reads
# only the copies on tmpfs, including after a container restart.
source_dir=/run/tls-source
runtime=/etc/postgresql/ssl
chmod 0700 "$source_dir"
install -d -o postgres -g postgres -m 0700 "$runtime"
for file in ca.crt server.crt server.key; do
  if [ ! -s "$source_dir/$file" ]; then
    echo "Missing or empty TLS file: ssl/$file" >&2
    exit 1
  fi
  install -o postgres -g postgres -m 0600 "$source_dir/$file" "$runtime/$file"
done

exec /usr/local/bin/docker-entrypoint.sh "$@"
