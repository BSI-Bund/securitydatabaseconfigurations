# Passwörter, API-Keys, Backup und Wiederherstellung

[English](Operations.md) · [Übersicht](../configs/README-de.md) · [TLS](TLS-de.md)

Für jedes System gelten dieselben Abnahmekriterien. Nur PostgreSQL unter Linux bringt ausführbare Backup- und Restore-Skripte mit. Die anderen Abschnitte beschreiben Verfahren und Beispiele für die jeweiligen Herstellerwerkzeuge. Kein Setup plant oder verschlüsselt Sicherungen automatisch.

## Zugangsdaten einrichten

Für eine **neue** Compose-Installation im Verzeichnis der jeweiligen `.env.example` entweder die manuelle Einrichtung aus der Plattformanleitung verwenden oder vor dem Kopieren den [Generator](../scripts/init-env.py) aufrufen. Im vollständigen Git-Checkout mit Python 3.8 oder neuer funktioniert das in allen sechs Varianten.

```bash
python3 "$(git rev-parse --show-toplevel)/scripts/init-env.py"
docker compose config --quiet
```

Der Generator behält die übrigen Vorlagenwerte bei und erzeugt pro Passwort oder API-Nutzer 32 zufällige Bytes als Hexadezimaltext. Er überschreibt keine vorhandene Datei. Unter Unix die Rechte auf `0600` begrenzen, unter Windows die ACL auf das Betriebskonto beschränken. Die Datei enthält Klartext. Auch privilegierte Containerverwaltung, Umgebungsvariablen und die Ausgabe von `docker compose config` ohne `--quiet` können Werte offenlegen. Für den Dauerbetrieb einen Secret-Manager mit kontrollierter Bereitstellung verwenden.

| System | Pflichtfelder und Bedeutung |
|---|---|
| MariaDB | `MARIADB_ROOT_PASSWORD` für Wartung, `MARIADB_PASSWORD` für `MARIADB_USER` |
| MySQL | `MYSQL_ROOT_PASSWORD` für Wartung, `MYSQL_PASSWORD` für `MYSQL_USER`. Beim Bootstrap im Root-Passwort keine doppelten Anführungszeichen, Backslashes oder Zeilenumbrüche verwenden. |
| MongoDB | `MONGO_PASSWORD` für `MONGO_ROOT_USER` in `admin`, `MONGO_APP_PASSWORD` für `MONGO_APP_USER` in `MONGO_DATABASE` |
| PostgreSQL | `POSTGRES_PASSWORD` für Wartung, `POSTGRES_APP_ADMIN_PASSWORD` für Schreibzugriff, `POSTGRES_APP_READER_PASSWORD` für Lesezugriff |
| Weaviate | `WEAVIATE_API_KEYS` in derselben Reihenfolge wie `WEAVIATE_API_USERS`. Basis standardmäßig zwei Keys, Proxy einer. Clients erhalten genau einen Key. |
| Redis Enterprise | Cluster-Administration, ACL-Nutzer und Speicherzugang in der Verwaltung getrennt einrichten. Keine Compose-Datei. |

Compose lehnt fehlende und leere Pflichtwerte ab. Ein gesetzter Shell-Wert kann die Datei übersteuern. Vor dem Start Herkunft, Eindeutigkeit, Benutzerzuordnung und Länge der Werte prüfen. Alte Beispielwerte bleiben in bestehenden Installationen gültig, bis sie aktiv gewechselt werden. Keine echten Zugangsdaten in Git, Befehlsargumenten, Tickets oder Testprotokollen ablegen.

## Zugangsdaten wechseln

1. Verbraucher, Hintergrundjobs und Healthchecks erfassen. Einen zweiten funktionierenden Verwaltungszugang prüfen. Bei Verdacht auf Offenlegung betroffene Zugänge sofort sperren und aktive Sitzungen prüfen.
2. Neue Zugangsdaten im Secret-Manager erzeugen. Falls unterbrechungsfreier Wechsel nötig ist, ein zweites Konto mit denselben minimalen Rechten vorbereiten. Bei nur einem Passwort pro Konto ein Wartungsfenster planen.
3. Änderung im Zielsystem anwenden. Bei MariaDB und MySQL das genaue Paar aus Nutzer und Host prüfen und das Passwort über die geschützte Kontenverwaltung ändern. Bei PostgreSQL interaktiv in psql etwa `\password app_reader` verwenden. Bei MongoDB in der richtigen Authentifizierungsdatenbank über TLS etwa `db.getSiblingDB("appdb").changeUserPassword("appuser", passwordPrompt())` verwenden. Bei Redis Enterprise ACL-Zuordnung und Datenbankzugang getrennt vom Clusterzugang aktualisieren.
4. Konfiguration, Clients und Jobs aktualisieren. Bei Weaviate zugehörige Keys, Nutzer und Root-Liste gemeinsam prüfen. Container mit derselben Compose-Variante neu erstellen, bei PostgreSQL TLS die TLS-Datei wieder einbinden. Änderungen an `.env` allein ändern keine bereits initialisierten SQL- oder MongoDB-Konten. Niemals zur Rotation Volumes löschen.
5. Mit frischen Sitzungen erlaubte und verbotene Aktionen prüfen. Alte Zugangsdaten entziehen und deren Ablehnung testen. Bei Fehlern den unabhängigen Verwaltungszugang für einen neuen Wechsel nutzen. Datum, verantwortliche Person und Ergebnis ohne Secrets dokumentieren.

## Sicherung planen und prüfen

- Pro Datenbank Verantwortliche, maximal tolerierbaren Datenverlust (RPO), maximale Wiederanlaufzeit (RTO), Sicherungsintervall und Löschfrist festlegen. Bei vier Stunden RPO genügt eine tägliche Vollsicherung allein nicht. Fehlgeschlagene Läufe und das Alter der letzten brauchbaren Kopie überwachen.
- Pro Lauf ein neues privates Verzeichnis außerhalb des Repositories anlegen. Quellsystem, UTC-Zeit, Versionen, Datenumfang, benötigte Erweiterungen, Rollen und Referenzwerte protokollieren. Konfiguration und Berechtigungen separat sichern. Schlüssel und Zugangsdaten getrennt verwahren und deren Wiederherstellung testen.
- Nur erfolgreiche, vollständige Exporte weitergeben. Vor der Übertragung SHA-256 je Datei erfassen, danach mit einer unabhängig geschützten Referenz vergleichen. Eine gemeinsam ausgetauschte Datei und Prüfsumme belegen keine Herkunft. Übertragung und Ablage verschlüsseln, eine getrennte unveränderbare Kopie vorhalten. Wiederherstellungsrechte vom Schreibzugang der Sicherung trennen.

```bash
umask 077
mkdir -p "$HOME/db-backups"
backup_dir=$(mktemp -d "$HOME/db-backups/run.XXXXXXXX") && cd "$backup_dir"
```

Nur nach erfolgreichem Verzeichniswechsel fortfahren. Für einen einzelnen fertigen Export etwa `sha256sum appdb.sql > SHA256SUMS` und auf dem Ziel `sha256sum -c SHA256SUMS` verwenden. Alternativen sind `shasum -a 256` und unter Windows `Get-FileHash .\appdb.sql -Algorithm SHA256`. Vorhandene Manifeste aufbewahren. Beispiele setzen passende Clientwerkzeuge, geprüfte Zertifikatspfade und vorab eingerichtete Backup- und Restore-Konten voraus. Der Host `restore.test` steht für ein leeres, isoliertes Testsystem mit passendem Zertifikat.

## MariaDB und MySQL

Die passenden Werkzeuge pro Produkt verwenden. Die Beispiele sichern `appdb` einschließlich Routinen, Triggern und Ereignissen. Während des Dumps Schemaänderungen verhindern. `--single-transaction` setzt für konsistente Tabellendaten InnoDB voraus. Bei anderen Engines Schreibzugriffe anhalten oder ein geeignetes physisches Verfahren wählen. Benutzer, Grants und benötigte Definer separat erfassen. Für zeitpunktgenaue Wiederherstellung zusätzlich Binärlogs und Startposition sichern.

### [MariaDB](https://mariadb.com/docs/server/clients-and-utilities/backup-restore-and-import-clients/mariadb-dump)

```bash
mariadb-dump --host=localhost --protocol=TCP --user=backup --password --ssl --ssl-verify-server-cert --ssl-ca=/secure/source-ca.pem --single-transaction --routines --events --triggers --result-file=appdb.sql appdb
```

### [MySQL](https://dev.mysql.com/doc/refman/8.4/en/mysqldump.html)

```bash
mysqldump --host=localhost --protocol=TCP --user=backup --password --ssl-mode=VERIFY_IDENTITY --ssl-ca=/secure/source-ca.pem --single-transaction --no-tablespaces --set-gtid-purged=OFF --routines --events --triggers --result-file=appdb.sql appdb
```

Der MySQL-Export lässt Tablespace-Definitionen und GTID-Übernahme aus. Für Replikationsaufbau ein eigenes Verfahren verwenden. Unter Windows dieselben Optionen mit den jeweiligen EXE-Dateien und lokalen Pfaden verwenden. `--result-file` vermeidet Textumwandlung durch PowerShell.

**Wiederherstellung** – Auf dem Testserver eine leere `appdb` mit passendem Zeichensatz und Kollation vorbereiten, benötigte Konten anlegen und geplante Ereignisse deaktiviert lassen. Den passenden Client starten, nur den geprüften Dump mit `SOURCE /secure/restore/appdb.sql` laden und alle Fehler auswerten. Zeilenzahlen, Views, Trigger, Routinen und Schreibverbot des Lesekontos prüfen.

```bash
mariadb --host=restore.test --user=restore --password --ssl --ssl-verify-server-cert --ssl-ca=/secure/test-ca.pem appdb
```

```bash
mysql --host=restore.test --user=restore --password --ssl-mode=VERIFY_IDENTITY --ssl-ca=/secure/test-ca.pem appdb
```

## MongoDB

Bei diesen Einzelinstanzen während der Sicherung Schreibzugriffe und Schemaänderungen anhalten. [mongodump](https://www.mongodb.com/docs/database-tools/mongodump/) für die Anwendungsdatenbank erfasst keine vollständige Benutzerverwaltung in `admin`. Rollen und Benutzer separat dokumentieren. Datenbank, TLS-Dateien und Port anpassen, unter Windows standardmäßig Port 27018. Die Werkzeuge fragen das Passwort ab.

```bash
mongodump --host=localhost --port=27017 --ssl --sslCAFile=/secure/source-ca.pem --sslPEMKeyFile=/secure/source-client.pem --username=backup --authenticationDatabase=admin --db=appdb --gzip --archive=appdb.archive.gz
```

Mit [mongorestore](https://www.mongodb.com/docs/database-tools/mongorestore/) in eine leere Testinstanz laden. Bei Fehlern ein neues leeres Ziel verwenden. Collection-Anzahl, Dokumente, Indexdefinitionen, Validatoren und Berechtigungen prüfen.

```bash
mongorestore --host=restore.test --ssl --sslCAFile=/secure/test-ca.pem --sslPEMKeyFile=/secure/test-client.pem --username=restore --authenticationDatabase=admin --nsInclude='appdb.*' --gzip --archive=appdb.archive.gz --stopOnError
```

## PostgreSQL

**Linux** – Aus `postgres-compose/` mit konfigurierter `.env` und laufendem Dienst arbeiten. `BACKUP_DIR` auf geschützten Speicher setzen. Der ausgegebene Paketpfad enthält `database.dump`, `globals.sql` und `SHA256SUMS`. Die globale SQL-Datei kann Passwort-Hashes enthalten. Rollenänderungen während beider Exporte vermeiden.

```bash
BACKUP_DIR="$HOME/db-backups" ./scripts/backup.sh
```

Den ausgegebenen Pfad einsetzen. Die Prüfung kontrolliert die Prüfsummen beider Dateien, den Datenbanknamen und die Lesbarkeit des Archivs. Sie führt `globals.sql` nicht aus. Ältere einzelne Dumps benötigen weiterhin das zugehörige alte Manifest.

```bash
./scripts/restore.sh --check /secure/restore/BUNDLE
```

Auf einem separaten Testhost Rollen und Erweiterungen vorbereiten, Zielcontainer und Datenbank unabhängig bestätigen. Der [Linux-Ablauf](../configs/PostgreSQL/Version_18.6/Linux/README-de.md#backup-und-restore) beendet Verbindungen und ersetzt die gleichnamige Datenbank nach Bestätigung. Auch bei identischem Datenbanknamen kann der Host falsch sein. Eigentümer, Schema- und Sequenzrechte, Tabellen und Standardrechte für neue Objekte prüfen.

**Windows** – Mit passenden PostgreSQL-Werkzeugen im geschützten Sicherungsverzeichnis ausführen. Für lokale Verbindungen Host und Port prüfen, für entfernte Ziele zusätzlich `PGSSLMODE=verify-full` und vertrauenswürdiges `PGSSLROOTCERT` setzen. Beide Dateien jeweils auf Erfolg prüfen. Globale Objekte nach Prüfung vor dem Datenimport bereitstellen.

```powershell
pg_dump.exe -h localhost -U postgres -W -Fc -C -f database.dump appdb
if ($LASTEXITCODE) { throw "pg_dump failed" }
pg_dumpall.exe -h localhost -U postgres -W --globals-only -f globals.sql
if ($LASTEXITCODE) { throw "pg_dumpall failed" }
Get-FileHash database.dump,globals.sql -Algorithm SHA256
```

Nur auf dem isolierten Testserver ohne vorhandene `appdb` nach Prüfsummenvergleich ausführen. [PostgreSQL-Dokumentation](https://www.postgresql.org/docs/18/backup-dump.html)

```powershell
pg_restore.exe -h localhost -U postgres -W -d postgres --create --exit-on-error database.dump
if ($LASTEXITCODE) { throw "pg_restore failed" }
```

## Redis Enterprise

1. Pro Datenbank im Cluster Manager periodische Backups auf externem Speicher einrichten. Zielberechtigungen und Zugriff der beteiligten Knoten prüfen. Einen manuellen Export auslösen und alle Dateien desselben Laufs zusammen aufbewahren. Module, Shards, Speichergrenzen, Eviction-Regeln, TLS und ACL-Zuordnungen dokumentieren.
2. Leere kompatible Testdatenbank mit passenden Modulen und ausreichendem Speicher anlegen. Über die [Importfunktion](https://redis.io/docs/latest/operate/rs/databases/import-export/) den vollständigen Dateisatz eines Laufs auswählen. Status und Fehler je Shard prüfen. Vorhandene Zieldaten können verloren gehen.
3. Schlüsseltypen, repräsentative Werte, verbleibende TTLs und ACL-Grenzen prüfen. Abgelaufene Schlüssel bei Mengenvergleichen berücksichtigen. Replikation und lokale Persistenz ersetzen keine externe Sicherung.

## Weaviate

1. Basis- und Proxy-Variante getrennt behandeln. Beide benötigen ein zusätzlich konfiguriertes [Backup-Backend](https://docs.weaviate.io/deploy/configuration/backups). Für die Version 1.34 die Unterstützung im verwendeten Image prüfen. Bei `backup-filesystem` das Modul zusätzlich aktivieren, ein eigenes beschreibbares Volume einbinden und `BACKUP_FILESYSTEM_PATH` darauf setzen. Fertige Sicherungen auf unabhängigen Speicher kopieren.
2. Für 1.34 benötigte Mandanten vorab aktivieren. Collections, Mandanten, Objektzahlen, Modul- und Modellversionen sowie RBAC-Zuordnungen erfassen. Mit autorisiertem Client `POST /v1/backups/filesystem` mit eindeutiger ID wie `{"id":"run-20261221-001"}` senden. `GET /v1/backups/filesystem/{id}` bis `SUCCESS` prüfen. Bei Fehler oder Zeitüberschreitung Lauf verwerfen und Ursache klären.
3. Auf einem kompatiblen Testsystem ohne gleichnamige Collections den geprüften Sicherungssatz unter demselben Backend bereitstellen. `POST /v1/backups/filesystem/{id}/restore` senden und denselben Pfad mit `GET` bis `SUCCESS` abfragen. Schema, Mandanten, Stichproben, Vektorsuche und verweigerten Zugriff prüfen. Ollama-Modelle, API-Keys und Traefik-Zertifikate separat bereitstellen.

## Abnahme und Störungsfall

Nach jeder wesentlichen Änderung und regelmäßig nach Betriebsplan eine Wiederherstellung aus dem externen Speicher durchführen. Testumgebung von produktiven Clients und ausgehenden Jobs isolieren. Bei Fehlern Umschaltung stoppen, letzte funktionierende Kopie schützen und auf einem frischen Ziel wiederholen. Erst nach fachlicher Freigabe umschalten. Testdaten anschließend kontrolliert entfernen.

| Nachweis | Eintrag im Betriebsprotokoll |
|---|---|
| Herkunft | System, Version, Backup-ID, UTC-Zeitpunkt, geprüfte Referenz |
| Wiederanlauf | Testziel, Beginn, Ende, erreichter Datenstand, Abweichung von RPO und RTO |
| Funktion | Soll/Ist je Stichprobe, Anmeldung, TLS, erlaubte und verweigerte Aktionen |
| Freigabe | Verantwortliche Person, Ergebnis, offene Maßnahmen, Termin des nächsten Tests |

## Audit, Protokolle und Verschlüsselung

- Vor dem Betrieb festlegen, wer Anmeldungen, fehlgeschlagene Zugriffe und Rechteänderungen prüft. Mit Testkonten prüfen, welche Ereignisse ankommen. Protokolle können SQL und personenbezogene Daten enthalten. Zugriff einschränken, manipulationsgeschützt ablegen und nach Ablauf der Aufbewahrungsfrist löschen.
- Das [MariaDB-Audit-Plugin](https://mariadb.com/docs/server/reference/plugins/mariadb-audit-plugin) ist optional. Vor Aktivierung die unterstützten Ereignisfilter und das Logziel testen. [MySQL Enterprise Audit](https://dev.mysql.com/doc/refman/8.4/en/audit-log.html) und [MongoDB Enterprise Auditing](https://www.mongodb.com/docs/manual/core/auditing/) sind in den Community-Vorlagen nicht enthalten. Bei Auditpflicht die benötigte Abdeckung vorab nachweisen. Fehler- und Slow-Query-Logs allein decken sie nicht ab.
- Für MongoDB mit `logRotate: rename` die [Rotation](https://www.mongodb.com/docs/manual/tutorial/rotate-log-files/) per authentifiziertem Wartungsjob mit `db.adminCommand({logRotate: 1})` auslösen. Dateiumbenennung und neue Einträge prüfen. Für alle Dienste Speicherplatz überwachen und alte Dateien kontrolliert entfernen. Binärlogs nur unter Berücksichtigung von Replikation und Wiederherstellung bereinigen.
- Daten-, Log- und Backup-Speicher separat verschlüsseln, etwa mit verschlüsselten Host-Volumes. Die MongoDB-Community-Vorlage richtet keine Verschlüsselung der Speicher-Engine ein. Schlüssel außerhalb der gesicherten Daten verwalten und ihre Wiederherstellung mitprüfen.
