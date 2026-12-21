# MongoDB 8 – Linux with Docker Compose

[Passwords, API keys, backup and recovery](../../../../docs/Operations.md)

[Deutsch](README-de.md) · [Database overview](../../README.md) · [BSI-Alignment](../../../README.md#bsi-alignment)

This template runs a single MongoDB instance. Files: [`mongod.conf`](mongod.conf) and [`mongodb-compose/docker-compose.yml`](mongodb-compose/docker-compose.yml). The Compose example uses version tag `mongo:8.3.11-noble`. The [version mapping](../../README.md#version-applicability-and-verification) distinguishes this Linux verification from the Windows template targeting 8.0.

- [Preparation](#preparation)
- [Startup and initialization](#startup-and-initialization)
- [Login and verification](#login-and-verification)
- [Configuration and logs](#configuration-and-logs)
- [Operations](#operations)
- [References](#references)

## Preparation

Install Docker with Compose, OpenSSL for the certificate example, and `mongosh` on the client. Run all following Compose commands from `mongodb-compose/`. Starting in this README directory:

```bash
cd mongodb-compose
umask 077
test -e .env || cp -n .env.example .env
chmod 600 .env
```

1. Set distinct passwords in `MONGO_PASSWORD` for `MONGO_ROOT_USER` (default `dbadmin` in `admin`) and `MONGO_APP_PASSWORD` for `MONGO_APP_USER` (default `appuser` in `appdb`).
2. [Local TLS generator](../../../../docs/TLS.md#generate-local-certificates) for testing with Python 3.8 or later and OpenSSL 3. The following command generates `ssl/test-ca.pem`, `ssl/test-server1.pem`, `ssl/client.pem`.

   ```bash
   ./scripts/generate-local-tls.sh
   ```

3. Prepare these files in `mongodb-compose/ssl/`:

| File | Contents and use |
|------|------------------|
| `test-ca.pem` | Public CA certificate; mounted into the server |
| `test-server1.pem` | Combined server key and certificate; mounted into the server |
| `client.pem` | Combined client key and certificate; for the client only |

4. Only `ssl/test-ca.pem` and `ssl/test-server1.pem` are mounted as read-only files, rather than the whole directory containing the client PEM. The startup wrapper initializes the log directory in volume `mongo_logs` with suitable permissions and copies the two server PEM files into a private tmpfs directory at `/etc/ssl/mongodb`. Files receive owner `mongodb` and mode `0600`; the client key stays on the client.
5. Run `docker compose config --quiet` and review the resolved configuration.

The template requires TLS. Because `allowConnectionsWithoutCertificates` is not enabled, clients also need a certificate signed by the same trusted CA. It does not replace username/password authentication.

## Startup and initialization

```bash
docker compose up -d
docker compose ps
docker compose logs --tail 100 mongodb
```

The host port is exclusively `127.0.0.1:${DB_PORT:-27017}`. `bindIp: 0.0.0.0` applies inside the container. The persistent data path is `/data/db`, matching the `mongo` volume.

A new volume gets an administrator and a `readWrite` user limited to `MONGO_DATABASE` via [10-app-user.js](mongodb-compose/initdb/10-app-user.js). The health check verifies the final server process and listening socket. Test login separately. `DB_PORT` sets the host port.

**Existing volumes:** Before upgrading, verify with the current administrator that all required accounts support SCRAM-SHA-256. In the existing `.env`, rename `MONGO_USER` to `MONGO_ROOT_USER`. Keep its value and `MONGO_PASSWORD` unchanged. If the administrator was `appuser`, keep `MONGO_ROOT_USER=appuser` for the `admin` database. Set a distinct `MONGO_APP_PASSWORD` for the application account in `appdb` and provision the application account on the old instance through an authenticated TLS session. Editing `.env` does not update stored accounts.

```javascript
db.getSiblingDB("appdb").createUser({user:"appuser", pwd:passwordPrompt(), mechanisms:["SCRAM-SHA-256"], roles:[{role:"readWrite",db:"appdb"}]})
```

The legacy default `appuser` in `admin` retains root privileges. Switch the application to `authSource=appdb` and the new application password. In the application session, use `db.runCommand({connectionStatus:1}).authInfo.authenticatedUserRoles` to confirm only `readWrite` on `appdb`. Then rotate the old administrative password and remove it from all applications. Verify separate working maintenance access before changing administrator privileges.

## Login and verification

Run on the host from `mongodb-compose/`. Adapt the username to `MONGO_ROOT_USER`; the password is requested interactively:

```bash
mongosh --host localhost --port 27017 --tls --tlsCAFile ssl/test-ca.pem --tlsCertificateKeyFile ssl/client.pem --username dbadmin --authenticationDatabase admin --password
```

In the administrative session:

```javascript
db.adminCommand({ getCmdLineOpts: 1 })
db.runCommand({ connectionStatus: 1 })
```

For application access use the same command with `--username appuser --authenticationDatabase appdb` and the application password.

## Configuration and logs

The supplied `mongod.conf` contains:

```yaml
# System logging
systemLog:
  destination: file
  path: /var/log/mongodb/mongod.log
  logAppend: true
  logRotate: rename
  verbosity: 0

# Storage options
storage:
  dbPath: /data/db

# Network options
net:
  bindIp: 0.0.0.0
  port: 27017
  maxIncomingConnections: 200
  tls:
    mode: requireTLS
    disabledProtocols: TLS1_0,TLS1_1
    certificateKeyFile: /etc/ssl/mongodb/test-server1.pem
    CAFile: /etc/ssl/mongodb/test-ca.pem

# Security options
security:
  authorization: enabled
  javascriptEnabled: false

# Parameters
setParameter:
  enableLocalhostAuthBypass: false
  authenticationMechanisms: SCRAM-SHA-256
```

`maxIncomingConnections: 200` and `verbosity: 0` are template values. The Compose command does not override logging verbosity.

After initialization, MongoDB writes to the configured log file. `docker compose logs` therefore does not show all database events. Example:

```bash
docker compose exec mongodb tail -n 100 /var/log/mongodb/mongod.log
```

## Operations

```bash
docker compose stop
docker compose start
docker compose down
```

`down` retains the data volume. Set up backups and restore tests separately. This template does not include a replica set or high availability configuration.

## References

- [MongoDB Docker image and initialization](https://hub.docker.com/_/mongo)
- [MongoDB: TLS configuration and client certificates](https://www.mongodb.com/docs/manual/tutorial/configure-ssl/)
