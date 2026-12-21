# PostgreSQL - Windows

[Passwords, API keys, backup and recovery](../../../../docs/Operations.md)

[Deutsch](README-de.md) · [Database overview](../../README.md) · [BSI-Alignment](../../../README.md#bsi-alignment)

- [Security status](#security-status)
- [Installation notes](#installation-notes)
- [TLS mode](#tls-mode)
- [Roles and login](#roles-and-login)
- [Parameter reference](#parameter-reference)
  - [Network and authentication](#network-and-authentication)
  - [TLS](#tls)
  - [Storage and durability](#storage-and-durability)
  - [Logging and diagnostics](#logging-and-diagnostics)
  - [Runtime limits](#runtime-limits)
- [Init script](#init-script)
- [Windows commands](#windows-commands)
- [BSI alignment](#bsi-alignment)
- [References](#references)

## Security status

This is a secure baseline, not a production guarantee. It uses localhost-only access, SCRAM-SHA-256, explicit `pg_hba.conf` rules, conservative durability settings, and operational logging.

`postgres` is the bootstrap/maintenance role with superuser privileges. Use the example roles `app_admin` and `app_reader` for normal access.

Before production use, set unique passwords, enable TLS before remote access, restrict file ACLs, configure backups, test restore, and review Windows firewall/service permissions. No sample config can cover every security requirement of every deployment; secret management, encryption at rest, OS hardening, firewall rules, patch management, and application-layer controls still belong to the deployment.

Configure backup scheduling, encryption, off-host storage, retention, and restore tests separately on Windows; the Linux Compose helpers are not part of this setup. Plan WAL archiving for point-in-time recovery. Track PostgreSQL, host, and platform updates and define log scope, forwarding, and retention.

---

## Installation notes

Install via the PostgreSQL Windows installer:
[PostgreSQL Windows download](https://www.postgresql.org/download/windows/)

Default paths after installation:

- Binaries: `C:\Program Files\PostgreSQL\18\bin\`
- Config file: `C:\Program Files\PostgreSQL\18\data\postgresql.conf`
- HBA file: `C:\Program Files\PostgreSQL\18\data\pg_hba.conf`
- Data directory: `C:\Program Files\PostgreSQL\18\data\`
- Log directory: `C:\Program Files\PostgreSQL\18\data\log\`

The example `postgresql.conf` uses:

```ini
data_directory = 'C:/Program Files/PostgreSQL/18/data'
hba_file = 'C:/Program Files/PostgreSQL/18/data/pg_hba.conf'
```

Before startup, adapt paths in `postgresql.conf` and `pg_hba.conf` and copy them to the configuration location used by the service.

Start the Windows service:

```powershell
net start postgresql-x64-18
```

Open the PostgreSQL client:

```powershell
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -d postgres
```

After startup, check `SHOW config_file;` and `SHOW hba_file;` in an administrative session to identify the active files.

The [`init_users.sql`](init_scripts/init_users.sql) script creates new roles with `NOLOGIN`. Run from this directory.

```powershell
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -d postgres -v ON_ERROR_STOP=1 -f .\init_scripts\init_users.sql
```

---

## TLS mode

[Local TLS generator](../../../../docs/TLS.md#generate-local-certificates) for testing with the Python launcher `py -3` and OpenSSL 3. From the `Windows` directory first restrict ACLs on the `ssl` output directory and private CA. Then transfer the generated files to the paths specified below.

```powershell
.\scripts\generate-local-tls.ps1
```

PostgreSQL can accept TLS and non-TLS connections on the same TCP port. To require TLS, enable `ssl = on` and use `hostssl` rows in `pg_hba.conf`.

Included TLS-oriented files:

- `postgresql-tls.conf`
- `pg_hba-tls.conf`

Recommended Windows flow:

1. Create or install CA-issued certificates in `C:\postgresql\ssl\`.
2. Restrict `server.key` ACLs to the PostgreSQL service account and administrators.
3. Copy `pg_hba-tls.conf` to the data directory.
4. Merge the TLS settings, including `hba_file`, from `postgresql-tls.conf` into the active `postgresql.conf` and restart the service. Alternatively, explicitly configure the service with `config_file=.../postgresql-tls.conf`; copying the file alone does not activate it.
5. Connect clients with `sslmode=verify-full` and the trusted CA certificate.

Certificate generation is also described in the [TLS guide](../../../../docs/TLS.md).

---

## Roles and login

Recommended example roles:

| Role | Purpose | Privileges |
|------|---------|------------|
| `app_admin` | Write access and own objects in the sample database | Access to `appdb`, `CREATE` in schema `public`, `SELECT`/`INSERT`/`UPDATE`/`DELETE` on existing tables and sequence privileges, no superuser |
| `app_reader` | Read-only access | Access to `appdb`, `SELECT` in schema `public`, no superuser |
| `postgres` | Initialization, backup/restore, maintenance | Superuser; not for normal application access |

Set a separate password for each new role in an interactive administrative psql session. Enable login only after the password change succeeds. Check the current state of existing roles.

```text
\password app_admin
\password app_reader
```

```sql
ALTER ROLE app_admin LOGIN;
ALTER ROLE app_reader LOGIN;
```

After activation, both application roles have `LOGIN`, making them database users. `app_admin` has no general administration privileges: `ALTER` and `DROP` generally require object ownership. Table `public.users`, created by the initialization account, belongs to that account rather than `app_admin`.

---

## Parameter reference

### Network and authentication

| Option | Meaning | Recommendation |
|--------|---------|----------------|
| `listen_addresses` | Interface binding | `127.0.0.1`; use a trusted IP/VPN for remote access |
| `port` | PostgreSQL port | `5432` unless required otherwise |
| `max_connections` | Concurrent connections | Start with 100; add pooling if needed |
| `password_encryption` | Password hash format | `scram-sha-256` |
| `pg_hba.conf` | Client authentication policy | Localhost only by default |
| `pg_hba-tls.conf` | TLS-only client authentication policy | Use `hostssl`; reject accidental `hostnossl` access |

### TLS

| Option | Meaning | Recommendation |
|--------|---------|----------------|
| `ssl` | Enables TLS | `on` before allowing remote clients |
| `ssl_cert_file` | Server certificate | `C:/postgresql/ssl/server.crt` |
| `ssl_key_file` | Server private key | Restrict ACLs to the service account |
| `ssl_ca_file` | CA certificate | `C:/postgresql/ssl/ca.crt` |
| `ssl_min_protocol_version` | Minimum TLS version | `TLSv1.2` or stricter |

### Storage and durability

| Option | Meaning | Recommendation |
|--------|---------|----------------|
| `data_directory` | Database files | Dedicated directory with restricted permissions |
| `shared_buffers` | PostgreSQL buffer cache | Start with 25% of RAM on dedicated servers |
| `effective_cache_size` | Planner cache estimate | Around 50-75% of available memory |
| `fsync` | Flush WAL/data safely | `on` |
| `synchronous_commit` | Commit durability | `on` |
| `full_page_writes` | Crash safety | `on` |
| `wal_level` | WAL detail | `replica` for backup/replication readiness |

### Logging and diagnostics

| Option | Meaning | Recommendation |
|--------|---------|----------------|
| `logging_collector` | Collect logs into files | `on` for Windows service installs |
| `log_directory` | Log directory | `log` below the data directory |
| `log_connections` / `log_disconnections` | Session audit trail | `all` / `on` |
| `log_checkpoints` | Checkpoint diagnostics | `on` |
| `log_autovacuum_min_duration` | Autovacuum diagnostics | `10min` baseline |
| `log_min_error_statement` | Statements that cause errors | `error` baseline; review for sensitive query data |
| `log_min_duration_statement` | Slow query threshold | `1000` ms to start |
| `log_statement` | Statement logging | `ddl` |
| `log_lock_waits` | Lock wait diagnostics | `on` |

### Runtime limits

| Option | Meaning | Recommendation |
|--------|---------|----------------|
| `idle_in_transaction_session_timeout` | Ends idle open transactions | `10min` baseline |
| `statement_timeout` | Query runtime limit | Set per app/workload |
| `lock_timeout` | Lock wait limit | Set per app/workload |

---

## Init script

`init_scripts\init_postgresql.bat` applies the adjacent `init_users.sql` to the running service and shows active configuration paths. It does not start, stop, or reconfigure services. Set `POSTGRES_BIN`, `PGHOST`, `PGPORT`, and `PGUSER` if needed. Supply credentials through normal psql mechanisms; the batch file contains no password. SQL and connection failures return a nonzero exit code.

---

## Windows commands

| Command | Description |
|---------|-------------|
| `net start postgresql-x64-18` | Starts the PostgreSQL 18 Windows service. |
| `net stop postgresql-x64-18` | Stops the PostgreSQL 18 Windows service cleanly. |
| `sc.exe qc postgresql-x64-18` | Shows service configuration. |
| `sc.exe query postgresql-x64-18` | Shows service status. |
| `tasklist /FI "IMAGENAME eq postgres.exe"` | Checks whether PostgreSQL processes are running. |

---

## BSI alignment

This setup follows the [shared BSI alignment for all database templates](../../../README.md#bsi-alignment). The [central implementation overview](../../../README.md#implementation-by-database) covers every DBMS; this README describes the PostgreSQL configuration and required operational tasks.

---

## References

- [PostgreSQL 18 SSL/TLS documentation](https://www.postgresql.org/docs/18/ssl-tcp.html)
- [PostgreSQL `pg_hba.conf` documentation](https://www.postgresql.org/docs/18/auth-pg-hba-conf.html)
- [PostgreSQL password authentication and SCRAM](https://www.postgresql.org/docs/18/auth-password.html)
- [PostgreSQL role attributes](https://www.postgresql.org/docs/18/role-attributes.html)
- [PostgreSQL object privileges and ownership](https://www.postgresql.org/docs/18/sql-grant.html)
- [PostgreSQL connection settings](https://www.postgresql.org/docs/18/runtime-config-connection.html)
- [PostgreSQL resource settings](https://www.postgresql.org/docs/18/runtime-config-resource.html)
- [PostgreSQL WAL settings](https://www.postgresql.org/docs/18/runtime-config-wal.html)
- [PostgreSQL logging settings](https://www.postgresql.org/docs/18/runtime-config-logging.html)
- [PostgreSQL client timeout settings](https://www.postgresql.org/docs/18/runtime-config-client.html)

© 2026 - Secure database configurations
