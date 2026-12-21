# PostgreSQL - Linux (Docker Compose)

[Passwords, API keys, backup and recovery](../../../../docs/Operations.md)

[Deutsch](README-de.md) · [Database overview](../../README.md) · [BSI-Alignment](../../../README.md#bsi-alignment)

**Version mapping:** The unchanged template applies to the tested versions **18.6 and 18.7**. Directory `Version_18.6` identifies its baseline. `POSTGRES_VERSION` selects the image; the default is `18.7`. Further versions require review under the [shared version policy](../../../README.md#versions-and-configuration-folders). Windows verification is listed separately in the [database overview](../../README.md#version-applicability-and-verification).

- [Security status](#security-status)
- [Getting started](#getting-started)
- [TLS mode](#tls-mode)
- [Services](#services)
  - [postgres](#postgres)
  - [adminer](#adminer)
- [Adminer login](#adminer-login)
- [Environment variables](#environment-variables)
- [Parameter reference](#parameter-reference)
  - [Network and authentication](#network-and-authentication)
  - [TLS](#tls)
  - [Storage and durability](#storage-and-durability)
  - [Logging and diagnostics](#logging-and-diagnostics)
  - [Runtime limits](#runtime-limits)
- [Backup and restore](#backup-and-restore)
- [BSI alignment](#bsi-alignment)
- [Volumes and ports](#volumes-and-ports)
- [Operations](#operations)
- [References](#references)

## Security status

The base variant is intended for isolated local testing. Use the TLS variant for production TCP connections and meet the shared release criteria. It includes:

- localhost-only host port publishing in Docker Compose
- SCRAM-SHA-256 password authentication
- separate application roles in the init script
- explicit `pg_hba.conf` rules
- conservative durability settings
- connection, disconnection, DDL, slow-query, and lock-wait logging
- an optional TLS Compose override

The official PostgreSQL 18 image stores data in a major-version-specific path; this Compose setup mounts `/var/lib/postgresql` and sets `PGDATA=/var/lib/postgresql/18/docker` to match that behavior.

`POSTGRES_USER` is the bootstrap superuser of the official PostgreSQL image and is not intended for normal application access. Use `app_admin` and `app_reader` for Adminer and application testing.

Before production use, set unique passwords, narrow network ranges, provide CA-issued certificates, define backup/WAL archiving, test restore, and review the full operating environment. No sample config can cover every security requirement of every deployment; secret management, encryption at rest, OS hardening, firewall rules, patch management, and application-layer controls still belong to the deployment.

---

## Getting started

For existing 18.x instances, read the [vendor migration notes for 18.7](https://www.postgresql.org/docs/release/18.7/) before changing images. They describe potentially necessary `REINDEX`, a new full backup when using incremental backups, and requirements for C extensions. Runtime checks for this template establish fresh-install and backup/restore behavior, not a general upgrade approval for existing data.

The first command block changes from this README directory into `postgres-compose/` once. Run all subsequent shell commands there. Edit `.env` and set unique credentials before startup.

This setup defaults to PostgreSQL 18.7 and provides an Adminer web UI for local administration.
It is based on official images:

- [PostgreSQL on Docker Hub](https://hub.docker.com/_/postgres)
- [Adminer on Docker Hub](https://hub.docker.com/_/adminer)

```bash
cd postgres-compose
umask 077
test -e .env || cp -n .env.example .env
chmod 600 .env
```

Now fill all three password fields in `.env` with distinct values. Existing installations require password changes in PostgreSQL. Then start the base variant.

```bash
docker compose config --quiet
docker compose up -d
```

The default setup is intentionally runnable without certificates. PostgreSQL is exposed only on `127.0.0.1:${DB_PORT:-5432}` at the host level.

The dedicated role creation session reads both application passwords through `\getenv`. It suspends SQL statement logging for statements containing passwords and then resets the logging settings. Check external audit and diagnostic tools separately for plaintext output.

Initialization scripts run only with an empty data volume. Changes to `.env` do not alter existing databases or role passwords; update existing role passwords in an administrative SQL session.

---

## TLS mode

PostgreSQL can accept TLS and non-TLS connections on the same port. To require TLS for TCP clients, enable TLS in `postgresql.conf` and use `hostssl` rules in `pg_hba.conf`.

[Local TLS generator](../../../../docs/TLS.md#generate-local-certificates) for testing with Python 3.8 or later and OpenSSL 3. The following command generates the certificate on first setup and starts TLS mode.

```bash
./scripts/up-local-tls.sh
```

This script generates local certificates when they are missing, starts the TLS Compose variant, waits for PostgreSQL to become healthy, verifies a TLS connection, and verifies that non-TLS TCP access is rejected.

The test reads the database name and application password from the effective container configuration, including changes made in `.env`. Set `POSTGRES_TLS_TEST_USER` and `POSTGRES_TLS_TEST_PASSWORD` to test another account.

Adminer can still be used in TLS mode. The server stays `postgres`; use `app_admin` or `app_reader` for login. The override enforces `verify-full` for Adminer's database connection and mounts only the public CA certificate into Adminer. The server certificate must therefore include SAN `DNS:postgres`. PostgreSQL then accepts TCP connections only when encrypted. The Adminer web UI itself remains available over HTTP on `127.0.0.1:8080` exclusively for local tests.

Alternatively, for a first setup with an empty certificate directory:

```bash
./scripts/generate-local-tls.sh
docker compose -f docker-compose.yml -f docker-compose.tls.yml up -d
```

The TLS override uses:

- `../postgresql-tls.conf`
- `../pg_hba-tls.conf`
- `./ssl/server.crt`
- `./ssl/server.key`
- `./ssl/ca.crt`

Only these three certificate/key files are mounted individually into the database container. The generator stores the private development CA separately under `${XDG_DATA_HOME:-$HOME/.local/share}/db-sec-conf/postgresql-dev-ca`; set `CA_DIR` to choose another protected directory outside the repository. An existing CA there is reused. Secure older `ssl/ca.key` files outside the deployed certificate directory; the TLS override does not mount them.

At each container start the [TLS entrypoint](postgres-compose/scripts/tls-entrypoint.sh) copies the three read-only inputs from `/run/tls-source/` into a private tmpfs at `/etc/postgresql/ssl/`. The copies belong to `postgres:postgres` with mode `0600`. This enforces [PostgreSQL key permissions](https://www.postgresql.org/docs/18/ssl-tcp.html) even when host permissions differ. The host key remains unchanged. Restrict its access separately to the authorized account using `chmod 600 ssl/server.key` on Unix or ACLs on Windows.

For a restart loop caused by key permissions, update the TLS Compose file and entrypoint together. From `postgres-compose/` use the original project name and `.env`. Compose reuses the data volume. A simple `restart` does not apply changed mounts.

```bash
./scripts/up-local-tls.sh
docker compose -f docker-compose.yml -f docker-compose.tls.yml exec postgres \
  stat -c '%U:%G %a' /etc/postgresql/ssl/server.key
```

Expected output `postgres:postgres 600`.

Client example with certificate verification:

```bash
psql -W "host=localhost port=5432 dbname=appdb user=app_admin sslmode=verify-full sslrootcert=ssl/ca.crt"
```

For production-style deployments, replace the generated local CA and server certificate with certificates from your own CA. Keep `server.key` restricted to the PostgreSQL service user.

---

## Services

### postgres

- Image `postgres:18.7`
- Starts with custom `postgresql.conf` and `pg_hba.conf`
- Initializes with scripts in `./initdb/`
- Stores data in the `postgres_data` volume
- Uses `pg_isready` for health checks

### adminer

- Web UI for local administration
- Runs on `127.0.0.1:8080`
- Points to the `postgres` service
- Login with `app_admin` or `app_reader`; use `postgres` only for bootstrap/maintenance
- Not a production hardening control

---

## Adminer login

The table shows template values. Use the actual values configured in `.env` when logging in:

| Field | Write access | Read only |
|-------|--------------|-----------|
| System | `PostgreSQL` | `PostgreSQL` |
| Server | `postgres` | `postgres` |
| User | `app_admin` | `app_reader` |
| Password | `POSTGRES_APP_ADMIN_PASSWORD` | `POSTGRES_APP_READER_PASSWORD` |
| Database | `appdb` | `appdb` |

The `postgres` user is a superuser. It is needed for container initialization, backup/restore, and administrative checks, but should not be used for normal application or Adminer access.

Note: When Adminer shows `postgres` in the header, this is the Compose service/server name. The logged-in database user is shown separately in the URL and login form.

`app_admin` and `app_reader` are roles with `LOGIN`, making them database users. `app_admin` receives `CREATE` in schema `public`, `SELECT`/`INSERT`/`UPDATE`/`DELETE` on existing tables, and sequence privileges. `app_reader` receives `SELECT`. `app_admin` has no general administration privileges; `ALTER` and `DROP` generally require object ownership. Table `public.users` remains owned by the bootstrap account that created it.

---

## Environment variables

Example values live in `postgres-compose/.env.example`. Fill all three password fields before startup.

```dotenv
POSTGRES_VERSION=18.7
TZ=Europe/Berlin
DB_PORT=5432
ADMINER_PORT=8080
POSTGRES_USER=postgres
POSTGRES_PASSWORD=
POSTGRES_DB=appdb
POSTGRES_APP_ADMIN_PASSWORD=
POSTGRES_APP_READER_PASSWORD=
PGDATA=/var/lib/postgresql/18/docker
```

---

## Parameter reference

### Network and authentication

| Option | Meaning | Recommendation |
|--------|---------|----------------|
| `listen_addresses` | Interfaces PostgreSQL listens on | `*` in Docker plus localhost-only host port binding |
| `port` | PostgreSQL port | `5432` unless the environment requires another port |
| `max_connections` | Concurrent connections | Start with 100; add pooling for larger workloads |
| `password_encryption` | Password hash format | `scram-sha-256` |
| `pg_hba.conf` | Client authentication policy | Restrict to explicit networks; use `scram-sha-256` |
| `pg_hba-tls.conf` | TLS-only client authentication policy | Use `hostssl`; reject accidental `hostnossl` access |

### TLS

| Option | Meaning | Recommendation |
|--------|---------|----------------|
| `ssl` | Enables TLS | `on` in TLS mode |
| `ssl_cert_file` | Server certificate | `/etc/postgresql/ssl/server.crt` |
| `ssl_key_file` | Server private key | `/etc/postgresql/ssl/server.key`, restricted permissions |
| `ssl_ca_file` | CA certificate | `/etc/postgresql/ssl/ca.crt` |
| `ssl_min_protocol_version` | Minimum TLS version | `TLSv1.2` or stricter if clients support it |

Certificate generation is also described in the [TLS guide](../../../../docs/TLS.md).

### Storage and durability

| Option | Meaning | Recommendation |
|--------|---------|----------------|
| `data_directory` | Database files | `/var/lib/postgresql/18/docker` for the PostgreSQL 18 Docker image |
| `shared_buffers` | PostgreSQL buffer cache | Start with 25% of RAM on dedicated servers |
| `effective_cache_size` | Planner cache estimate | Around 50-75% of available memory |
| `work_mem` | Per-sort/hash memory | Tune carefully; multiplied per operation |
| `fsync` | Flush WAL/data safely | `on` |
| `synchronous_commit` | Commit durability | `on` for safe defaults |
| `full_page_writes` | Crash safety | `on` |
| `wal_level` | WAL detail | `replica` for backup/replication readiness |

### Logging and diagnostics

| Option | Meaning | Recommendation |
|--------|---------|----------------|
| `log_destination` | Log target | `stderr` in containers |
| `logging_collector` | File log collector | `off` in containers; use Docker logs |
| `log_connections` / `log_disconnections` | Session audit trail | `all` / `on` |
| `log_checkpoints` | Checkpoint diagnostics | `on` |
| `log_autovacuum_min_duration` | Autovacuum diagnostics | `10min` baseline |
| `log_min_error_statement` | Statements that cause errors | `error` baseline; review for sensitive query data |
| `log_min_duration_statement` | Slow query threshold | `1000` ms to start |
| `log_statement` | Statement logging | `ddl` for schema changes |
| `log_lock_waits` | Lock wait diagnostics | `on` |

### Runtime limits

| Option | Meaning | Recommendation |
|--------|---------|----------------|
| `idle_in_transaction_session_timeout` | Ends idle open transactions | `10min` baseline |
| `statement_timeout` | Query runtime limit | Set per app/workload |
| `lock_timeout` | Lock wait limit | Set per app/workload |

---

## Backup and restore

RPO is the maximum acceptable data loss; RTO is the target recovery time. Restore overwrites the database named in the archive. Stop applications first and use the path printed by `backup.sh`:

```bash
./scripts/backup.sh
```

The check accepts both plain and binary `*` checksum markers and Windows line endings in `SHA256SUMS`. Duplicate entries are rejected. Use the actual backup path for both steps below. The check needs a running PostgreSQL container. It checks both files in the bundle and reads the entire dump without running SQL.

```bash
./scripts/restore.sh --check backups/appdb-YYYYMMDDTHHMMSSZ.XXXXXX
```

**Only proceed after a successful check and explicit target approval. The next command replaces the database.**

```bash
CONFIRM_RESTORE=appdb ./scripts/restore.sh backups/appdb-YYYYMMDDTHHMMSSZ.XXXXXX
```

`backup.sh` creates a separate directory with mode `0700` for every run. It contains these files with mode `0600`:

- `database.dump`: logical custom-format dump of the application database, including its database definition
- `globals.sql`: roles and global objects from `pg_dumpall --globals-only`
- `SHA256SUMS`: checksums for both files; published only after successful completion

Concurrent invocations use separate directories. Failed backups remove their incomplete directory. The helpers support database names containing letters, digits, and underscores.

`restore.sh` accepts the backup directory or its `database.dump`. Before terminating connections or overwriting the database, it verifies the dump's SHA-256 checksum, reads the complete archive without executing SQL, and checks its database name against `POSTGRES_DB` and `CONFIRM_RESTORE`. Validation uses a private temporary copy of the dump on the host; allow enough free disk space. Older flat dumps remain usable with their original `SHA256SUMS-<timestamp>.txt` file.

Restore then uses the database definition from the archive, restoring its owner, database privileges, comment, and database-specific settings. Restoring under a different database name is not supported by this helper. Required roles must exist in the target instance; the software files for extensions and other external dependencies must be available. Global objects are not imported automatically; review the matching `globals.sql` and restore it separately if needed.

Use backups from trusted sources only: checksums detect corruption but do not authenticate the sender. Successful validation does not replace a restore test with your own data and dependencies. SQL errors after restoration begins can abort the operation; there is no automatic complete rollback.

Backup frequency, retention, encryption, off-host storage, restore tests, and RPO/RTO remain operational responsibilities. The helpers neither encrypt backups nor schedule them. Configure WAL archiving for point-in-time recovery.

---

## BSI alignment

This setup follows the [shared BSI alignment for all database templates](../../../README.md#bsi-alignment). The [central implementation overview](../../../README.md#implementation-by-database) covers every DBMS; this README describes the PostgreSQL configuration and required operational tasks.

---

## Volumes and ports

| Mount / port | Description |
|--------------|-------------|
| `postgres_data:/var/lib/postgresql` | Persistent data parent directory for PostgreSQL 18 images |
| `./initdb:/docker-entrypoint-initdb.d:ro` | Initial SQL scripts, first start only |
| `../postgresql.conf:/etc/postgresql/postgresql.conf:ro` | Base server configuration |
| `../pg_hba.conf:/etc/postgresql/pg_hba.conf:ro` | Base authentication rules |
| `./ssl/{server.crt,server.key,ca.crt}` | Three read-only files under `/run/tls-source/`, private copies in `/etc/postgresql/ssl/` (TLS mode only) |
| `127.0.0.1:5432` | PostgreSQL access from the host |
| `127.0.0.1:8080` | Adminer access from the host |

---

## Operations

The following `up` command starts the base variant without TLS. Use the startup script below for TLS mode; plain `docker compose up -d` would apply the base definition again. `pg_isready` checks reachability, not successful authentication or TLS hostname verification.

```bash
docker compose up -d
docker compose logs -f
docker compose exec postgres psql -W -U app_admin -d appdb
docker compose exec -T postgres sh -c 'PGPASSWORD="$POSTGRES_PASSWORD" psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < scripts/check_config.sql
docker compose down
```

Track PostgreSQL, image, host, and platform updates regularly and test upgrades in advance. Define database log scope, forwarding, and retention for your environment.

TLS one-command startup:

```bash
./scripts/up-local-tls.sh
TLS=1 ./scripts/down.sh
```

Optional volume cleanup:

```bash
docker volume rm <project>_postgres_data
```

---

## References

- [PostgreSQL 18 SSL/TLS documentation](https://www.postgresql.org/docs/18/ssl-tcp.html)
- [PostgreSQL `pg_hba.conf` documentation](https://www.postgresql.org/docs/18/auth-pg-hba-conf.html)
- [PostgreSQL password authentication and SCRAM](https://www.postgresql.org/docs/18/auth-password.html)
- [PostgreSQL role attributes](https://www.postgresql.org/docs/18/role-attributes.html)
- [PostgreSQL: libpq TLS environment variables](https://www.postgresql.org/docs/18/libpq-envars.html)
- [PostgreSQL object privileges and ownership](https://www.postgresql.org/docs/18/sql-grant.html)
- [PostgreSQL connection settings](https://www.postgresql.org/docs/18/runtime-config-connection.html)
- [PostgreSQL resource settings](https://www.postgresql.org/docs/18/runtime-config-resource.html)
- [PostgreSQL WAL settings](https://www.postgresql.org/docs/18/runtime-config-wal.html)
- [PostgreSQL logging settings](https://www.postgresql.org/docs/18/runtime-config-logging.html)
- [PostgreSQL client timeout settings](https://www.postgresql.org/docs/18/runtime-config-client.html)
- [Postgres Docker Official Image documentation](https://github.com/docker-library/docs/blob/master/postgres/README.md)
