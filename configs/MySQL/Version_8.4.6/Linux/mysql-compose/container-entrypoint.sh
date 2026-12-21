#!/bin/sh
set -eu

# The verified 8.4.6 and 8.4.13 images embed the root password in a quoted client option
# file. Reject unsupported escaping before it can leave a half-initialized DB.
newline='
'
carriage_return=$(printf '\r')
if [ ! -d /var/lib/mysql/mysql ]; then
    case "${MYSQL_ROOT_PASSWORD:-}" in
        *\"*|*\\*|*"$newline"*|*"$carriage_return"*)
            echo 'MYSQL_ROOT_PASSWORD must not contain double quotes, backslashes or newlines with this image. Use a long generated password.' >&2
            exit 1
            ;;
    esac
fi

# Docker Desktop can expose a read-only bind with mode 0777. The server
# ignores world-writable option files. Stage a root-owned copy on each start.
if [ ! -s /run/config-source/my.cnf ]; then
    echo "Missing or empty database configuration." >&2
    exit 1
fi
mkdir -p /etc/mysql/conf.d
cp /run/config-source/my.cnf /etc/mysql/conf.d/my.cnf
chown root:root /etc/mysql/conf.d/my.cnf
chmod 0644 /etc/mysql/conf.d/my.cnf

# Copy only the required TLS files to a private, in-memory directory. This
# avoids relying on host UID/GID values for bind-mounted private keys.
for file in ca-cert.pem server-cert.pem server-key.pem; do
    if [ ! -s "/run/tls-source/$file" ]; then
        echo "Missing TLS file: ssl/$file. See the TLS preparation in the README." >&2
        exit 1
    fi
done
mkdir -p /etc/mysql/ssl /var/log/mysql
cp "/run/tls-source/ca-cert.pem" "/etc/mysql/ssl/ca-cert.pem"
cp "/run/tls-source/server-cert.pem" "/etc/mysql/ssl/server-cert.pem"
cp "/run/tls-source/server-key.pem" "/etc/mysql/ssl/server-key.pem"
chown mysql:mysql /etc/mysql/ssl /etc/mysql/ssl/*.pem /var/log/mysql
chmod 0700 /etc/mysql/ssl /var/log/mysql
chmod 0600 /etc/mysql/ssl/*.pem

# Keep the password out of process arguments. Only the root health check
# reads this client option file on a separate private tmpfs.
(
    umask 077
    newline='
'
    cr=$(printf '\r')
    case "$MYSQL_ROOT_PASSWORD" in
        *"$newline"*|*"$cr"*)
            echo "Root password must be a single line." >&2
            exit 1
            ;;
    esac
    escaped=$(printf '%s\n' "$MYSQL_ROOT_PASSWORD" | sed 's/["\\]/\\&/g')
    printf '[client]\npassword="%s"\n' "$escaped" > /run/db-health/client.cnf
)

# Keep the official image's initialization and privilege drop.
exec /usr/local/bin/docker-entrypoint.sh "$@"
