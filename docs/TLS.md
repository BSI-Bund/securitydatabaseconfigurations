# TLS certificates for the database templates

[Deutsch](TLS-de.md) · [Project overview](../README.md)

This guide describes a local OpenSSL example for CA, server, and client certificates. Integrate them into each DBMS using its own guide afterwards. Other environments can use existing certificates from their PKI.

- [Generate local certificates](#generate-local-certificates)
- [Prerequisites and working directory](#prerequisites-and-working-directory)
- [1. Create the CA](#1-create-the-ca)
- [2. Create the server certificate](#2-create-the-server-certificate)
- [3. Create a client certificate if required](#3-create-a-client-certificate-if-required)
- [4. Verify certificates](#4-verify-certificates)
- [5. Prepare files for the respective DBMS](#5-prepare-files-for-the-respective-dbms)
- [References](#references)

## Generate local certificates

For development and testing use the [shared generator](../scripts/generate-local-tls.py) with Python 3.8 or later and OpenSSL 3. It needs no third-party Python packages. When copying a template separately, copy the generator next to its launcher in the corresponding `scripts/` directory. A full checkout already includes it. Set `OPENSSL` to select an alternative OpenSSL 3 executable.

Run in the listed directory after setting credentials and before first startup. For Redis substitute the actual DNS name of the database endpoint.

| Template | Working directory | Command | Output |
|---|---|---|---|
| MariaDB | `Linux/mariadb-compose/` | `./scripts/generate-local-tls.sh` | `ssl/ca-cert.pem`, `server-cert.pem`, `server-key.pem` |
| MySQL | `Linux/mysql-compose/` | `./scripts/generate-local-tls.sh` | `ssl/ca-cert.pem`, `server-cert.pem`, `server-key.pem` |
| MongoDB | `Linux/mongodb-compose/` | `./scripts/generate-local-tls.sh` | `ssl/test-ca.pem`, `test-server1.pem`, `client.pem` |
| PostgreSQL | `Linux/postgres-compose/` | `./scripts/generate-local-tls.sh` | `ssl/ca.crt`, `server.crt`, `server.key` |
| Redis Enterprise | `Linux/` | `./scripts/generate-local-tls.sh --host cache.example.test` | `ssl/ca.crt`, `server.crt`, `server.key` |
| Weaviate | `reverse-proxy-traefik/` | `./scripts/generate-local-tls.sh` | `certs/ca.crt`, `local.crt`, `local.key` |

New keys default to ECDSA P-384. For [MongoDB Windows PEM files](../configs/MongoDB/Version_8/Windows/README.md), `mongodb --windows` generates RSA-4096 server and client keys. Certificates are signed with SHA-384. Existing development CAs are reused. For this exception, when following the manual steps below replace `-algorithm EC -pkeyopt ec_paramgen_curve:secp384r1` with `-algorithm RSA -pkeyopt rsa_keygen_bits:4096` in the commands for `server.key` and `client.key`.

**Windows.** In each of the four native Windows templates work from `Windows\` with Python 3.8 or newer (`py -3`, `python` or `python3`) and OpenSSL 3 on PATH. Restrict access to `ssl\` and the CA directory to your account using ACLs before generation. Output under `ssl\` uses the Linux filenames except for MongoDB, which uses `test-ca.pem`, `mongo-server1.pem` and `mongo-client.pem`. Copy only the required files to the configured service and client paths.

```powershell
.\scripts\generate-local-tls.ps1
```

**Trust and lifetime.** Each DBMS defaults to a dedicated development CA under `${XDG_DATA_HOME:-$HOME/.local/share}/db-sec-conf/<profile>-dev-ca`, normally under `%LOCALAPPDATA%\db-sec-conf\` on Windows. The profile is the lowercase DBMS name, using `redis` for Redis Enterprise. The generator creates a five-year CA once and reuses it. Without a password file, the local CA key remains unencrypted. Keep it exclusively in its protected CA directory. Distribute only the public CA certificate to clients. Use your organizational PKI in production.

**Protecting the development CA.** Before first use, set `TLS_CA_PASSWORD_FILE` to a protected file with a long random password on its first line. Store it outside Git, `CA_DIR` and `SSL_DIR` (Unix `0600`, private Windows ACL). Provide the same file for issuance and renewal. Existing unencrypted CAs remain unchanged. To migrate, use new `CA_DIR` and `SSL_DIR` paths and plan the trust change for clients.

- `CA_DIR` selects a private CA directory outside the Git checkout. `SSL_DIR` changes the output directory without changing Compose mounts. Relative paths refer to the working directory in the table. On Unix the CA directory requires mode `0700`, and private files get `0600`. MongoDB combines certificates and keys. Keep `client.pem` on the client.
- Repeat `--host name` for additional DNS names or IP addresses. The four conventional database templates include the service name, `localhost`, `127.0.0.1` and `::1`. For Redis and Traefik the supplied names form the entire SAN list. Traefik defaults to `weaviate.docker.localhost`. If you change it in `.env`, pass the new name explicitly with `--host`.
- Issued certificates default to 365 days. Shorten this with `--days 30` or `DAYS=30`. The CA must remain valid longer. The generator verifies the chain, all server names and intended purposes before publishing files.
- Existing files stop generation. For replacement, securely back up existing files and repeat the same command with `--renew` and all custom hostnames. The deployed CA must match the original CA. For expired CAs or previous self-signed certificates generate a fresh set in separate directories and update client trust.
- After replacement recreate the affected containers with the same Compose variant (`up -d --force-recreate`), including both Compose files for PostgreSQL. Reload native services following their guides. Retest the connection with CA and hostname verification. Generation alone does not activate TLS.

The remaining sections describe the alternative manual procedure with a passphrase-protected CA key.

## Prerequisites and working directory

Install OpenSSL with support for `req -addext`. The single-line OpenSSL commands work in a POSIX shell and PowerShell. Save the `.cnf` contents as text files in the same working directory.

Use a separate directory with restricted access outside the repository. Keep the CA key there; do not mount it into containers or copy it to database servers. `ca.key` is password-protected. Server and client keys are unencrypted for service use and require restrictive file permissions or Windows ACLs.

## 1. Create the CA

```sh
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:secp384r1 -aes-256-cbc -out ca.key
openssl req -x509 -new -key ca.key -sha384 -days 1825 -out ca.crt -subj "/CN=Database Example CA" -addext "basicConstraints=critical,CA:TRUE,pathlen:0" -addext "keyUsage=critical,keyCertSign,cRLSign"
```

The CA passphrase is requested interactively. Output: `ca.key` and `ca.crt`.

## 2. Create the server certificate

Save the following as `server-ext.cnf`. SAN entries must cover the actual DNS names and IP addresses used by clients; `db-server`, `localhost`, and `127.0.0.1` are examples.

```ini
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature
extendedKeyUsage=serverAuth
subjectAltName=DNS:db-server,DNS:localhost,IP:127.0.0.1,IP:::1
```

```sh
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:secp384r1 -out server.key
openssl req -new -key server.key -out server.csr -subj "/CN=db-server"
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial -out server.crt -days 365 -sha384 -extfile server-ext.cnf
```

Output: `server.key` and `server.crt`. Clients must trust the CA certificate and verify the server name they use.

## 3. Create a client certificate if required

The MongoDB templates in this repository also require a client certificate with their unchanged TLS configuration. For the other DBMSs, its use depends on the selected authentication method.

Save `client-ext.cnf`:

```ini
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature
extendedKeyUsage=clientAuth
```

```sh
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:secp384r1 -out client.key
openssl req -new -key client.key -out client.csr -subj "/CN=db-client"
openssl x509 -req -in client.csr -CA ca.crt -CAkey ca.key -CAserial ca.srl -out client.crt -days 365 -sha384 -extfile client-ext.cnf
```

Output: `client.key` and `client.crt`. The example CN `db-client` does not automatically create a database role. Configure certificate verification and database authentication separately.

## 4. Verify certificates

```sh
openssl verify -CAfile ca.crt -purpose sslserver -verify_hostname localhost server.crt
openssl verify -CAfile ca.crt -purpose sslclient client.crt
openssl x509 -in server.crt -noout -text
openssl x509 -in client.crt -noout -text
```

Replace `localhost` in the verification command when connecting through another DNS name. For an IP address, use `-verify_ip` instead of `-verify_hostname`. Inspect the expected SAN entries and `serverAuth` or `clientAuth` usage.

## 5. Prepare files for the respective DBMS

| DBMS | Required format | Integration |
|------|-----------------|-------------|
| MariaDB and MySQL | Separate PEM files for the CA, server certificate, and server key | Use the filenames configured in `ssl-ca`, `ssl-cert`, and `ssl-key`; check container mounts and read permissions |
| PostgreSQL | `ca.crt`, `server.crt`, `server.key` | Follow the platform TLS guide |
| MongoDB | Separate CA; server key and certificate combined in one PEM file; client PEM likewise | Linux and Windows guides specify filenames and destination paths |
| Redis Enterprise | Certificates according to the Redis Enterprise administration model | Integrate through the documented administration tools |
| Weaviate with Traefik | Certificate and key covering the proxy domain names | Follow the [Traefik guide](../configs/Weaviate/Version_1.34/reverse-proxy-traefik/README.md) |

For MongoDB, combine files in this order:

POSIX shell:

```sh
cat server.key server.crt > server.pem
cat client.key client.crt > client.pem
```

PowerShell through `cmd.exe`:

```powershell
cmd /c copy /b server.key+server.crt server.pem
cmd /c copy /b client.key+client.crt client.pem
```

Copy only the required certificates and keys into their destination directories. Adjust filenames to match the configuration; the CA key `ca.key` is not needed there. Enable TLS in the DBMS and test an actual client connection with CA and hostname verification.

## References

- [OpenSSL: req and X.509 extensions](https://docs.openssl.org/3.0/man1/openssl-req/)
- [OpenSSL: certificate verification](https://docs.openssl.org/3.0/man1/openssl-verification-options/)
- [MongoDB: TLS configuration](https://www.mongodb.com/docs/manual/tutorial/configure-ssl/)
- [PostgreSQL 18: TLS](https://www.postgresql.org/docs/18/ssl-tcp.html)
