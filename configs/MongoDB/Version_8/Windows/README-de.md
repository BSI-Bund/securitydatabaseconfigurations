# MongoDB 8 – Windows

[Passwörter, API-Keys, Backup und Wiederherstellung](../../../../docs/Operations-de.md)

[English](README.md) · [Datenbankübersicht](../../README-de.md) · [BSI-Alignment](../../../README-de.md#bsi-alignment)

Die Vorlage [`mongod.conf`](mongod.conf) betreibt eine einzelne Instanz mit TLS und aktivierter Autorisierung. Für die Einrichtung werden MongoDB Community und separat `mongosh` benötigt: [Installation unter Windows](https://www.mongodb.com/docs/manual/tutorial/install-mongodb-on-windows/).

- [Vorbereitung](#vorbereitung)
- [Administrationskonto bei einer neuen Instanz anlegen](#administrationskonto-bei-einer-neuen-instanz-anlegen)
- [Regulärer Start und Anmeldung](#regulärer-start-und-anmeldung)
- [Wirksame Konfiguration prüfen](#wirksame-konfiguration-prüfen)

## Vorbereitung

Alle relativen Pfade beziehen sich auf dieses README-Verzeichnis. Vor einer Ersteinrichtung den vorhandenen MongoDB-Dienst geordnet stoppen und sicherstellen, dass kein anderer Prozess dasselbe Datenverzeichnis verwendet. Ein bestehendes Datenverzeichnis nicht neu initialisieren.

Die Konfiguration verwendet `C:\data\mongodb` für Daten und `C:\data\log` für Logs. In PowerShell anlegen und dem späteren Dienstkonto die benötigten Zugriffsrechte geben:

```powershell
New-Item -ItemType Directory -Force C:\data\mongodb, C:\data\log
```

[Lokaler TLS-Generator](../../../../docs/TLS-de.md#lokale-zertifikate-erzeugen) für Tests mit Python ab 3.8 (`py -3`, `python` oder `python3`) und OpenSSL 3. Im Verzeichnis `Windows` zuerst die ACLs für den Ausgabeordner `ssl` und die private CA beschränken. Anschließend die erzeugten Dateien an die unten angegebenen Pfade übertragen.

```powershell
.\scripts\generate-local-tls.ps1
```

Der Generator erstellt für diese Vorlage RSA-4096-Schlüssel für Server und Client. [MongoDB 8.0.13 unter Windows](https://github.com/mongodb/mongo/blob/r8.0.13/src/mongo/util/net/ssl_manager_windows.cpp#L795) lehnt private ECDSA-Schlüssel aus PEM-Dateien mit Fehler 140 ab.

**Bei vorhandenen ECDSA-Dateien** zuerst die ursprüngliche Entwicklungs-CA und den Ausgabeordner prüfen. Zur Neuausstellung `.\scripts\generate-local-tls.ps1 --renew` mit denselben zusätzlichen `--host`-Werten und gegebenenfalls derselben Passwortdatei ausführen. Die CA bleibt erhalten. Beide neuen PEM-Dateien an die unten angegebenen Ziele übertragen, die ACLs prüfen, den Dienst neu starten und die Anmeldung testen. Die Datenbank muss dafür nicht neu initialisiert werden.

Dateien aus `ssl` wie folgt zuordnen.

| Datei | Inhalt |
|-------|--------|
| `C:\data\test-ca.pem` | Öffentliches CA-Zertifikat |
| `C:\data\mongo-server1.pem` | Serverschlüssel und Serverzertifikat kombiniert |
| `C:\db-client\mongo-client.pem` | Clientschlüssel und Clientzertifikat kombiniert |

Der private CA-Schlüssel bleibt außerhalb des Datenbankservers. Die Server-SANs müssen `localhost` beziehungsweise die verwendeten DNS-Namen abdecken. Die Vorlage benötigt auch ein Clientzertifikat; Benutzer-/Passwortauthentifizierung bleibt zusätzlich erforderlich.

Die mitgelieferte Konfiguration bindet ausschließlich an `127.0.0.1` und Port **27018**. Für gewollten Remote-Zugriff Netzwerkfreigaben, TLS-Identitäten und Firewall-Regeln ausdrücklich anpassen.

Das Client-PEM in einem privaten Clientverzeichnis ablegen. Die Bootstrap-Datei in einem interaktiven Terminal starten, damit `passwordPrompt()` beide Eingaben verdeckt abfragen kann.

## Administrationskonto bei einer neuen Instanz anlegen

Die reguläre Konfiguration deaktiviert den Localhost-Authentifizierungs-Bypass. Das erste Administrationskonto muss deshalb vor dem Start mit dieser Konfiguration angelegt werden. Das neue Administrationspasswort wird während der Benutzeranlage zweimal interaktiv abgefragt; im Skript ist kein Passwort hinterlegt.

Für ein neues, noch nicht eingerichtetes Datenverzeichnis einen vorübergehenden Server ausschließlich auf localhost starten. In der ersten PowerShell:

```powershell
& "C:\Program Files\MongoDB\Server\8.0\bin\mongod.exe" --dbpath C:\data\mongodb --logpath C:\data\log\bootstrap.log --bind_ip 127.0.0.1 --port 27017 --noauth
```

In einer zweiten PowerShell im README-Verzeichnis, mit `mongosh` im Suchpfad:

```powershell
.\init_scripts\init_mongodb.bat --bootstrap
```

Nach erfolgreicher Benutzeranlage den temporären Server im ersten Fenster mit `Ctrl+C` geordnet beenden. Der temporäre Bootstrap-Port `27017` unterscheidet sich vom regulären Vorlagen-Port `27018`.

Das Batch-Skript verbindet sich nur mit der vorbereiteten Instanz und startet oder beendet keine Prozesse. `init_users.js` prüft vor der Benutzeranlage den erwarteten Datenpfad, reine Loopback-Bindung, deaktivierte Autorisierung und das Fehlen vorhandener Administrationsnutzer. Bei abweichenden Pfaden oder Ports `MONGO_BOOTSTRAP_DBPATH` und `MONGO_BOOTSTRAP_PORT` setzen; ohne `--bootstrap` wird der Aufruf abgelehnt. `mongosh` muss im Suchpfad liegen oder über `MONGOSH_EXE` als vollständiger Programmpfad angegeben werden. Fehler führen zu einem Exitcode ungleich null.

## Regulärer Start und Anmeldung

In PowerShell aus diesem README-Verzeichnis:

```powershell
& "C:\Program Files\MongoDB\Server\8.0\bin\mongod.exe" --config .\mongod.conf
```

Für dauerhaften Dienstbetrieb die Konfiguration beim tatsächlichen Windows-Dienst hinterlegen und mit `sc.exe qc MongoDB` prüfen. Dienst und manuellen Prozess nicht gleichzeitig für dasselbe Datenverzeichnis starten.

In einer zweiten PowerShell:

```powershell
mongosh --host localhost --port 27018 --tls --tlsCAFile C:\data\test-ca.pem --tlsCertificateKeyFile C:\db-client\mongo-client.pem --username admin --authenticationDatabase admin --password
```

Das Passwort wird interaktiv abgefragt. Das Skript erzeugt den Benutzer `admin` in der Authentifizierungsdatenbank `admin` mit der clusterweit wirksamen Rolle `root`; Anwendungskonten mit begrenzten Rollen separat anlegen.

## Wirksame Konfiguration prüfen

In einer administrativen `mongosh`-Sitzung `db.adminCommand({ getCmdLineOpts: 1 })` sowie `db.runCommand({ connectionStatus: 1 })` prüfen. Datenbanklogs liegen gemäß der Vorlage unter `C:\data\log\mongod.log`.

Die mitgelieferte Datei enthält:

```yaml
# System logging
systemLog:
  destination: file
  path: "C:\\data\\log\\mongod.log"
  logAppend: true
  logRotate: rename
  verbosity: 0

# Storage options
storage:
  dbPath: "C:\\data\\mongodb"

# Network options
net:
  bindIp: 127.0.0.1
  port: 27018
  maxIncomingConnections: 200
  tls:
    mode: requireTLS
    disabledProtocols: TLS1_0,TLS1_1
    certificateKeyFile: "C:\\data\\mongo-server1.pem"
    CAFile: "C:\\data\\test-ca.pem"

# Security options
security:
  authorization: enabled
  javascriptEnabled: false

# Parameters
setParameter:
  enableLocalhostAuthBypass: false
  authenticationMechanisms: SCRAM-SHA-256
```

Backups, Aufbewahrung und Restore-Tests sind separat einzurichten. Diese Anleitung beschreibt keine Replikation oder Hochverfügbarkeit.
