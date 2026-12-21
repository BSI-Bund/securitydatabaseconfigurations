# MySQL – Windows

[Passwörter, API-Keys, Backup und Wiederherstellung](../../../../docs/Operations-de.md)

[English](README.md) · [Datenbankübersicht](../../README-de.md) · [BSI-Alignment](../../../README-de.md#bsi-alignment)

- [Installation und aktive Konfiguration](#installation-und-aktive-konfiguration)
- [Anmeldung und Benutzer](#anmeldung-und-benutzer)
- [TLS einrichten](#tls-einrichten)
- [Konfiguration prüfen](#konfiguration-prüfen)
- [Parameterreferenz](#parameterreferenz)
  - [Netzwerk & Zugriff](#netzwerk--zugriff)
  - [TLS/SSL](#tlsssl)
  - [InnoDB – Performance & Dauerhaftigkeit](#innodb--performance--dauerhaftigkeit)
  - [Zeichensätze](#zeichensätze)
  - [Logging & Diagnose](#logging--diagnose)
  - [Binärlog](#binärlog)
  - [mysqldump](#mysqldump)
- [Betrieb](#betrieb)

## Installation und aktive Konfiguration

[MySQL-8.4-MSI mit MySQL Configurator](https://dev.mysql.com/doc/refman/8.4/en/windows-installation.html) verwenden. Die folgenden Pfade sind die Beispiele aus der mitgelieferten [`my.ini`](my.ini); tatsächliche Installations- und Dienstpfade prüfen.

| Zweck | Beispielpfad |
|-------|--------------|
| Binärdateien | `C:\Program Files\MySQL\MySQL Server 8.4\bin` |
| Aktive Konfiguration, im Dienst zu prüfen | `C:\Program Files\MySQL\MySQL Server 8.4\my.ini` |
| Initialisiertes Datenverzeichnis | `C:\ProgramData\MySQL\MySQL Server 8.4\Data` |
| Logverzeichnis der Vorlage | `C:\ProgramData\MySQL\MySQL Server 8.4\logs` |

Das Datenverzeichnis muss bereits durch die Installation initialisiert sein. Das Anlegen eines leeren Ordners ersetzt keine DBMS-Initialisierung. Vorhandene Datenverzeichnisse nicht durch eine neue Initialisierung überschreiben.

**Vor dem ersten Neustart** die TLS-Dateien wie unten beschrieben bereitstellen. Unter `C:/ProgramData/MySQL/MySQL Server 8.4` die Ordner `logs` und `Uploads` anlegen und Schreibrechte auf Dienstkonto und Administratoren beschränken. Bei bestehenden Installationen Binärlogs und Index vor dem Pfadwechsel sichern und ihre weitere Verfügbarkeit prüfen.

1. Den tatsächlichen Windows-Dienstnamen feststellen; unten wird `MySQL` als Beispiel verwendet.
2. Mit `sc.exe qc MySQL` prüfen, welche Konfiguration der Dienst lädt. Die mitgelieferte `my.ini` allein durch ihre Ablage im Repository wird nicht aktiv.
3. Pfade und Speicherwerte in der aktiven Konfiguration anpassen. Log- und gegebenenfalls Import-/Export-Verzeichnisse anlegen; dem Dienstkonto die benötigten Rechte geben.
4. Dienst nach der Anpassung neu starten und das konfigurierte Fehlerlog prüfen.

```powershell
sc.exe qc MySQL
net stop MySQL
net start MySQL
sc.exe query MySQL
```

Dienständerungen benötigen eine PowerShell mit Administratorrechten. Ein zweiter manuell gestarteter Server darf nicht dasselbe Datenverzeichnis wie der laufende Dienst verwenden.

## Anmeldung und Benutzer

Die Client-Befehle können in einer normalen PowerShell ausgeführt werden; der Aufrufoperator `&` führt den in Anführungszeichen angegebenen Programmpfad aus.

```powershell
& "C:\Program Files\MySQL\MySQL Server 8.4\bin\mysql.exe" --host=127.0.0.1 --user=root --password --ssl-mode=VERIFY_IDENTITY --ssl-ca=C:/mysql/ssl/ca-cert.pem
```

Das Passwort wird interaktiv abgefragt. Administrationskonten nur für Einrichtung und Wartung verwenden; Anwendungen erhalten eigene, eingeschränkte Konten.

Für eine neue Instanz in der administrativen Sitzung [init_users.sql](init_scripts/init_users.sql) mit `SOURCE` und dem vollständigen lokalen Dateipfad laden. Die Ausgabe enthält zufällige Passwörter. Keine Mitschnitte anfertigen. Die neuen lokalen Konten `app_admin` und `app_reader` bleiben gesperrt. Vor Freigabe über die geschützte Kontenverwaltung eigene Passwörter setzen, nur benötigte Konten entsperren und die Rechte prüfen. Bestehende Konten vorher separat prüfen.

## TLS einrichten

[Lokaler TLS-Generator](../../../../docs/TLS-de.md#lokale-zertifikate-erzeugen) für Tests mit Python ab 3.8 (`py -3`, `python` oder `python3`) und OpenSSL 3. Im Verzeichnis `Windows` zuerst die ACLs für den Ausgabeordner `ssl` und die private CA beschränken. Anschließend die erzeugten Dateien an die unten angegebenen Pfade übertragen.

```powershell
.\scripts\generate-local-tls.ps1
```

Die Vorlage aktiviert `require_secure_transport=ON` und TLS 1.2/1.3. Die Pfade in `[mysqld]` müssen auf das CA-Zertifikat, Serverzertifikat und den privaten Serverschlüssel zeigen. Nur Dienstkonto und Administratoren dürfen den Schlüssel lesen. Nach dem Neustart mit CA- und Namensprüfung verbinden. `SHOW SESSION STATUS LIKE 'Ssl_cipher';` muss einen Cipher anzeigen.

## Konfiguration prüfen

Die nachfolgende Referenz enthält Empfehlungen. Die tatsächlich wirksamen Werte mit `SHOW VARIABLES` prüfen, insbesondere Dateipfade, Netzwerkbindung, TLS und Speicherwerte. Ein erfolgreicher Dienststart allein bestätigt diese Einstellungen nicht.

## Parameterreferenz

### Netzwerk & Zugriff

| Option                  | Bedeutung                      | Empfehlung |
|-------------------------|--------------------------------|------------|
| `bind_address`          | Interface-Bindung              | `127.0.0.1` (oder VPN-IP) |
| `skip_networking` | TCP/IP deaktivieren | `0`; `1` nur mit aktiviertem lokalem Transport (z. B. Named Pipe) |
| `skip_name_resolve`     | DNS-Lookups vermeiden          | `1`; nutze IPs in `CREATE USER` |
| `max_connections`       | Gleichzeitige Verbindungen     | 100–500 je nach Workload |
| `local_infile`          | Client-Datei-Upload per SQL    | `0` (hart absichern) |
| `secure_file_priv` | Serverseitiger Dateiimport und -export | `C:/ProgramData/MySQL/MySQL Server 8.4/Uploads` |
| `lower_case_table_names`| Case-Semantik (Windows)        | `1` (Pflicht) |

### TLS/SSL

| Option                      | Bedeutung                  | Empfehlung |
|-----------------------------|----------------------------|------------|
| `ssl-ca` / `ssl-cert` / `ssl-key` | CA-Zertifikat / Serverzertifikat / privater Serverschlüssel | Pfade setzen; Rechte restriktiv |
| `require_secure_transport`  | Nur sichere Verbindungen   | `ON` nach TLS-Einrichtung |

### InnoDB – Performance & Dauerhaftigkeit

| Option                          | Wirkung                         | Empfehlung |
|---------------------------------|---------------------------------|------------|
| `innodb_buffer_pool_size` | Cache für InnoDB-Daten und -Indizes | Auf einem dedizierten Datenbankserver typischerweise [50–75 % des RAM](https://dev.mysql.com/doc/refman/8.4/en/memory-use.html). Vorlage `128M` |
| `innodb_redo_log_capacity`      | Redo-Log-Gesamtgröße (≥8.0)     | 1–4 GB je nach Schreiblast |
| `innodb_file_per_table`         | Separate Tablespaces            | `1` |
| `innodb_flush_log_at_trx_commit` | Redo-Log bei Commit schreiben/synchronisieren | `1`; bei `2` ist Datenverlust nach einem Absturz möglich |

**Puffer dimensionieren.** Auf gemeinsam genutzten Rechnern zuerst den Speicherbedarf von Windows und anderen Anwendungen abziehen. Für die Berechnung nur das verbleibende Datenbankbudget verwenden. Bei 8 GiB sind `4G` (50 %) ein vorsichtiger Startwert. Unter Spitzenlast den Speicherverbrauch einschließlich Verbindungen und temporärer Tabellen prüfen. Bei anhaltender Auslagerung den Puffer verkleinern.

### Zeichensätze

| Option                 | Empfehlung          |
|------------------------|---------------------|
| `character_set_server` | `utf8mb4`           |
| `collation_server`     | `utf8mb4_0900_ai_ci`|

### Logging & Diagnose

| Option                       | Zweck                          | Empfehlung |
|------------------------------|--------------------------------|------------|
| `log_error`                  | Fehlerprotokoll                | Immer setzen |
| `slow_query_log`             | Langsame Abfragen              | Aktiv; `long_query_time=1–2s` |
| `slow_query_log_file`        | Pfad Slow-Query-Log            | z. B. `C:/ProgramData/MySQL/MySQL Server 8.4/logs/mysql-slow.log` |
| `long_query_time`            | Schwelle „langsam“             | 1–2 s |
| `log_queries_not_using_indexes` | Index-Miss-Erkennung        | Aktiv in Tuning-Phasen |
| `general_log`                | Alle Abfragen loggen           | In Prod: `0` |
| `general_log_file`           | Pfad für General Query Log     | z.B. `C:/ProgramData/MySQL/MySQL Server 8.4/logs/mysql-general.log` |

### Binärlog

| Option                      | Empfehlung / Hinweis          |
|-----------------------------|-------------------------------|
| `log-bin`, `log-bin-index`  | Binärlog für PITR/Replikation |
| `sync_binlog`               | `1` für Dauerhaftigkeit            |
| `binlog_expire_logs_seconds`| 7–14 Tage                     |

### mysqldump

| Option              | Wirkung                 | Empfehlung     |
|---------------------|-------------------------|----------------|
| `quick`             | Streamt zeilenweise     | Aktivieren     |
| `quote-names` | Bezeichner in Backticks setzen | Aktivieren |
| `max_allowed_packet`| Größere Rows/Blobs      | ≥ `64M`        |

## Betrieb

Backups, Aufbewahrung und Restore-Tests separat einrichten. Binärlogs ermöglichen zusammen mit einer geeigneten Sicherung ein Recovery-Konzept; ihre Aktivierung allein ist kein Backup. Logs nach den Pfaden in der aktiven `my.ini` auswerten. Für Prozessinformationen `tasklist /FI "IMAGENAME eq mysqld.exe"` verwenden; regulär über den Dienst stoppen.
