# Sichere Datenbankkonfigurationen

[Passwörter, API-Keys, Backup und Wiederherstellung](docs/Operations-de.md)

[English](README.md)

Dieses Repository enthält Konfigurationsvorlagen und Betriebsanleitungen für MariaDB, MongoDB, MySQL, PostgreSQL, Redis Enterprise und Weaviate. Es dient als Ausgangspunkt für die Härtung eigener Datenbankumgebungen. Welche Maßnahmen eine Vorlage bereits umsetzt und welche Vorbereitung nötig ist, steht in der jeweiligen Anleitung.

- [Einstieg](#einstieg)
- [BSI-Alignment](#bsi-alignment)
- [Verfügbare Datenbanken und Betriebsmodelle](#verfügbare-datenbanken-und-betriebsmodelle)
- [Aufbau der Dokumentation](#aufbau-der-dokumentation)
- [Sicherheitsziele und Betriebsaufgaben](#sicherheitsziele-und-betriebsaufgaben)
- [TLS und Zertifikate](#tls-und-zertifikate)

## Einstieg

1. In der folgenden Tabelle ein DBMS und dessen Anleitung auswählen.
2. Die plattformspezifische README vollständig lesen. Sie nennt Voraussetzungen, Dateien, Arbeitsverzeichnis und Startfolge.
3. Konfiguration, Zugangsdaten, Netzfreigaben und Speicherpfade an die Zielumgebung anpassen. Für neue Compose-Setups im angegebenen Verzeichnis die [Zugangsdaten erzeugen](docs/Operations-de.md#zugangsdaten-einrichten) oder eine neue `.env` manuell aus der Vorlage erstellen.
4. Zertifikate und benötigte Verzeichnisse vor dem Start bereitstellen, soweit die Anleitung dies verlangt.
5. Nach dem Start die wirksame Konfiguration, Anmeldung, TLS und Protokollierung prüfen sowie Backup und Wiederherstellung testen.

Die Anleitungen richten sich an Administrator:innen und Entwickler:innen mit Kenntnissen des jeweiligen DBMS. Docker Compose wird nur für die ausdrücklich genannten Container-Setups benötigt.

| Einsatz | Was aus dem Repository übernehmen? |
|--------|------------------------------------|
| Bestehende Installation härten | Die zur DBMS-Version und Plattform passende Parameterreferenz und Konfigurationsdatei mit der aktiven Konfiguration abgleichen. Pfade, Speicherwerte, Konten und Netzfreigaben anpassen. |
| Compose-Beispiel aufbauen | Den vollständigen Plattform-/Variantenordner mit Konfiguration, Compose-Dateien, `.env.example` und referenzierten Hilfsdateien verwenden. Die Compose-Datei allein reicht wegen relativer Mount-Pfade nicht aus. |
| Native Installation einrichten | Die native Anleitung und die dort genannten Konfigurations-/Init-Dateien verwenden; Redis Enterprise wird über seine Verwaltungswerkzeuge eingerichtet. |

## BSI-Alignment

**Das BSI-Alignment gilt für alle Datenbankvorlagen dieses Repositories: MariaDB, MongoDB, MySQL, PostgreSQL, Redis Enterprise und Weaviate.** Die [gemeinsame Konfigurationsübersicht](configs/README-de.md#bsi-alignment) enthält die BSI-Referenzen, die gemeinsame Checkliste und die Umsetzung je DBMS. Datenbankspezifische Ergänzungen konkretisieren diesen gemeinsamen Rahmen.

## Verfügbare Datenbanken und Betriebsmodelle

Die Versionsangaben nennen Vorlagenbasis und zugeordnete Versionen. Der Plattform-Prüfstand und der aktuelle Image-Standard stehen in der jeweiligen Datenbank-README; daraus folgt keine Freigabe weiterer Versionen.

| Datenbank | Konfigurationsstand | Enthaltene Betriebsmodelle | Einstieg |
|-----------|---------------------|---------------------------|----------|
| MariaDB | Linux 11.8.3; Windows 11.8 | Linux mit Docker Compose; native Windows-Installation | [MariaDB](configs/MariaDB/README-de.md) |
| MongoDB | Linux 8.3.11; Windows 8.0 | Linux mit Docker Compose; native Windows-Installation | [MongoDB](configs/MongoDB/README-de.md) |
| MySQL Community Server | 8.4.6; Compose auch 8.4.13 | Linux mit Docker Compose; native Windows-Installation | [MySQL](configs/MySQL/README-de.md) |
| PostgreSQL | 18.6; Compose auch 18.7 | Linux mit Docker Compose; native Windows-Installation | [PostgreSQL](configs/PostgreSQL/README-de.md) |
| Redis Enterprise | 8.0.x | Native Linux-Installation als Cluster | [Redis Enterprise](configs/Redis/README-de.md) |
| Weaviate | 1.34.0 | Docker Compose; zusätzlich eigenständige Variante mit Traefik | [Weaviate](configs/Weaviate/README-de.md) |

## Aufbau der Dokumentation

```text
README-de.md                  Projektüberblick und Einstieg
configs/
├── README-de.md              Gemeinsames BSI-Alignment und Datenbankübersicht
└── <DBMS>/
    ├── README-de.md          Versionen und Links zu den enthaltenen Setups
    └── Version_*/            DBMS-spezifische Dateien und Anleitungen
```

MariaDB, MongoDB, MySQL und PostgreSQL haben unterhalb der Version getrennte Ordner für `Linux/` und `Windows/`. Redis enthält eine Linux-Anleitung für Redis Enterprise. Bei Weaviate liegen die Compose-Dateien direkt im Versionsordner; die Traefik-Variante liegt in `reverse-proxy-traefik/`.

Jede deutsche Anleitung hat eine englische Fassung ohne `-de` im Dateinamen. Die Dateinamen und Verzeichnisstrukturen unterscheiden sich je DBMS; die jeweilige README verlinkt die vorhandenen Dateien.

Bei versionsabhängigen Änderungen an Konfiguration oder Einrichtung wird ein neuer Versionsordner angelegt. Bleibt die Vorlage gleich, nennt die Datenbank-README die zugeordneten und tatsächlich geprüften Versionen. Die [gemeinsame Regel für Versionen und Konfigurationsordner](configs/README-de.md#versionen-und-konfigurationsordner) beschreibt die Zuordnung.

## Sicherheitsziele und Betriebsaufgaben

Gemeinsame Ziele sind verschlüsselte Verbindungen, begrenzte Netzwerkzugriffe, getrennte Administrations- und Anwendungskonten, minimale Rechte, nachvollziehbare Protokolle und wiederherstellbare Backups. Der Umsetzungsstand unterscheidet sich zwischen den Vorlagen.

Zugangsdaten für jedes Konto separat festlegen. Patch-Management, Schutz von Host und Dateien, Überwachung, Aufbewahrung und Verschlüsselung von Backups sowie regelmäßige Restore-Tests müssen für die eigene Umgebung eingerichtet werden. Ein persistentes Docker-Volume oder aktivierte Replikation ersetzt kein Backup.

## TLS und Zertifikate

Für lokale Tests stehen [einheitliche Startskripte zur Zertifikatserzeugung](docs/TLS-de.md#lokale-zertifikate-erzeugen) mit Python 3 und OpenSSL 3 bereit. Wer einen Vorlagenordner separat kopiert, benötigt zusätzlich [generate-local-tls.py](scripts/generate-local-tls.py) im jeweiligen Skriptordner.

Die separate [TLS-Anleitung](docs/TLS-de.md) beschreibt die Erstellung und Prüfung von CA-, Server- und Client-Zertifikaten mit OpenSSL. Die jeweilige DBMS-Anleitung erklärt Dateiformat, Pfade, Einbindung und Client-Verbindung. Ein erzeugtes Zertifikat allein aktiviert TLS noch nicht.

## Vorlagen prüfen und Sicherheitsprobleme melden

Im Repository mit Python 3, OpenSSL 3, curl und Docker Compose beispielsweise `python3 validation/compose.py postgres` ausführen. Varianten sind `mysql`, `mariadb`, `mongodb`, `postgres`, `weaviate` und `proxy`. Die Tests erstellen eigene Compose-Projekte mit temporären Zugangsdaten und löschen anschließend deren Volumes. Der [Workflow](.github/workflows/validate.yml) prüft unter Windows zusätzlich Zeilenenden, Zertifikatserzeugung und Dateirechte. Für den Windows-Regressionstest lädt die CI MongoDB 8.0.13 als ZIP, prüft die SHA-256-Prüfsumme und startet eine temporäre Instanz auf Loopback für den mTLS-Test.

Die Prüfungen ersetzen keine Abnahme der Zielumgebung oder BSI-Zertifizierung. [Sicherheitsprobleme vertraulich melden](SECURITY.md).
