# Weaviate 1.34.0 with Traefik and TLS

[Passwords, API keys, backup and recovery](../../../../docs/Operations.md)

[Deutsch](README-de.md) · [Base Weaviate variant](../README.md) · [BSI alignment](../../../README.md#bsi-alignment)

This independent Compose setup exposes Weaviate over HTTPS through Traefik v3.5.6. It uses its own data volume, `weaviate_data_proxy`; data from the base variant is not transferred automatically.

- [Preparation and network exposure](#preparation-and-network-exposure)
- [Certificate and hostnames](#certificate-and-hostnames)
- [Startup and TLS verification](#startup-and-tls-verification)
- [Optional model integration with Ollama](#optional-model-integration-with-ollama)
- [Python examples](#python-examples)
- [Operations and data](#operations-and-data)
- [References](#references)

## Preparation and network exposure

Prerequisites: Docker with Compose, curl, OpenSSL 3 for the certificate example, and free host ports. Every command assumes this README directory and Bash.

```bash
umask 077
test -e .env || cp -n .env.example .env
chmod 600 .env
```

Set unique API keys in `.env` and check their mapping to `WEAVIATE_API_USERS`. `WEAVIATE_ROOT_USERS` determines root identities; assign appropriate roles to other users.

On upgrade, review the existing `.env`. For default operation clear `ENABLE_MODULES=` and set `AUTHORIZATION_RBAC_ENABLED=true`. Direct HTTP and gRPC ports are no longer published by default. Move REST clients to the HTTPS origin with CA verification. Provide a separate TLS endpoint for remote gRPC clients.

The [Compose file](docker-compose.yml) publishes these endpoints:

| Endpoint | Template host binding | Transport |
|----------|-----------------------|-----------|
| Traefik | `127.0.0.1:80` and `127.0.0.1:443` | HTTP redirect to HTTPS; TLS termination |

Set host ports using `TRAEFIK_HTTP_PORT` and `TRAEFIK_HTTPS_PORT`. Traefik requires TLS 1.2 or higher and matching SNI. Dashboard and Docker provider are disabled. Traefik uses a read-only root filesystem, no new privileges and only the `NET_BIND_SERVICE` capability. The internal connection to Weaviate uses HTTP. Clients connect directly via HTTPS to the configured DNS name.

**For local diagnostics only**, the [optional override](docker-compose.direct.yml) publishes HTTP and gRPC on loopback (`WEAVIATE_HTTP_PORT=8080`, `WEAVIATE_GRPC_PORT=50051`). These connections bypass TLS termination. Remove the ports by reapplying just the base file in this directory with `docker compose up -d` and verify port bindings.

```bash
docker compose -f docker-compose.yml -f docker-compose.direct.yml up -d
```

## Certificate and hostnames

Domains in `.env`, certificate SANs, and client connections must match. For the unchanged example domains:

```bash
./scripts/generate-local-tls.sh
```

[Local TLS generator](../../../../docs/TLS.md#generate-local-certificates) for testing with Python 3.8 or later and OpenSSL 3. For a custom `WEAVIATE_DOMAIN`, pass the same name with `--host`. Clients trust `certs/ca.crt`. [`dynamic/tls.yml`](dynamic/tls.yml) loads `local.crt` and `local.key` and defines the header middleware. It also defines the router and backend service; the domain and backend port are populated from Traefik environment variables when loaded. Only `certs/local.crt` and `certs/local.key` are individually mounted read-only into Traefik; other files in the certificate directory are not exposed.

The example domains must resolve to the local host. If local DNS does not already provide this, add these entries to `/etc/hosts`, or `C:\Windows\System32\drivers\etc\hosts` on Windows:

```text
127.0.0.1 weaviate.docker.localhost
```

## Startup and TLS verification

```bash
docker compose config --quiet
docker compose pull
docker compose up -d
docker compose ps
```

The proxy variant's `.env.example` disables embedding modules. Ollama is not needed for these REST checks. Enter one configured API key at the hidden Bash prompt.

```bash
read -r -s -p 'API key: ' WEAVIATE_API_KEY
printf '\n'
export WEAVIATE_API_KEY
curl --fail-with-body --cacert certs/ca.crt https://weaviate.docker.localhost/v1/.well-known/ready
printf 'Authorization: Bearer %s\n' "$WEAVIATE_API_KEY" | curl --fail-with-body --cacert certs/ca.crt https://weaviate.docker.localhost/v1/meta -H @-
printf 'Authorization: Bearer %s\n' "$WEAVIATE_API_KEY" | curl --fail-with-body --cacert certs/ca.crt https://weaviate.docker.localhost/v1/schema -H @-
```

These commands verify the server certificate; `-k` is not needed. Readiness only confirms service readiness. Also verify the authenticated request succeeds. Compose healthchecks inspect the local HTTP endpoint; they do not establish that TLS or API key checks work.

## Optional model integration with Ollama

The `ollama` service is already defined with a Compose profile. Set in `.env`:

```dotenv
ENABLE_MODULES=text2vec-ollama,generative-ollama
```

Then start the service and download models:

```bash
docker compose --profile ollama up -d
docker compose --profile ollama exec ollama ollama pull nomic-embed-text
docker compose --profile ollama exec ollama ollama pull llama3.2
```

Ollama shares the `models` network with Weaviate. Port 11434 stays unpublished even when the profile is enabled. The old `OLLAMA_PORT` and `OLLAMA_ENDPOINT` variables are ignored. Manage models inside the container. The root filesystem is read-only. Ollama can write to the model volume and `/tmp` and needs outbound connectivity to download models.

Weaviate reaches Ollama internally at `http://ollama:11434`. Only the two explicitly selected modules should appear in `/v1/meta`. For normal operation clear `ENABLE_MODULES=` and stop the optional service.

## Python examples

These examples use the Python 3 standard library, the exported API key and `certs/ca.crt`. For a custom host or port set `WEAVIATE_URL` to the full HTTPS origin. The [REST example](example-clients-python/weaviate-rest-minimal.py) inserts a local sample question and reads it back. The [Ollama example](example-clients-python/weaviate-ollama-client.py) requires both models and uses GraphQL over HTTPS. Both modify data. Neither requires direct HTTP or gRPC ports.

```bash
python3 example-clients-python/weaviate-rest-minimal.py
# Optional: Ollama
python3 example-clients-python/weaviate-ollama-client.py
unset WEAVIATE_API_KEY
```

## Operations and data

```bash
docker compose logs --tail 100 weaviate-db-proxy traefik
docker compose stop
docker compose start
docker compose down
```

`down` retains the data volumes. Set up backups, retention, and restore tests separately. Base and proxy variants use different Weaviate volumes.

## References

- [Weaviate: Collection definition and REST field `class`](https://docs.weaviate.io/weaviate/config-refs/collections)
- [Weaviate authentication](https://docs.weaviate.io/deploy/configuration/authentication)
- [Traefik: dashboard and access protection](https://doc.traefik.io/traefik/v3.5/operations/dashboard/)
- [Traefik: file provider](https://doc.traefik.io/traefik/reference/install-configuration/providers/others/file/)
- [Shared TLS guide](../../../../docs/TLS.md)
