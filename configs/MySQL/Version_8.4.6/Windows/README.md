# MySQL – Windows

[Passwords, API keys, backup and recovery](../../../../docs/Operations.md)

[Deutsch](README-de.md) · [Database overview](../../README.md) · [BSI alignment](../../../README.md#bsi-alignment)

- [Installation and active configuration](#installation-and-active-configuration)
- [Login and users](#login-and-users)
- [Configure TLS](#configure-tls)
- [Verify the configuration](#verify-the-configuration)
- [Parameter reference](#parameter-reference)
  - [Network & access](#network--access)
  - [TLS/SSL](#tlsssl)
  - [InnoDB – performance & durability](#innodb--performance--durability)
  - [Character sets](#character-sets)
  - [Logging & diagnostics](#logging--diagnostics)
  - [binary log](#binary-log)
  - [mysqldump](#mysqldump)
- [Operations](#operations)

## Installation and active configuration

Use the [MySQL 8.4 MSI with MySQL Configurator](https://dev.mysql.com/doc/refman/8.4/en/windows-installation.html). The following paths are examples from the supplied [`my.ini`](my.ini); check the actual installation and service paths.

| Purpose | Example path |
|---------|--------------|
| Binaries | `C:\Program Files\MySQL\MySQL Server 8.4\bin` |
| Active configuration, to verify in service settings | `C:\Program Files\MySQL\MySQL Server 8.4\my.ini` |
| Initialized data directory | `C:\ProgramData\MySQL\MySQL Server 8.4\Data` |
| Template log directory | `C:\ProgramData\MySQL\MySQL Server 8.4\logs` |

The data directory must already have been initialized during installation. Creating an empty directory does not initialize the DBMS. Do not overwrite an existing data directory through reinitialization.

**Before the first restart** provision the TLS files as described below. Under `C:/ProgramData/MySQL/MySQL Server 8.4` create `logs` and `Uploads` and restrict write access to the service account and administrators. Before changing existing paths, back up binary logs and their index and verify continuity.

1. Determine the actual Windows service name; the examples below use `MySQL`.
2. Use `sc.exe qc MySQL` to check which configuration the service loads. Keeping `my.ini` in the repository does not activate it.
3. Adapt paths and memory settings in the active configuration. Create the log and any import/export directories; grant the service account the required permissions.
4. Restart the service and inspect the configured error log.

```powershell
sc.exe qc MySQL
net stop MySQL
net start MySQL
sc.exe query MySQL
```

Service changes require an administrator PowerShell. Do not run a second manually started server against the data directory of a running service.

## Login and users

Run client commands in a regular PowerShell; the `&` call operator executes the quoted program path.

```powershell
& "C:\Program Files\MySQL\MySQL Server 8.4\bin\mysql.exe" --host=127.0.0.1 --user=root --password --ssl-mode=VERIFY_IDENTITY --ssl-ca=C:/mysql/ssl/ca-cert.pem
```

The password is requested interactively. Use administration accounts for setup and maintenance; give applications separate, restricted accounts.

For a new instance load [init_users.sql](init_scripts/init_users.sql) with `SOURCE` and the full local path in the administrative session. Output contains generated passwords. Do not record the session. New local accounts `app_admin` and `app_reader` remain locked. Set private passwords with protected account management, enable only required accounts and check permissions. Review existing accounts separately first.

## Configure TLS

[Local TLS generator](../../../../docs/TLS.md#generate-local-certificates) for testing with Python 3.8 or newer (`py -3`, `python` or `python3`) and OpenSSL 3. From the `Windows` directory first restrict ACLs on the `ssl` output directory and private CA. Then transfer the generated files to the paths specified below.

```powershell
.\scripts\generate-local-tls.ps1
```

The template enables `require_secure_transport=ON` and TLS 1.2/1.3. Set the CA certificate, server certificate and private key paths in `[mysqld]`. Restrict private key access to the service account and administrators. After restarting, connect with CA and hostname verification. `SHOW SESSION STATUS LIKE 'Ssl_cipher';` must return a cipher.

## Verify the configuration

The following reference contains recommendations. Check effective values with `SHOW VARIABLES`, especially file paths, network binding, TLS, and memory settings. A successful service start alone does not confirm these values.

## Parameter reference

### Network & access

| Option                  | Meaning                       | Recommendation |
|-------------------------|--------------------------------|----------------|
| `bind_address`          | Interface binding             | `127.0.0.1` (or VPN IP) |
| `skip_networking` | Disable TCP/IP | `0`; use `1` only with a local transport enabled (e.g. named pipe) |
| `skip_name_resolve`     | Avoid DNS lookups             | `1`; use IPs in `CREATE USER` |
| `max_connections`       | Concurrent connections        | 100–500 depending on workload |
| `local_infile`          | Client file upload via SQL    | `0` (lock down hard) |
| `secure_file_priv` | Server-side file import and export | `C:/ProgramData/MySQL/MySQL Server 8.4/Uploads` |
| `lower_case_table_names`| Case semantics (Windows)      | `1` (required) |

### TLS/SSL

| Option                      | Meaning                     | Recommendation |
|-----------------------------|-----------------------------|----------------|
| `ssl-ca` / `ssl-cert` / `ssl-key` | CA certificate / server certificate / private server key | Set paths; restrict permissions |
| `require_secure_transport`  | Only allow secure transport | `ON` after TLS setup |

### InnoDB – performance & durability

| Option                          | Effect                          | Recommendation |
|---------------------------------|---------------------------------|----------------|
| `innodb_buffer_pool_size` | Cache for InnoDB data and indexes | On a dedicated database server, typically [50–75% of RAM](https://dev.mysql.com/doc/refman/8.4/en/memory-use.html). Template `128M` |
| `innodb_redo_log_capacity`      | Total redo log size (≥8.0)      | 1–4 GB depending on write load |
| `innodb_file_per_table`         | Separate tablespaces            | `1` |
| `innodb_flush_log_at_trx_commit` | Write/flush redo log at commit | `1`; `2` can lose data after a crash |

**Sizing the buffer pool.** On shared hosts, first subtract the memory needed by Windows and other applications. Use the remaining database budget for the calculation. With 8 GiB, try `4G` (50%) as a conservative starting point. Check peak memory use including connections and temporary tables. Reduce the buffer pool if swapping persists.

### Character sets

| Option                 | Recommendation        |
|------------------------|-----------------------|
| `character_set_server` | `utf8mb4`             |
| `collation_server`     | `utf8mb4_0900_ai_ci`  |

### Logging & diagnostics

| Option                       | Purpose                       | Recommendation |
|------------------------------|-------------------------------|----------------|
| `log_error`                  | Error log                     | Always set |
| `slow_query_log`             | Slow queries                  | Enable; `long_query_time=1–2s` |
| `slow_query_log_file`        | Slow query log path           | e.g. `C:/ProgramData/MySQL/MySQL Server 8.4/logs/mysql-slow.log` |
| `long_query_time`            | Slow threshold                | 1–2 s |
| `log_queries_not_using_indexes` | Detect index misses        | Enable during tuning |
| `general_log`                | Log all queries               | Prod: `0` |
| `general_log_file`           | Path for general query log    | e.g. `C:/ProgramData/MySQL/MySQL Server 8.4/logs/mysql-general.log` |

### binary log

| Option                      | Recommendation / note         |
|-----------------------------|-------------------------------|
| `log-bin`, `log-bin-index`  | Binary log for PITR/replication |
| `sync_binlog`               | `1` for durability            |
| `binlog_expire_logs_seconds`| 7–14 days                     |

### mysqldump

| Option              | Effect                  | Recommendation |
|---------------------|-------------------------|----------------|
| `quick`             | Streams row by row      | Enable |
| `quote-names` | Quote identifiers with backticks | Enable |
| `max_allowed_packet`| Larger rows/blobs       | ≥ `64M` |

## Operations

Set up backups, retention, and restore tests separately. Binary logs support recovery together with a suitable backup; enabling them alone is not a backup. Review logs at the paths in the active `my.ini`. Use `tasklist /FI "IMAGENAME eq mysqld.exe"` for process information; stop the server through its service during normal operation.
