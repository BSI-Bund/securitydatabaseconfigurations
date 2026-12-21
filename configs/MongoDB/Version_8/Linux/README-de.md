# MongoDB 8 – Linux mit Docker Compose

[Passwörter, API-Keys, Backup und Wiederherstellung](../../../../docs/Operations-de.md)

[English](README.md) · [Datenbankübersicht](../../README-de.md) · [BSI-Alignment](../../../README-de.md#bsi-alignment)

Diese Vorlage betreibt eine einzelne MongoDB-Instanz. Die Dateien sind [`mongod.conf`](mongod.conf) und [`mongodb-compose/docker-compose.yml`](mongodb-compose/docker-compose.yml). Das Compose-Beispiel verwendet den Versionstag `mongo:8.3.11-noble`. Die [Versionszuordnung](../../README-de.md#versionsgültigkeit-und-prüfstand) unterscheidet diesen Linux-Prüfstand von der Windows-Vorlage für 8.0.

- [Vorbereitung](#vorbereitung)
- [Start und Initialisierung](#start-und-initialisierung)
- [Anmeldung und Prüfung](#anmeldung-und-prüfung)
- [Konfiguration und Logs](#konfiguration-und-logs)
- [Betrieb](#betrieb)
- [Referenzen](#referenzen)

## Vorbereitung

Docker mit Compose, OpenSSL für das Zertifikatsbeispiel und `mongosh` auf dem Client werden benötigt. Alle folgenden Compose-Befehle laufen im Ordner `mongodb-compose/`. Ausgehend von diesem README-Verzeichnis:

```bash
cd mongodb-compose
umask 077
test -e .env || cp -n .env.example .env
chmod 600 .env
```

1. Für `MONGO_ROOT_USER` (Standard `dbadmin`, Datenbank `admin`) und `MONGO_APP_USER` (Standard `appuser`, Datenbank `appdb`) verschiedene Passwörter in `MONGO_PASSWORD` und `MONGO_APP_PASSWORD` setzen.
2. [Lokaler TLS-Generator](../../../../docs/TLS-de.md#lokale-zertifikate-erzeugen) für Tests mit Python 3.8 oder neuer und OpenSSL 3. Der folgende Befehl erzeugt `ssl/test-ca.pem`, `ssl/test-server1.pem`, `ssl/client.pem`.

   ```bash
   ./scripts/generate-local-tls.sh
   ```

3. Die folgenden Dateien in `mongodb-compose/ssl/` bereitstellen:

| Datei | Inhalt und Verwendung |
|-------|-----------------------|
| `test-ca.pem` | Öffentliches CA-Zertifikat; wird in den Server gemountet |
| `test-server1.pem` | Serverschlüssel und Serverzertifikat kombiniert; wird in den Server gemountet |
| `client.pem` | Clientschlüssel und Clientzertifikat kombiniert; nur für den Client |

4. Nur `ssl/test-ca.pem` und `ssl/test-server1.pem` werden als schreibgeschützte Datei-Mounts eingebunden, nicht der ganze Ordner mit dem Client-PEM. Das Startskript legt das Logverzeichnis im Volume `mongo_logs` mit passenden Rechten an und kopiert die beiden Server-PEM-Dateien in ein privates tmpfs-Verzeichnis unter `/etc/ssl/mongodb`. Die Dateien erhalten Eigentümer `mongodb` und Modus `0600`; der Clientschlüssel bleibt auf dem Client.
5. `docker compose config --quiet` ausführen und die aufgelöste Konfiguration prüfen.

Die Vorlage erzwingt TLS. Da `allowConnectionsWithoutCertificates` nicht aktiviert ist, benötigt der Client außerdem das von derselben vertrauenswürdigen CA signierte Clientzertifikat. Dieses ersetzt nicht die Anmeldung mit Benutzer und Passwort.

## Start und Initialisierung

```bash
docker compose up -d
docker compose ps
docker compose logs --tail 100 mongodb
```

Der Host-Port ist ausschließlich `127.0.0.1:${DB_PORT:-27017}`. `bindIp: 0.0.0.0` gilt innerhalb des Containers. Das persistente Datenverzeichnis ist `/data/db`, entsprechend dem Volume `mongo`.

Ein leeres Volume erhält einen Administrator und über [10-app-user.js](mongodb-compose/initdb/10-app-user.js) ein auf `MONGO_DATABASE` begrenztes `readWrite`-Konto. Der Healthcheck prüft den finalen Serverprozess und den TCP-Listener, die Anmeldung wird separat getestet. `DB_PORT` steuert den Host-Port.

**Bestehende Volumes:** Vor dem Update mit dem bisherigen Administrator prüfen, ob alle benötigten Konten SCRAM-SHA-256 unterstützen. In der bestehenden `.env` den Schlüssel `MONGO_USER` in `MONGO_ROOT_USER` umbenennen. Den bisherigen Wert und `MONGO_PASSWORD` beibehalten. War der Administrator bisher `appuser`, gilt weiterhin `MONGO_ROOT_USER=appuser` für die Datenbank `admin`. Für das separate Anwendungskonto in `appdb` ein eigenes `MONGO_APP_PASSWORD` setzen und das Anwendungskonto in der bisherigen Instanz über eine authentifizierte TLS-Sitzung separat anlegen. Ein Wechsel der `.env` ändert keine gespeicherten Konten.

```javascript
db.getSiblingDB("appdb").createUser({user:"appuser", pwd:passwordPrompt(), mechanisms:["SCRAM-SHA-256"], roles:[{role:"readWrite",db:"appdb"}]})
```

Beim bisherigen Standardkonto `appuser` in `admin` bleiben die Root-Rechte bestehen. Die Anwendung auf `authSource=appdb` und das neue Anwendungspasswort umstellen. In der Anwendungssitzung mit `db.runCommand({connectionStatus:1}).authInfo.authenticatedUserRoles` ausschließlich `readWrite` auf `appdb` bestätigen. Danach das bisherige Administratorpasswort wechseln und aus allen Anwendungen entfernen. Vor Änderungen an Administratorrechten einen getrennten funktionierenden Wartungszugang prüfen.

## Anmeldung und Prüfung

Auf dem Host im Ordner `mongodb-compose/` ausführen. Den Benutzernamen an `MONGO_ROOT_USER` anpassen; das Passwort wird interaktiv abgefragt:

```bash
mongosh --host localhost --port 27017 --tls --tlsCAFile ssl/test-ca.pem --tlsCertificateKeyFile ssl/client.pem --username dbadmin --authenticationDatabase admin --password
```

In der administrativen Sitzung:

```javascript
db.adminCommand({ getCmdLineOpts: 1 })
db.runCommand({ connectionStatus: 1 })
```

Für die Anwendung denselben Befehl mit `--username appuser --authenticationDatabase appdb` und Anwendungspasswort verwenden.

## Konfiguration und Logs

Die mitgelieferte `mongod.conf` enthält:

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

`maxIncomingConnections: 200` und `verbosity: 0` sind die Werte dieser Vorlage. Die Compose-Kommandozeile überschreibt die Log-Detailstufe nicht.

Nach der Initialisierung schreibt MongoDB in die konfigurierte Logdatei. `docker compose logs` zeigt daher nicht sämtliche Datenbankereignisse. Beispiel:

```bash
docker compose exec mongodb tail -n 100 /var/log/mongodb/mongod.log
```

## Betrieb

```bash
docker compose stop
docker compose start
docker compose down
```

`down` lässt das Daten-Volume bestehen. Backups und Restore-Tests sind separat einzurichten. Diese Vorlage enthält keinen Replica-Set- oder Hochverfügbarkeitsaufbau.

## Referenzen

- [MongoDB Docker-Image und Initialisierung](https://hub.docker.com/_/mongo)
- [MongoDB: TLS-Konfiguration und Clientzertifikate](https://www.mongodb.com/docs/manual/tutorial/configure-ssl/)
