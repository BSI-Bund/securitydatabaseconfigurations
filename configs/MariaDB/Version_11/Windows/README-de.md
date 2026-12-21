# MariaDB – Windows

[Passwörter, API-Keys, Backup und Wiederherstellung](../../../../docs/Operations-de.md)

[English](README.md) · [Datenbankübersicht](../../README-de.md) · [BSI-Alignment](../../../README-de.md#bsi-alignment)

- [Installation und aktive Konfiguration](#installation-und-aktive-konfiguration)
- [Anmeldung und Benutzer](#anmeldung-und-benutzer)
- [TLS einrichten](#tls-einrichten)
- [Konfiguration prüfen](#konfiguration-prüfen)
- [Parameterreferenz](#parameterreferenz)
  - [Sicherheit & Netzwerk](#sicherheit--netzwerk)
  - [TLS/SSL](#tlsssl)
  - [Speicher & Performance](#speicher--performance)
  - [Zeichensätze](#zeichensätze)
  - [Protokollierung](#protokollierung)
  - [Binärlog](#binärlog)
  - [mariadb-dump](#mariadb-dump)
- [Betrieb](#betrieb)

## Installation und aktive Konfiguration

[MariaDB-MSI und Installationsanleitung](https://mariadb.com/docs/server/server-management/install-and-upgrade-mariadb/installing-mariadb/installing-mariadb-msi-packages-on-windows) verwenden. Die folgenden Pfade sind die Beispiele aus der mitgelieferten [`my.ini`](my.ini); tatsächliche Installations- und Dienstpfade prüfen.

| Zweck | Beispielpfad |
|-------|--------------|
| Binärdateien | `C:\Program Files\MariaDB 11.8\bin` |
| Aktive Konfiguration, im Dienst zu prüfen | `C:\Program Files\MariaDB 11.8\data\my.ini` |
| Initialisiertes Datenverzeichnis | `C:\Program Files\MariaDB 11.8\data` |
| Logverzeichnis der Vorlage | `C:\ProgramData\MariaDB\11.8\logs` |

Das Datenverzeichnis muss bereits durch die Installation initialisiert sein. Das Anlegen eines leeren Ordners ersetzt keine DBMS-Initialisierung. Vorhandene Datenverzeichnisse nicht durch eine neue Initialisierung überschreiben.

**Vor dem ersten Neustart** die TLS-Dateien wie unten beschrieben bereitstellen. Unter `C:/ProgramData/MariaDB/11.8` die Ordner `logs` und `Uploads` anlegen und Schreibrechte auf Dienstkonto und Administratoren beschränken. Bei bestehenden Installationen Binärlogs und Index vor dem Pfadwechsel sichern und ihre weitere Verfügbarkeit prüfen.

1. Den tatsächlichen Windows-Dienstnamen feststellen; unten wird `MariaDB` als Beispiel verwendet.
2. Mit `sc.exe qc MariaDB` prüfen, welche Konfiguration der Dienst lädt. Die mitgelieferte `my.ini` allein durch ihre Ablage im Repository wird nicht aktiv.
3. Pfade und Speicherwerte in der aktiven Konfiguration anpassen. Log- und gegebenenfalls Import-/Export-Verzeichnisse anlegen; dem Dienstkonto die benötigten Rechte geben.
4. Dienst nach der Anpassung neu starten und das konfigurierte Fehlerlog prüfen.

```powershell
sc.exe qc MariaDB
net stop MariaDB
net start MariaDB
sc.exe query MariaDB
```

Dienständerungen benötigen eine PowerShell mit Administratorrechten. Ein zweiter manuell gestarteter Server darf nicht dasselbe Datenverzeichnis wie der laufende Dienst verwenden.

## Anmeldung und Benutzer

Die Client-Befehle können in einer normalen PowerShell ausgeführt werden; der Aufrufoperator `&` führt den in Anführungszeichen angegebenen Programmpfad aus.

```powershell
& "C:\Program Files\MariaDB 11.8\bin\mariadb.exe" --host=127.0.0.1 --user=root --password --ssl --ssl-verify-server-cert --ssl-ca=C:/mariadb/ssl/ca-cert.pem
```

Das Passwort wird interaktiv abgefragt. Administrationskonten nur für Einrichtung und Wartung verwenden; Anwendungen erhalten eigene, eingeschränkte Konten.

Für die Beispielkonten zunächst die erlaubten Hosts in [`init_scripts/init_users.sql`](init_scripts/init_users.sql) anpassen. Dann aus einer administrativen Client-Sitzung die Datei ausführen, beispielsweise mit `SOURCE C:/Pfad/zum/Repository/configs/MariaDB/Version_11/Windows/init_scripts/init_users.sql;`. Das Skript legt `appdb`, `app_admin` und `app_reader` an; es initialisiert kein leeres Datenverzeichnis.

Alternativ `init_scripts\init_mariadb.bat` aufrufen. Das Skript führt ausschließlich die daneben liegende `init_users.sql` über den Client gegen den laufenden Dienst aus; es startet oder beendet keine Server. Das Administrationspasswort wird interaktiv abgefragt. Bei abweichender Installation `MARIADB_BIN`, `MARIADB_HOST`, `MARIADB_PORT` und `MARIADB_ADMIN` setzen. Fehlende Dateien und SQL-/Verbindungsfehler führen zu einem Exitcode ungleich null.

Neue Konten sind auf `127.0.0.1` beschränkt und gesperrt. In der geschützten Kontenverwaltung zuerst für jedes Konto ein eigenes Passwort festlegen. Erst danach entsperren. Bei geändertem Host alle Kontonamen entsprechend anpassen. Vorhandene Konten und frühere Freigaben für `%` separat prüfen.

```sql
ALTER USER 'app_admin'@'127.0.0.1' ACCOUNT UNLOCK;
ALTER USER 'app_reader'@'127.0.0.1' ACCOUNT UNLOCK;
```

Das Skript verwendet `MARIADB_CA` für die CA-Prüfung. Bei neuen Konten verhindert der ungültige Authentifizierungswert auch nach versehentlichem Entsperren eine Passwortanmeldung. Bestehende Konten werden nicht automatisch korrigiert. Konten aus älteren Vorlagen vor dem Entsperren einzeln prüfen.

## TLS einrichten

[Lokaler TLS-Generator](../../../../docs/TLS-de.md#lokale-zertifikate-erzeugen) für Tests mit Python ab 3.8 (`py -3`, `python` oder `python3`) und OpenSSL 3. Im Verzeichnis `Windows` zuerst die ACLs für den Ausgabeordner `ssl` und die private CA beschränken. Anschließend die erzeugten Dateien an die unten angegebenen Pfade übertragen.

```powershell
.\scripts\generate-local-tls.ps1
```

Die Vorlage aktiviert `require_secure_transport=ON` und TLS 1.2/1.3. Die Pfade in `[mysqld]` müssen auf das CA-Zertifikat, Serverzertifikat und den privaten Serverschlüssel zeigen. Nur Dienstkonto und Administratoren dürfen den Schlüssel lesen. Nach dem Neustart mit CA- und Namensprüfung verbinden. `SHOW SESSION STATUS LIKE 'Ssl_cipher';` muss einen Cipher anzeigen.

## Konfiguration prüfen

Die nachfolgende Referenz enthält Empfehlungen. Die tatsächlich wirksamen Werte mit `SHOW VARIABLES` prüfen, insbesondere Dateipfade, Netzwerkbindung, TLS und Speicherwerte. Ein erfolgreicher Dienststart allein bestätigt diese Einstellungen nicht.

## Parameterreferenz

### Sicherheit & Netzwerk

| Option              | Bedeutung                    | Empfehlung |
|---------------------|------------------------------|------------|
| `bind_address`      | Bind-IP                      | `127.0.0.1` (oder VPN-IP) |
| `skip_networking` | TCP/IP deaktivieren | `0`; `1` nur mit aktiviertem lokalem Transport (z. B. Named Pipe) |
| `skip_name_resolve` | DNS-Lookups vermeiden        | `1` |
| `max_connections`   | Maximale Clients             | 100–500 je nach Workload |
| `local_infile`      | `LOAD DATA LOCAL INFILE`     | `0` (deaktiviert) |
| `secure_file_priv` | Serverseitiger Dateiimport und -export | `C:/ProgramData/MariaDB/11.8/Uploads` |
| `symbolic-links`    | Symlinks in Tabellen         | `0` (deaktiviert) |

### TLS/SSL

| Option    | Bedeutung          | Empfehlung |
|-----------|--------------------|------------|
| `ssl-ca`  | CA-Zertifikat      | `C:/mariadb/ssl/ca-cert.pem` |
| `ssl-cert`| Server-Zertifikat  | `C:/mariadb/ssl/server-cert.pem` |
| `ssl-key` | Server-Schlüssel   | `C:/mariadb/ssl/server-key.pem` |

> TLS-Zwang per SQL: `ALTER USER 'app_admin'@'127.0.0.1' REQUIRE SSL;`

### Speicher & Performance

| Option                       | Bedeutung                | Empfehlung |
|------------------------------|--------------------------|------------|
| `innodb_buffer_pool_size` | Cache für InnoDB-Daten und -Indizes | Wenn überwiegend InnoDB-Tabellen genutzt werden, [60–70 % des verfügbaren RAM](https://mariadb.com/docs/server/ha-and-performance/mariadb-memory-allocation) einplanen. Vorlage `4G` |
| `innodb_log_file_size`       | Redo-Log-Größe           | 128–512 MB |
| `innodb_file_per_table`      | Separater Tablespace     | `1` |
| `innodb_flush_log_at_trx_commit` | Redo-Log bei Commit schreiben/synchronisieren | `1`; bei `2` ist Datenverlust nach einem Absturz möglich |
| `innodb_flush_method`        | I/O-Handling             | Unter Windows nicht pauschal übernehmen |
| `aria_pagecache_buffer_size` | Aria-Cache               | ~128 MB (Workload-abhängig) |
| `aria_log_file_size`         | Aria-Loggröße            | ~64 MB |

**Puffer dimensionieren.** Auf gemeinsam genutzten Rechnern zuerst den Speicherbedarf von Windows und anderen Anwendungen abziehen. Für die Berechnung nur das verbleibende Datenbankbudget verwenden. Bei 8 GiB verfügbarem RAM sind `5G` (62,5 %) ein möglicher Startwert. Unter Spitzenlast den Speicherverbrauch einschließlich Verbindungen und temporärer Tabellen prüfen. Bei anhaltender Auslagerung den Puffer verkleinern.

### Zeichensätze

| Option                  | Bedeutung            | Empfehlung |
|-------------------------|----------------------|------------|
| `character_set_server`  | Standardzeichensatz  | `utf8mb4` |
| `collation_server`      | Sortierung           | `utf8mb4_general_ci` |

### Protokollierung

| Option                       | Bedeutung                     | Empfehlung |
|------------------------------|-------------------------------|------------|
| `log_error`                  | Fehlerlog                     | Setzen |
| `slow_query_log`             | Langsame Abfragen             | Aktivieren |
| `slow_query_log_file`        | Datei für langsame Abfragen   | z. B. `C:/ProgramData/MariaDB/11.8/logs/mysql-slow.log` |
| `long_query_time`            | Schwelle „langsam“            | 1–2 s |
| `log_queries_not_using_indexes` | Ineffiziente Abfragen      | Aktivieren (bewusst) |
| `general_log`                | Alle Anfragen (Debug)         | `0` in Prod |
| `general_log_file`           | Pfad für General Query Log    | z.B. `C:/ProgramData/MariaDB/11.8/logs/mysql-general.log` |

### Binärlog

| Option                  | Bedeutung              | Empfehlung |
|-------------------------|------------------------|------------|
| `log_bin`               | Binärlog aktivieren    | Pfad setzen |
| `log_bin_index`         | Indexdatei             | Pfad setzen |
| `binlog_format`         | Binärlog-Format        | `MIXED` oder `ROW` |
| `sync_binlog`           | Synchronisation        | `1` |
| `expire_logs_days`      | Binlog-Aufbewahrung    | 7–14 Tage |
| `binlog_expire_logs_seconds` | Binlog-Aufbewahrung (neu) | 7–14 Tage (604800–1209600) |

### mariadb-dump

Das Werkzeug heißt [`mariadb-dump`](https://mariadb.com/docs/server/clients-and-utilities/backup-restore-and-import-clients/mariadb-dump); die vorhandene Optionsgruppe `[mysqldump]` wird weiterhin gelesen.

| Option            | Bedeutung                   | Empfehlung |
|-------------------|-----------------------------|------------|
| `quick`           | Zeilenweiser Export         | Aktivieren |
| `quote-names` | Bezeichner in Backticks setzen | Aktivieren |
| `max_allowed_packet` | Paketgröße bei Dumps     | `64M` oder höher |

## Betrieb

Backups, Aufbewahrung und Restore-Tests separat einrichten. Binärlogs ermöglichen zusammen mit einer geeigneten Sicherung ein Recovery-Konzept; ihre Aktivierung allein ist kein Backup. Logs nach den Pfaden in der aktiven `my.ini` auswerten. Für Prozessinformationen `tasklist /FI "IMAGENAME eq mysqld.exe"` verwenden; regulär über den Dienst stoppen.
