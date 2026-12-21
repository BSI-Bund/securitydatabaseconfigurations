# MariaDB – Windows

[Passwords, API keys, backup and recovery](../../../../docs/Operations.md)

[Deutsch](README-de.md) · [Database overview](../../README.md) · [BSI alignment](../../../README.md#bsi-alignment)

- [Installation and active configuration](#installation-and-active-configuration)
- [Login and users](#login-and-users)
- [Configure TLS](#configure-tls)
- [Verify the configuration](#verify-the-configuration)
- [Parameter reference](#parameter-reference)
  - [Security & network](#security--network)
  - [TLS/SSL](#tlsssl)
  - [Storage & performance](#storage--performance)
  - [Character sets](#character-sets)
  - [Logging](#logging)
  - [binary log](#binary-log)
  - [mariadb-dump](#mariadb-dump)
- [Operations](#operations)

## Installation and active configuration

Use the [MariaDB MSI and installation guide](https://mariadb.com/docs/server/server-management/install-and-upgrade-mariadb/installing-mariadb/installing-mariadb-msi-packages-on-windows). The following paths are examples from the supplied [`my.ini`](my.ini); check the actual installation and service paths.

| Purpose | Example path |
|---------|--------------|
| Binaries | `C:\Program Files\MariaDB 11.8\bin` |
| Active configuration, to verify in service settings | `C:\Program Files\MariaDB 11.8\data\my.ini` |
| Initialized data directory | `C:\Program Files\MariaDB 11.8\data` |
| Template log directory | `C:\ProgramData\MariaDB\11.8\logs` |

The data directory must already have been initialized during installation. Creating an empty directory does not initialize the DBMS. Do not overwrite an existing data directory through reinitialization.

**Before the first restart** provision the TLS files as described below. Under `C:/ProgramData/MariaDB/11.8` create `logs` and `Uploads` and restrict write access to the service account and administrators. Before changing existing paths, back up binary logs and their index and verify continuity.

1. Determine the actual Windows service name; the examples below use `MariaDB`.
2. Use `sc.exe qc MariaDB` to check which configuration the service loads. Keeping `my.ini` in the repository does not activate it.
3. Adapt paths and memory settings in the active configuration. Create the log and any import/export directories; grant the service account the required permissions.
4. Restart the service and inspect the configured error log.

```powershell
sc.exe qc MariaDB
net stop MariaDB
net start MariaDB
sc.exe query MariaDB
```

Service changes require an administrator PowerShell. Do not run a second manually started server against the data directory of a running service.

## Login and users

Run client commands in a regular PowerShell; the `&` call operator executes the quoted program path.

```powershell
& "C:\Program Files\MariaDB 11.8\bin\mariadb.exe" --host=127.0.0.1 --user=root --password --ssl --ssl-verify-server-cert --ssl-ca=C:/mariadb/ssl/ca-cert.pem
```

The password is requested interactively. Use administration accounts for setup and maintenance; give applications separate, restricted accounts.

First adapt allowed hosts in [`init_scripts/init_users.sql`](init_scripts/init_users.sql). Run the file in an administrative client session, for example with `SOURCE C:/path/to/repository/configs/MariaDB/Version_11/Windows/init_scripts/init_users.sql;`. It creates `appdb`, `app_admin`, and `app_reader`; it does not initialize an empty data directory.

Alternatively, run `init_scripts\init_mariadb.bat`. It only applies the adjacent `init_users.sql` through the client to the running service; it does not start or stop servers. The administration password is requested interactively. Set `MARIADB_BIN`, `MARIADB_HOST`, `MARIADB_PORT`, and `MARIADB_ADMIN` for non-default installations. Missing files and SQL/connection failures produce a nonzero exit code.

New accounts are locked and limited to `127.0.0.1`. First set separate passwords in a protected account management tool. Only then unlock the accounts. Adjust account hosts consistently. Review existing accounts and previous `%` grants separately.

```sql
ALTER USER 'app_admin'@'127.0.0.1' ACCOUNT UNLOCK;
ALTER USER 'app_reader'@'127.0.0.1' ACCOUNT UNLOCK;
```

The script uses `MARIADB_CA` for CA verification. For new accounts an invalid authentication string prevents password login even after accidental unlock. Existing accounts are not automatically repaired. Review accounts from older templates individually before unlocking.

## Configure TLS

[Local TLS generator](../../../../docs/TLS.md#generate-local-certificates) for testing with Python 3.8 or newer (`py -3`, `python` or `python3`) and OpenSSL 3. From the `Windows` directory first restrict ACLs on the `ssl` output directory and private CA. Then transfer the generated files to the paths specified below.

```powershell
.\scripts\generate-local-tls.ps1
```

The template enables `require_secure_transport=ON` and TLS 1.2/1.3. Set the CA certificate, server certificate and private key paths in `[mysqld]`. Restrict private key access to the service account and administrators. After restarting, connect with CA and hostname verification. `SHOW SESSION STATUS LIKE 'Ssl_cipher';` must return a cipher.

## Verify the configuration

The following reference contains recommendations. Check effective values with `SHOW VARIABLES`, especially file paths, network binding, TLS, and memory settings. A successful service start alone does not confirm these values.

## Parameter reference

### Security & network

| Option              | Meaning                     | Recommendation |
|---------------------|-----------------------------|----------------|
| `bind_address`      | Bind IP                     | `127.0.0.1` (or VPN IP) |
| `skip_networking` | Disable TCP/IP | `0`; use `1` only with a local transport enabled (e.g. named pipe) |
| `skip_name_resolve` | Avoid DNS lookups           | `1` |
| `max_connections`   | Max clients                 | 100–500 depending on workload |
| `local_infile`      | `LOAD DATA LOCAL INFILE`    | `0` (disable) |
| `secure_file_priv` | Server-side file import and export | `C:/ProgramData/MariaDB/11.8/Uploads` |
| `symbolic-links`    | Symlinks in tables          | `0` (disable) |

### TLS/SSL

| Option    | Meaning           | Recommendation |
|-----------|-------------------|----------------|
| `ssl-ca`  | CA certificate    | `C:/mariadb/ssl/ca-cert.pem` |
| `ssl-cert`| Server certificate| `C:/mariadb/ssl/server-cert.pem` |
| `ssl-key` | Server key        | `C:/mariadb/ssl/server-key.pem` |

> Enforce TLS via SQL: `ALTER USER 'app_admin'@'127.0.0.1' REQUIRE SSL;`

### Storage & performance

| Option                       | Meaning                  | Recommendation |
|------------------------------|--------------------------|----------------|
| `innodb_buffer_pool_size` | Cache for InnoDB data and indexes | For mostly InnoDB workloads, [60–70% of available RAM](https://mariadb.com/docs/server/ha-and-performance/mariadb-memory-allocation). Template `4G` |
| `innodb_log_file_size`       | Redo log size            | 128–512 MB |
| `innodb_file_per_table`      | Separate tablespace      | `1` |
| `innodb_flush_log_at_trx_commit` | Write/flush redo log at commit | `1`; `2` can lose data after a crash |
| `innodb_flush_method`        | I/O handling             | Do not apply automatically on Windows |
| `aria_pagecache_buffer_size` | Aria cache               | ~128 MB (workload-dependent) |
| `aria_log_file_size`         | Aria log size            | ~64 MB |

**Sizing the buffer pool.** On shared hosts, first subtract the memory needed by Windows and other applications. Use the remaining database budget for the calculation. With 8 GiB available, try `5G` (62.5%) as a starting point. Check peak memory use including connections and temporary tables. Reduce the buffer pool if swapping persists.

### Character sets

| Option                  | Meaning            | Recommendation |
|-------------------------|--------------------|----------------|
| `character_set_server`  | Default charset    | `utf8mb4` |
| `collation_server`      | Collation          | `utf8mb4_general_ci` |

### Logging

| Option                       | Meaning                     | Recommendation |
|------------------------------|-----------------------------|----------------|
| `log_error`                  | Error log                   | Set |
| `slow_query_log`             | Slow queries                | Enable |
| `slow_query_log_file`        | Slow query log path         | e.g., `C:/ProgramData/MariaDB/11.8/logs/mysql-slow.log` |
| `long_query_time`            | Slow threshold              | 1–2 s |
| `log_queries_not_using_indexes` | Inefficient queries     | Enable consciously |
| `general_log`                | All queries (debug)         | `0` in prod |
| `general_log_file`           | Path for general query log  | e.g. `C:/ProgramData/MariaDB/11.8/logs/mysql-general.log` |

### binary log

| Option                  | Meaning              | Recommendation |
|-------------------------|----------------------|----------------|
| `log_bin`               | Enable binlog        | Set path |
| `log_bin_index`         | Index file           | Set path |
| `binlog_format`         | Binlog format        | `MIXED` or `ROW` |
| `sync_binlog`           | Synchronization      | `1` |
| `expire_logs_days`      | Binlog retention     | 7–14 days |
| `binlog_expire_logs_seconds` | Binlog retention (new) | 7–14 days (604800–1209600) |

### mariadb-dump

The tool is named [`mariadb-dump`](https://mariadb.com/docs/server/clients-and-utilities/backup-restore-and-import-clients/mariadb-dump); it still reads the existing `[mysqldump]` option group.

| Option            | Meaning                   | Recommendation |
|-------------------|---------------------------|----------------|
| `quick`           | Stream row by row         | Enable |
| `quote-names` | Quote identifiers with backticks | Enable |
| `max_allowed_packet` | Packet size for dumps  | `64M` or higher |

## Operations

Set up backups, retention, and restore tests separately. Binary logs support recovery together with a suitable backup; enabling them alone is not a backup. Review logs at the paths in the active `my.ini`. Use `tasklist /FI "IMAGENAME eq mysqld.exe"` for process information; stop the server through its service during normal operation.
