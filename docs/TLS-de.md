# TLS-Zertifikate für die Datenbankvorlagen

[English](TLS.md) · [Projektübersicht](../README-de.md)

Diese Anleitung beschreibt ein lokales Beispiel mit OpenSSL für CA-, Server- und Client-Zertifikate. Die Einbindung in das jeweilige DBMS erfolgt anschließend nach dessen Anleitung. Für andere Umgebungen können vorhandene Zertifikate der eigenen PKI verwendet werden.

- [Lokale Zertifikate erzeugen](#lokale-zertifikate-erzeugen)
- [Voraussetzungen und Arbeitsverzeichnis](#voraussetzungen-und-arbeitsverzeichnis)
- [1. CA erstellen](#1-ca-erstellen)
- [2. Serverzertifikat erstellen](#2-serverzertifikat-erstellen)
- [3. Clientzertifikat erstellen, falls benötigt](#3-clientzertifikat-erstellen-falls-benötigt)
- [4. Zertifikate prüfen](#4-zertifikate-prüfen)
- [5. Dateien für das jeweilige DBMS bereitstellen](#5-dateien-für-das-jeweilige-dbms-bereitstellen)
- [Referenzen](#referenzen)

## Lokale Zertifikate erzeugen

Für Entwicklung und Tests den [gemeinsamen Generator](../scripts/generate-local-tls.py) mit Python 3.8 oder neuer und OpenSSL 3 verwenden. Er benötigt keine Python-Zusatzpakete. Bei einem separaten Download den Generator neben das jeweilige Startskript in dessen `scripts/`-Ordner kopieren. Für den vollständigen Checkout entfällt dieser Schritt. `OPENSSL` kann auf eine andere OpenSSL-3-Programmdatei zeigen.

Im angegebenen Verzeichnis nach Einrichtung der Zugangsdaten und vor dem ersten Start ausführen. Für Redis den tatsächlichen DNS-Namen des Datenbank-Endpunkts einsetzen.

| Vorlage | Arbeitsverzeichnis | Befehl | Ausgabe |
|---|---|---|---|
| MariaDB | `Linux/mariadb-compose/` | `./scripts/generate-local-tls.sh` | `ssl/ca-cert.pem`, `server-cert.pem`, `server-key.pem` |
| MySQL | `Linux/mysql-compose/` | `./scripts/generate-local-tls.sh` | `ssl/ca-cert.pem`, `server-cert.pem`, `server-key.pem` |
| MongoDB | `Linux/mongodb-compose/` | `./scripts/generate-local-tls.sh` | `ssl/test-ca.pem`, `test-server1.pem`, `client.pem` |
| PostgreSQL | `Linux/postgres-compose/` | `./scripts/generate-local-tls.sh` | `ssl/ca.crt`, `server.crt`, `server.key` |
| Redis Enterprise | `Linux/` | `./scripts/generate-local-tls.sh --host cache.example.test` | `ssl/ca.crt`, `server.crt`, `server.key` |
| Weaviate | `reverse-proxy-traefik/` | `./scripts/generate-local-tls.sh` | `certs/ca.crt`, `local.crt`, `local.key` |

Neue Schlüssel verwenden standardmäßig ECDSA P-384. Für die [Windows-PEM-Dateien von MongoDB](../configs/MongoDB/Version_8/Windows/README-de.md) erzeugt `mongodb --windows` RSA-4096-Schlüssel für Server und Client. Die Zertifikate werden mit SHA-384 signiert. Vorhandene Entwicklungs-CAs werden weiterverwendet. Bei manueller Erstellung für diese Ausnahme unten in den Befehlen für `server.key` und `client.key` jeweils `-algorithm EC -pkeyopt ec_paramgen_curve:secp384r1` durch `-algorithm RSA -pkeyopt rsa_keygen_bits:4096` ersetzen.

**Windows.** In den vier nativen Windows-Vorlagen im jeweiligen Ordner `Windows\` mit Python ab 3.8 (`py -3`, `python` oder `python3`) und OpenSSL 3 im Suchpfad arbeiten. Vor der Erzeugung den Zugriff auf `ssl\` und das CA-Verzeichnis per ACL auf das eigene Konto beschränken. Die Ausgabe unter `ssl\` folgt den Linux-Dateinamen, für MongoDB gelten `test-ca.pem`, `mongo-server1.pem` und `mongo-client.pem`. Nur benötigte Dateien an die konfigurierten Dienst- und Clientpfade kopieren.

```powershell
.\scripts\generate-local-tls.ps1
```

**Vertrauen und Laufzeit.** Jedes DBMS nutzt standardmäßig eine eigene Entwicklungs-CA unter `${XDG_DATA_HOME:-$HOME/.local/share}/db-sec-conf/<profil>-dev-ca`, unter Windows standardmäßig unter `%LOCALAPPDATA%\db-sec-conf\`. Der Profilname ist der kleingeschriebene DBMS-Name, für Redis Enterprise `redis`. Der Generator legt die CA einmalig für fünf Jahre an und verwendet sie erneut. Ohne Passwortdatei bleibt der lokale CA-Schlüssel unverschlüsselt. Ihn ausschließlich im geschützten CA-Verzeichnis belassen. Nur das öffentliche CA-Zertifikat an Clients verteilen. Für den Produktivbetrieb die eigene PKI einsetzen.

**Passwortschutz der Entwicklungs-CA.** Vor dem ersten Aufruf `TLS_CA_PASSWORD_FILE` auf eine geschützte Datei mit einem langen zufälligen Passwort in der ersten Zeile setzen. Die Datei außerhalb von Git, `CA_DIR` und `SSL_DIR` verwahren (Unix `0600`, Windows private ACL). Bei jeder Ausstellung und Erneuerung denselben Zugriff bereitstellen. Eine bestehende unverschlüsselte CA bleibt unverändert. Für die Umstellung ein neues `CA_DIR` und `SSL_DIR` verwenden und den Vertrauenswechsel bei den Clients planen.

- `CA_DIR` wählt ein eigenes privates CA-Verzeichnis außerhalb des Git-Checkouts. `SSL_DIR` ändert den Ausgabeordner, nicht die Compose-Mounts. Relative Pfade beziehen sich auf das Arbeitsverzeichnis der Tabelle. Unter Unix benötigt das CA-Verzeichnis Modus `0700`, private Dateien erhalten `0600`. MongoDB kombiniert Zertifikat und Schlüssel. `client.pem` bleibt beim Client.
- `--host name` lässt sich für weitere DNS-Namen oder IP-Adressen wiederholen. Die vier klassischen Datenbankvorlagen enthalten Dienstname, `localhost`, `127.0.0.1` und `::1`. Für Redis und Traefik bilden die angegebenen Namen die vollständige SAN-Liste. Bei Traefik ist die Vorgabe `weaviate.docker.localhost`. Bei Änderung in `.env` den neuen Namen ausdrücklich mit `--host` angeben.
- Standardmäßig gelten die ausgestellten Zertifikate 365 Tage. `--days 30` oder `DAYS=30` verkürzt die Laufzeit. Die CA muss länger gültig sein. Der Generator prüft die Kette, alle Servernamen und die Verwendungszwecke vor der Ausgabe.
- Vorhandene Dateien stoppen die Erzeugung. Für einen Austausch die bisherigen Dateien geschützt sichern und denselben Aufruf mit `--renew` sowie allen eigenen Hostnamen wiederholen. Die bereitgestellte CA muss zur ursprünglichen CA passen. Bei abgelaufener CA oder früheren selbstsignierten Zertifikaten einen neuen Satz in getrennten Verzeichnissen erzeugen und das Vertrauen der Clients aktualisieren.
- Nach dem Austausch betroffene Container mit derselben Compose-Variante neu erstellen (`up -d --force-recreate`), bei PostgreSQL beide Compose-Dateien angeben. Native Dienste entsprechend ihrer Anleitung neu laden. Die Verbindung mit CA- und Namensprüfung erneut testen. Die Erzeugung allein aktiviert TLS nicht.

Die folgenden Abschnitte beschreiben den alternativen manuellen Ablauf mit passwortgeschütztem CA-Schlüssel.

## Voraussetzungen und Arbeitsverzeichnis

OpenSSL mit Unterstützung für `req -addext` muss installiert sein. Die einzeiligen OpenSSL-Befehle funktionieren in einer POSIX-Shell und in PowerShell. Die Inhalte der `.cnf`-Dateien werden als Textdateien im selben Arbeitsverzeichnis gespeichert.

Ein separates, zugriffsgeschütztes Arbeitsverzeichnis außerhalb des Repositorys verwenden. Die CA-Schlüsseldatei bleibt dort und wird weder in Container gemountet noch auf Datenbankserver kopiert. `ca.key` ist passwortgeschützt; die Server- und Client-Schlüssel sind für den Dienstbetrieb unverschlüsselt und benötigen restriktive Dateirechte beziehungsweise Windows-ACLs.

## 1. CA erstellen

```sh
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:secp384r1 -aes-256-cbc -out ca.key
openssl req -x509 -new -key ca.key -sha384 -days 1825 -out ca.crt -subj "/CN=Database Example CA" -addext "basicConstraints=critical,CA:TRUE,pathlen:0" -addext "keyUsage=critical,keyCertSign,cRLSign"
```

Die Passphrase der CA wird interaktiv abgefragt. Ergebnis: `ca.key` und `ca.crt`.

## 2. Serverzertifikat erstellen

Die Datei `server-ext.cnf` mit folgendem Inhalt speichern. Die SAN-Einträge müssen die tatsächlich verwendeten DNS-Namen und IP-Adressen abdecken; `db-server`, `localhost` und `127.0.0.1` sind Beispielwerte.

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

Ergebnis: `server.key` und `server.crt`. Der Client muss dem CA-Zertifikat vertrauen und den verwendeten Servernamen prüfen.

## 3. Clientzertifikat erstellen, falls benötigt

Die MongoDB-Vorlagen in diesem Repository verlangen bei unveränderter TLS-Konfiguration auch ein Clientzertifikat. Bei den anderen DBMS hängt dessen Verwendung von der gewählten Authentifizierung ab.

Die Datei `client-ext.cnf` speichern:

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

Ergebnis: `client.key` und `client.crt`. Der Beispiel-CN `db-client` ist keine automatisch angelegte Datenbankrolle. Zertifikatsprüfung und Datenbankanmeldung sind getrennt zu konfigurieren.

## 4. Zertifikate prüfen

```sh
openssl verify -CAfile ca.crt -purpose sslserver -verify_hostname localhost server.crt
openssl verify -CAfile ca.crt -purpose sslclient client.crt
openssl x509 -in server.crt -noout -text
openssl x509 -in client.crt -noout -text
```

Bei Verbindungen über einen anderen DNS-Namen `localhost` im Prüfbefehl durch diesen Namen ersetzen. Für eine IP-Adresse `-verify_ip` statt `-verify_hostname` verwenden. Die Ausgaben müssen die erwarteten SAN-Einträge sowie `serverAuth` beziehungsweise `clientAuth` zeigen.

## 5. Dateien für das jeweilige DBMS bereitstellen

| DBMS | Benötigtes Format | Einbindung |
|------|-------------------|------------|
| MariaDB und MySQL | CA, Serverzertifikat und Serverschlüssel als getrennte PEM-Dateien | Unter den in `ssl-ca`, `ssl-cert` und `ssl-key` genannten Namen bereitstellen; Container-Mount und Leserechte prüfen |
| PostgreSQL | `ca.crt`, `server.crt`, `server.key` | Nach der jeweiligen TLS-Anleitung einbinden |
| MongoDB | CA separat; Serverschlüssel und Serverzertifikat gemeinsam in einer PEM-Datei; ebenso Client-PEM | Dateinamen und Zielpfade stehen in den Linux-/Windows-Anleitungen |
| Redis Enterprise | Zertifikate nach dem Verwaltungsmodell von Redis Enterprise | Über die dokumentierten Verwaltungswerkzeuge einbinden |
| Weaviate mit Traefik | Zertifikat und Schlüssel für die Proxy-Domainnamen | Nach der [Traefik-Anleitung](../configs/Weaviate/Version_1.34/reverse-proxy-traefik/README-de.md) bereitstellen |

Für MongoDB werden die Dateien in dieser Reihenfolge kombiniert:

POSIX-Shell:

```sh
cat server.key server.crt > server.pem
cat client.key client.crt > client.pem
```

PowerShell über `cmd.exe`:

```powershell
cmd /c copy /b server.key+server.crt server.pem
cmd /c copy /b client.key+client.crt client.pem
```

Nur die benötigten Zertifikate und Schlüssel in die Zielverzeichnisse kopieren. Dateinamen gegebenenfalls an die Konfiguration anpassen; die CA-Schlüsseldatei `ca.key` wird nicht benötigt. Danach TLS im DBMS aktivieren und eine echte Client-Verbindung mit CA- und Namensprüfung testen.

## Referenzen

- [OpenSSL: req und X.509-Erweiterungen](https://docs.openssl.org/3.0/man1/openssl-req/)
- [OpenSSL: Zertifikatsprüfung](https://docs.openssl.org/3.0/man1/openssl-verification-options/)
- [MongoDB: TLS-Konfiguration](https://www.mongodb.com/docs/manual/tutorial/configure-ssl/)
- [PostgreSQL 18: TLS](https://www.postgresql.org/docs/18/ssl-tcp.html)
