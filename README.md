# Secure database configurations

[Passwords, API keys, backup and recovery](docs/Operations.md)

[Deutsch](README-de.md)

This repository contains configuration templates and operating instructions for MariaDB, MongoDB, MySQL, PostgreSQL, Redis Enterprise, and Weaviate. It provides a starting point for hardening your database environments. Each setup guide explains the measures already implemented and the preparation still required.

- [Getting started](#getting-started)
- [BSI alignment](#bsi-alignment)
- [Available databases and operating models](#available-databases-and-operating-models)
- [Documentation structure](#documentation-structure)
- [Security objectives and operational tasks](#security-objectives-and-operational-tasks)
- [TLS and certificates](#tls-and-certificates)

## Getting started

1. Select a DBMS and its guide from the table below.
2. Read the entire platform-specific README. It lists prerequisites, files, working directory, and startup sequence.
3. Adapt the configuration, credentials, network exposure, and storage paths to your environment. For new Compose setups, [generate credentials](docs/Operations.md#set-up-credentials) or create a new `.env` manually from the template in the specified directory.
4. Prepare certificates and required directories before startup where the guide requires them.
5. After startup, check the effective configuration, authentication, TLS, and logging; test backup and restore.

The guides are intended for administrators and developers familiar with the respective DBMS. Docker Compose is required only for the container setups explicitly listed below.

| Use case | What should you take from the repository? |
|----------|-------------------------------------------|
| Harden an existing installation | Compare the parameter reference and configuration file for your DBMS version and platform with the active configuration. Adapt paths, memory settings, accounts, and network exposure. |
| Set up a Compose example | Use the complete platform/variant directory, including configuration, Compose files, `.env.example`, and referenced helper files. The Compose file alone is insufficient because mounts use relative paths. |
| Set up a native installation | Use the native guide and its listed configuration/init files; Redis Enterprise is configured through its management tools. |

## BSI alignment

**BSI alignment applies to every database template in this repository: MariaDB, MongoDB, MySQL, PostgreSQL, Redis Enterprise, and Weaviate.** The [shared configuration overview](configs/README.md#bsi-alignment) contains the BSI references, common checklist, and implementation for each DBMS. Database-specific additions provide details within this shared framework.

## Available databases and operating models

Versions identify template baselines and applicable releases. Each database README states platform verification and the current image default; further versions are not automatically approved.

| Database | Configuration version | Included operating models | Start here |
|----------|-----------------------|---------------------------|------------|
| MariaDB | Linux 11.8.3; Windows 11.8 | Linux with Docker Compose; native Windows installation | [MariaDB](configs/MariaDB/README.md) |
| MongoDB | Linux 8.3.11; Windows 8.0 | Linux with Docker Compose; native Windows installation | [MongoDB](configs/MongoDB/README.md) |
| MySQL Community Server | 8.4.6; Compose also 8.4.13 | Linux with Docker Compose; native Windows installation | [MySQL](configs/MySQL/README.md) |
| PostgreSQL | 18.6; Compose also 18.7 | Linux with Docker Compose; native Windows installation | [PostgreSQL](configs/PostgreSQL/README.md) |
| Redis Enterprise | 8.0.x | Native Linux cluster installation | [Redis Enterprise](configs/Redis/README.md) |
| Weaviate | 1.34.0 | Docker Compose; additional standalone variant with Traefik | [Weaviate](configs/Weaviate/README.md) |

## Documentation structure

```text
README.md                     Project overview and entry point
configs/
├── README.md                 Shared BSI alignment and database overview
└── <DBMS>/
    ├── README.md             Versions and links to included setups
    └── Version_*/            DBMS-specific files and instructions
```

MariaDB, MongoDB, MySQL, and PostgreSQL have separate `Linux/` and `Windows/` directories below the version folder. Redis contains a Linux guide for Redis Enterprise. Weaviate keeps its Compose files directly in the version folder, with the Traefik variant in `reverse-proxy-traefik/`.

Each German guide has an English counterpart without `-de` in its filename. Filenames and directory layouts vary by DBMS; the respective README links to the available files.

Version-dependent configuration or setup changes receive a new version folder. When a template remains unchanged, its database README lists applicable versions and those actually tested. The [shared version and configuration-folder policy](configs/README.md#versions-and-configuration-folders) defines this mapping.

## Security objectives and operational tasks

Shared objectives include encrypted connections, restricted network access, separate administration and application accounts, least privilege, useful logs, and recoverable backups. The implementation differs between templates.

Set unique credentials before use. Set up patch management, host and file protection, monitoring, backup retention and encryption, and regular restore tests for your environment. A persistent Docker volume or enabled replication does not replace a backup.

## TLS and certificates

For local tests use the [shared certificate generation workflow](docs/TLS.md#generate-local-certificates) with Python 3 and OpenSSL 3. When copying a template separately include [generate-local-tls.py](scripts/generate-local-tls.py) in its scripts directory.

The separate [TLS guide](docs/TLS.md) explains how to create and verify CA, server, and client certificates with OpenSSL. Each DBMS guide explains file formats, paths, integration, and client connections. Creating a certificate alone does not enable TLS.

## Testing templates and reporting security issues

With Python 3, OpenSSL 3, curl and Docker Compose, run e.g. `python3 validation/compose.py postgres` from the repository. Choices are `mysql`, `mariadb`, `mongodb`, `postgres`, `weaviate` and `proxy`. Tests create separate Compose projects with temporary credentials and remove their volumes afterwards. The [workflow](.github/workflows/validate.yml) also checks line endings, certificate generation and file permissions on Windows. For the Windows regression test, CI downloads the MongoDB 8.0.13 ZIP, checks its SHA-256 digest and launches a temporary instance on loopback for an mTLS handshake.

These checks do not replace deployment validation or constitute BSI certification. [Report security issues privately](SECURITY.md).
