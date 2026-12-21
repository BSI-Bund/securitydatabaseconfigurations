# Passwords, API keys, backup and recovery

[Deutsch](Operations-de.md) · [Overview](../configs/README.md) · [TLS](TLS.md)

All systems share the same acceptance criteria. Only PostgreSQL on Linux ships backup and restore scripts. The other sections describe workflows and examples for vendor tools. No setup automatically schedules or encrypts backups.

## Set up credentials

For a **new** Compose installation, work in the directory containing the relevant `.env.example`. Either follow the manual platform instructions or run the [generator](../scripts/init-env.py) before copying the file. This works in all six variants with a full Git checkout and Python 3.8 or later.

```bash
python3 "$(git rev-parse --show-toplevel)/scripts/init-env.py"
docker compose config --quiet
```

The generator preserves other template settings and produces 32 random bytes encoded as hex per password or API user. It never overwrites an existing file. Limit Unix permissions to `0600` and Windows ACLs to the operating account. This is a plaintext file. Privileged container administration, environment variables and the output of `docker compose config` without `--quiet` can also expose values. Use a secret manager with controlled delivery for ongoing operations.

| System | Required fields and purpose |
|---|---|
| MariaDB | `MARIADB_ROOT_PASSWORD` for maintenance, `MARIADB_PASSWORD` for `MARIADB_USER` |
| MySQL | `MYSQL_ROOT_PASSWORD` for maintenance, `MYSQL_PASSWORD` for `MYSQL_USER`. Avoid double quotes, backslashes and line breaks in the bootstrap root password. |
| MongoDB | `MONGO_PASSWORD` for `MONGO_ROOT_USER` in `admin`, `MONGO_APP_PASSWORD` for `MONGO_APP_USER` in `MONGO_DATABASE` |
| PostgreSQL | `POSTGRES_PASSWORD` for maintenance, `POSTGRES_APP_ADMIN_PASSWORD` for writes, `POSTGRES_APP_READER_PASSWORD` for reads |
| Weaviate | `WEAVIATE_API_KEYS` in the same order as `WEAVIATE_API_USERS`. Two keys for the base and one for the proxy by default. Give each client exactly one key. |
| Redis Enterprise | Configure cluster administrators, ACL users and storage credentials separately in the management interface. No Compose file. |

Compose rejects missing or empty required values. An exported shell value can override the file. Check provenance, uniqueness, mapping and length before starting. Old example credentials remain active in existing deployments until explicitly rotated. Keep real credentials out of Git, command arguments, tickets and test logs.

## Rotate credentials

1. Inventory clients, background jobs and health checks. Verify a second administrative access path. If exposure is suspected, disable affected access immediately and review active sessions.
2. Generate credentials in the secret manager. For uninterrupted rotation, prepare a second identity with the same minimal privileges. Schedule maintenance for accounts supporting only one password.
3. Apply the change on the server. In MariaDB and MySQL check the exact user and host pair and use protected account management. In PostgreSQL use interactive psql, for example `\password app_reader`. In MongoDB use the correct authentication database over TLS, for example `db.getSiblingDB("appdb").changeUserPassword("appuser", passwordPrompt())`. In Redis Enterprise update ACL assignments and database access separately from cluster access.
4. Update configuration, clients and jobs. In Weaviate check keys, users and root identities together. Recreate containers using the same Compose variant, including the TLS overlay for PostgreSQL TLS. Changes to `.env` alone do not rotate existing SQL or MongoDB accounts. Never delete volumes to rotate credentials.
5. Use fresh sessions to test allowed and denied operations. Revoke old credentials and verify rejection. On failure use the independent administration path to issue new credentials. Record the date, owner and outcome without secrets.

## Plan and verify a backup

- Define an owner, maximum tolerable data loss (RPO), maximum recovery time (RTO), schedule and deletion deadline per database. A daily full backup alone cannot meet a four-hour RPO. Monitor failed runs and the age of the last usable copy.
- Create a fresh private directory outside the repository for each run. Record source, UTC time, versions, scope, required extensions, roles and reference values. Preserve configuration and grants separately. Store keys and credentials separately and test their recovery.
- Publish only successful complete exports. Record SHA-256 per file before transfer and compare afterwards against an independently protected reference. A file and checksum replaced together cannot prove origin. Encrypt transport and storage and keep a separate immutable copy. Separate restore authority from backup write access.

```bash
umask 077
mkdir -p "$HOME/db-backups"
backup_dir=$(mktemp -d "$HOME/db-backups/run.XXXXXXXX") && cd "$backup_dir"
```

Continue only after changing directories successfully. For a single completed export use e.g. `sha256sum appdb.sql > SHA256SUMS` and at the destination `sha256sum -c SHA256SUMS`. Alternatives include `shasum -a 256` and Windows `Get-FileHash .\appdb.sql -Algorithm SHA256`. Preserve existing manifests. Examples assume matching client tools, verified certificate paths and preconfigured backup and restore accounts. The host `restore.test` represents an empty isolated test environment with a matching certificate.

## MariaDB and MySQL

Use the matching tools for each product. The examples capture `appdb` including routines, triggers and events. Prevent schema changes during the dump. Consistent table data with `--single-transaction` requires InnoDB. For other engines pause writes or choose a suitable physical backup. Capture users, grants and required definers separately. For point-in-time recovery also preserve binary logs and the starting position.

### [MariaDB](https://mariadb.com/docs/server/clients-and-utilities/backup-restore-and-import-clients/mariadb-dump)

```bash
mariadb-dump --host=localhost --protocol=TCP --user=backup --password --ssl --ssl-verify-server-cert --ssl-ca=/secure/source-ca.pem --single-transaction --routines --events --triggers --result-file=appdb.sql appdb
```

### [MySQL](https://dev.mysql.com/doc/refman/8.4/en/mysqldump.html)

```bash
mysqldump --host=localhost --protocol=TCP --user=backup --password --ssl-mode=VERIFY_IDENTITY --ssl-ca=/secure/source-ca.pem --single-transaction --no-tablespaces --set-gtid-purged=OFF --routines --events --triggers --result-file=appdb.sql appdb
```

The MySQL export omits tablespace definitions and GTID transfer. Use a dedicated process for replication setup. On Windows use the same options with the corresponding executables and local paths. Using `--result-file` avoids PowerShell text conversion.

**Restore** – On the test server prepare an empty `appdb` with matching character set and collation, create required accounts and keep scheduled events disabled. Start the matching client, load only the verified dump with `SOURCE /secure/restore/appdb.sql` and review all errors. Check row counts, views, triggers, routines and write denial for the reader.

```bash
mariadb --host=restore.test --user=restore --password --ssl --ssl-verify-server-cert --ssl-ca=/secure/test-ca.pem appdb
```

```bash
mysql --host=restore.test --user=restore --password --ssl-mode=VERIFY_IDENTITY --ssl-ca=/secure/test-ca.pem appdb
```

## MongoDB

Pause writes and schema changes during backup of these standalone instances. An application-only [mongodump](https://www.mongodb.com/docs/database-tools/mongodump/) does not capture all user management in `admin`. Document roles and users separately. Adjust database, TLS files and port, using port 27018 by default on Windows. The tools prompt for the password.

```bash
mongodump --host=localhost --port=27017 --ssl --sslCAFile=/secure/source-ca.pem --sslPEMKeyFile=/secure/source-client.pem --username=backup --authenticationDatabase=admin --db=appdb --gzip --archive=appdb.archive.gz
```

Load into an empty test instance with [mongorestore](https://www.mongodb.com/docs/database-tools/mongorestore/). Use a new empty target after a failure. Verify collection counts, documents, index definitions, validators and permissions.

```bash
mongorestore --host=restore.test --ssl --sslCAFile=/secure/test-ca.pem --sslPEMKeyFile=/secure/test-client.pem --username=restore --authenticationDatabase=admin --nsInclude='appdb.*' --gzip --archive=appdb.archive.gz --stopOnError
```

## PostgreSQL

**Linux** – Work from `postgres-compose/` with a configured `.env` and running service. Set `BACKUP_DIR` to protected storage. The reported bundle path contains `database.dump`, `globals.sql` and `SHA256SUMS`. The global SQL file can contain password hashes. Avoid role changes during both exports.

```bash
BACKUP_DIR="$HOME/db-backups" ./scripts/backup.sh
```

Substitute the reported path. The check verifies both checksums, the database name and archive readability. It does not execute `globals.sql`. Older standalone dumps still require their matching legacy manifest.

```bash
./scripts/restore.sh --check /secure/restore/BUNDLE
```

Prepare roles and extensions on a separate test host and independently confirm target container and database. The [Linux procedure](../configs/PostgreSQL/Version_18.6/Linux/README.md#backup-and-restore) terminates connections and replaces the same-named database after confirmation. The same database name can exist on the wrong host. Check ownership, schema and sequence privileges, tables and default privileges on new objects.

**Windows** – Run matching PostgreSQL tools in the protected backup directory. Verify host and port for local connections. For remote targets additionally set `PGSSLMODE=verify-full` and trusted `PGSSLROOTCERT`. Check each file for successful completion. Provision reviewed global objects before loading the data.

```powershell
pg_dump.exe -h localhost -U postgres -W -Fc -C -f database.dump appdb
if ($LASTEXITCODE) { throw "pg_dump failed" }
pg_dumpall.exe -h localhost -U postgres -W --globals-only -f globals.sql
if ($LASTEXITCODE) { throw "pg_dumpall failed" }
Get-FileHash database.dump,globals.sql -Algorithm SHA256
```

Run only on the isolated test server with no existing `appdb` after comparing checksums. [PostgreSQL documentation](https://www.postgresql.org/docs/18/backup-dump.html)

```powershell
pg_restore.exe -h localhost -U postgres -W -d postgres --create --exit-on-error database.dump
if ($LASTEXITCODE) { throw "pg_restore failed" }
```

## Redis Enterprise

1. Configure periodic backups to external storage per database in Cluster Manager. Verify destination permissions and access from participating nodes. Trigger a manual export and retain all files from the same run together. Document modules, shards, memory limits, eviction policy, TLS and ACL mappings.
2. Create an empty compatible test database with matching modules and enough memory. Use the [import function](https://redis.io/docs/latest/operate/rs/databases/import-export/) to select the complete file set from one run. Check status and errors per shard. Existing target data may be lost.
3. Verify key types, representative values, remaining TTLs and ACL boundaries. Account for expired keys when comparing counts. Replication and local persistence do not replace external backups.

## Weaviate

1. Treat base and proxy variants separately. Both need an explicitly configured [backup backend](https://docs.weaviate.io/deploy/configuration/backups). Check support in the 1.34 image in use. For `backup-filesystem`, enable the additional module, mount a separate writable volume and point `BACKUP_FILESYSTEM_PATH` at it. Copy completed backups to independent storage.
2. Activate required tenants before backup on 1.34. Record collections, tenants, object counts, module and model versions and RBAC assignments. Use an authorized client to send `POST /v1/backups/filesystem` with a unique ID such as `{"id":"run-20261221-001"}`. Poll `GET /v1/backups/filesystem/{id}` until `SUCCESS`. Reject failed or timed-out runs and investigate.
3. On a compatible test system without conflicting collection names, provide the verified backup through the same backend. Send `POST /v1/backups/filesystem/{id}/restore` and poll the same path with `GET` until `SUCCESS`. Check schema, tenants, samples, vector search and denied access. Provision Ollama models, API keys and Traefik certificates separately.

## Acceptance and failure handling

Restore from external storage after significant changes and on a regular schedule. Isolate the test environment from production clients and outbound jobs. On failure, stop cutover, protect the last known good copy and retry on a fresh target. Switch over only after business approval. Securely remove test data afterwards.

| Evidence | Operations record |
|---|---|
| Origin | System, version, backup ID, UTC timestamp, verified reference |
| Recovery | Test target, start, finish, recovered data point, variance from RPO and RTO |
| Function | Expected and actual sample results, authentication, TLS, allowed and denied operations |
| Approval | Owner, result, outstanding actions, next test date |

## Auditing, logs and encryption

- Assign responsibility for reviewing logins, denied access and privilege changes. Use test accounts to verify event coverage. Logs may contain SQL and personal data. Restrict access, protect against tampering and delete expired records.
- The [MariaDB Audit Plugin](https://mariadb.com/docs/server/reference/plugins/mariadb-audit-plugin) is optional. Test event filters and log destinations before enabling it. The Community templates do not include [MySQL Enterprise Audit](https://dev.mysql.com/doc/refman/8.4/en/audit-log.html) or [MongoDB Enterprise Auditing](https://www.mongodb.com/docs/manual/core/auditing/). Verify required audit coverage before deployment. Error and slow query logs alone are insufficient.
- For MongoDB with `logRotate: rename`, schedule an authenticated maintenance job to [rotate logs](https://www.mongodb.com/docs/manual/tutorial/rotate-log-files/) with `db.adminCommand({logRotate: 1})`. Verify renaming and new entries. Monitor disk space and expire old logs across services. Account for replication and recovery requirements before purging binary logs.
- Encrypt data, log and backup storage separately, for example on encrypted host volumes. The MongoDB Community template does not enable storage engine encryption. Keep keys separate from the protected data and include key recovery in restore tests.
