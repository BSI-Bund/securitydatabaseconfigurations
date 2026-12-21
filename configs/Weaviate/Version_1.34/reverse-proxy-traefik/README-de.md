# Weaviate 1.34.0 mit Traefik und TLS

[Passwörter, API-Keys, Backup und Wiederherstellung](../../../../docs/Operations-de.md)

[English](README.md) · [Weaviate-Basisvariante](../README-de.md) · [BSI-Alignment](../../../README-de.md#bsi-alignment)

Dieses eigenständige Compose-Setup stellt Weaviate über Traefik v3.5.6 per HTTPS bereit. Es verwendet das eigene Daten-Volume `weaviate_data_proxy`; Daten der Basisvariante werden nicht automatisch übernommen.

- [Vorbereitung und Netzwerkzugriff](#vorbereitung-und-netzwerkzugriff)
- [Zertifikat und Hostnamen](#zertifikat-und-hostnamen)
- [Start und TLS-Prüfung](#start-und-tls-prüfung)
- [Optionale Modellanbindung mit Ollama](#optionale-modellanbindung-mit-ollama)
- [Python-Beispiele](#python-beispiele)
- [Betrieb und Daten](#betrieb-und-daten)
- [Referenzen](#referenzen)

## Vorbereitung und Netzwerkzugriff

Voraussetzungen: Docker mit Compose, curl, OpenSSL 3 für das folgende Zertifikatsbeispiel und freie Host-Ports. Alle Befehle beziehen sich auf dieses README-Verzeichnis und Bash.

```bash
umask 077
test -e .env || cp -n .env.example .env
chmod 600 .env
```

In `.env` die API-Keys setzen und die Zuordnung zu `WEAVIATE_API_USERS` prüfen. `WEAVIATE_ROOT_USERS` bestimmt die Root-Identitäten; weiteren Nutzern passende Rollen zuweisen.

Bei einem Update bestehende `.env` prüfen. Für den Standardbetrieb `ENABLE_MODULES=` leeren und `AUTHORIZATION_RBAC_ENABLED=true` setzen. Bisherige direkte HTTP- und gRPC-Zugänge entfallen. REST-Clients auf die HTTPS-Adresse mit CA-Prüfung umstellen. Für externe gRPC-Clients einen separaten TLS-Zugang einrichten.

Die [Compose-Datei](docker-compose.yml) veröffentlicht die folgenden Zugänge:

| Zugang | Host-Bindung der Vorlage | Transport |
|--------|--------------------------|-----------|
| Traefik | `127.0.0.1:80` und `127.0.0.1:443` | HTTP-Weiterleitung auf HTTPS; TLS-Termination |

Die Host-Ports werden über `TRAEFIK_HTTP_PORT` und `TRAEFIK_HTTPS_PORT` gesteuert. Traefik verlangt TLS ab 1.2 und einen passenden SNI-Namen. Dashboard und Docker-Provider sind deaktiviert. Traefik läuft mit schreibgeschütztem Root-Dateisystem, ohne zusätzliche Privilegien bei der Programmausführung und nur mit `NET_BIND_SERVICE`. Intern verwendet Traefik HTTP zu Weaviate. Clients verbinden sich direkt per HTTPS mit dem konfigurierten DNS-Namen.

**Nur zur lokalen Diagnose** veröffentlicht die [optionale Zusatzdatei](docker-compose.direct.yml) HTTP und gRPC auf Loopback (`WEAVIATE_HTTP_PORT=8080`, `WEAVIATE_GRPC_PORT=50051`). Diese Zugänge umgehen die TLS-Terminierung. Zum Entfernen wieder nur die Basisdatei dieses Verzeichnisses mit `docker compose up -d` anwenden und die Ports kontrollieren.

```bash
docker compose -f docker-compose.yml -f docker-compose.direct.yml up -d
```

## Zertifikat und Hostnamen

Die Domainnamen in `.env`, den Zertifikats-SANs und der Client-Verbindung müssen übereinstimmen. Für die unveränderten Beispieldomains:

```bash
./scripts/generate-local-tls.sh
```

[Lokaler TLS-Generator](../../../../docs/TLS-de.md#lokale-zertifikate-erzeugen) für Tests mit Python 3.8 oder neuer und OpenSSL 3. Bei abweichendem `WEAVIATE_DOMAIN` denselben Namen mit `--host` angeben. Die Clients vertrauen `certs/ca.crt`. Die Datei [`dynamic/tls.yml`](dynamic/tls.yml) bindet `local.crt` und `local.key` ein und definiert die Header-Middleware. Außerdem enthält sie Router und Backend-Service; die Domain und der Backend-Port werden beim Laden aus den Traefik-Umgebungsvariablen eingesetzt. Nur `certs/local.crt` und `certs/local.key` werden einzeln schreibgeschützt in Traefik eingebunden; weitere Dateien im Zertifikatsordner werden nicht bereitgestellt.

Die Beispieldomains müssen auf den lokalen Host zeigen. Falls die lokale Namensauflösung dies nicht bereits erledigt, folgende Einträge in `/etc/hosts` beziehungsweise unter Windows in `C:\Windows\System32\drivers\etc\hosts` ergänzen:

```text
127.0.0.1 weaviate.docker.localhost
```

## Start und TLS-Prüfung

```bash
docker compose config --quiet
docker compose pull
docker compose up -d
docker compose ps
```

Die `.env.example` dieser Proxy-Variante deaktiviert Embedding-Module. Für die folgenden REST-Prüfungen ist Ollama nicht nötig. Einen einzelnen konfigurierten API-Key in Bash verdeckt eingeben.

```bash
read -r -s -p 'API key: ' WEAVIATE_API_KEY
printf '\n'
export WEAVIATE_API_KEY
curl --fail-with-body --cacert certs/ca.crt https://weaviate.docker.localhost/v1/.well-known/ready
printf 'Authorization: Bearer %s\n' "$WEAVIATE_API_KEY" | curl --fail-with-body --cacert certs/ca.crt https://weaviate.docker.localhost/v1/meta -H @-
printf 'Authorization: Bearer %s\n' "$WEAVIATE_API_KEY" | curl --fail-with-body --cacert certs/ca.crt https://weaviate.docker.localhost/v1/schema -H @-
```

Die Befehle prüfen das Serverzertifikat; `-k` wird nicht benötigt. Readiness bestätigt nur Betriebsbereitschaft. Der authentifizierte Aufruf muss zusätzlich erfolgreich sein. Die Compose-Healthchecks prüfen den lokalen HTTP-Endpunkt und belegen keine funktionierende TLS- oder API-Key-Prüfung.

## Optionale Modellanbindung mit Ollama

Der Service `ollama` ist bereits mit einem Compose-Profil definiert. In `.env` zunächst setzen:

```dotenv
ENABLE_MODULES=text2vec-ollama,generative-ollama
```

Dann starten und Modelle laden:

```bash
docker compose --profile ollama up -d
docker compose --profile ollama exec ollama ollama pull nomic-embed-text
docker compose --profile ollama exec ollama ollama pull llama3.2
```

Ollama teilt das Netzwerk `models` mit Weaviate. Port 11434 wird auch bei aktivem Profil nicht auf dem Host veröffentlicht. Die früheren Variablen `OLLAMA_PORT` und `OLLAMA_ENDPOINT` entfallen. Modelle im Container verwalten. Das Root-Dateisystem ist schreibgeschützt. Ollama kann in das Modell-Volume und nach `/tmp` schreiben und benötigt für Modell-Downloads ausgehenden Netzwerkzugriff.

Weaviate erreicht Ollama intern über `http://ollama:11434`. Nur die beiden explizit gewählten Module sollen in `/v1/meta` erscheinen. Für den Standardbetrieb `ENABLE_MODULES=` leeren und den optionalen Dienst stoppen.

## Python-Beispiele

Die Beispiele verwenden Python 3 mit Standardbibliothek, den oben exportierten API-Key und `certs/ca.crt`. Bei abweichendem Namen oder Port `WEAVIATE_URL` auf die vollständige HTTPS-Adresse setzen. Das [REST-Beispiel](example-clients-python/weaviate-rest-minimal.py) schreibt eine lokale Beispielfrage und liest sie zurück. Das [Ollama-Beispiel](example-clients-python/weaviate-ollama-client.py) setzt die beiden geladenen Modelle voraus und nutzt GraphQL über HTTPS. Beide ändern Daten. Weder der direkte HTTP-Port noch gRPC müssen veröffentlicht werden.

```bash
python3 example-clients-python/weaviate-rest-minimal.py
# Optional: Ollama
python3 example-clients-python/weaviate-ollama-client.py
unset WEAVIATE_API_KEY
```

## Betrieb und Daten

```bash
docker compose logs --tail 100 weaviate-db-proxy traefik
docker compose stop
docker compose start
docker compose down
```

`down` erhält die Daten-Volumes. Backups, Aufbewahrung und Restore-Tests separat einrichten. Basis- und Proxy-Variante verwenden unterschiedliche Weaviate-Volumes.

## Referenzen

- [Weaviate: Collection-Definition und REST-Feld `class`](https://docs.weaviate.io/weaviate/config-refs/collections)
- [Weaviate-Authentifizierung](https://docs.weaviate.io/deploy/configuration/authentication)
- [Traefik: Dashboard und Zugriffsschutz](https://doc.traefik.io/traefik/v3.5/operations/dashboard/)
- [Traefik: File-Provider](https://doc.traefik.io/traefik/reference/install-configuration/providers/others/file/)
- [Gemeinsame TLS-Anleitung](../../../../docs/TLS-de.md)
