# Redis Enterprise – Linux (3-Node Cluster)

[Passwords, API keys, backup and recovery](../../../../docs/Operations.md)

[Deutsch](README-de.md) · [Database overview](../../README.md) · [BSI alignment](../../../README.md#bsi-alignment)

This guide describes a native Redis Enterprise installation on three Linux nodes. It contains no Compose file or single `redis.conf` to apply. Select the package version, supported OS, license, DNS, and network rules in advance. Databases and placement diagrams are examples, not an automatically created topology.

- [Installation and Cluster Setup](#installation-and-cluster-setup)
- [Cluster Architecture](#cluster-architecture)
  - [Infrastructure & Nodes](#infrastructure--nodes)
  - [Databases](#databases)
- [Secure Database Configuration](#secure-database-configuration)
  - [TLS & Encryption](#tls--encryption)
  - [Network & Ports](#network--ports)
  - [User Management](#user-management)
  - [Logging](#logging)
  - [Persistence, Backups, and Restore](#persistence-backups-and-restore)
  - [High Availability (HA)](#high-availability-ha)
  - [Summary of Secure Configuration](#summary-of-secure-configuration)
- [Management & CLI Commands](#management--cli-commands)
  - [Checking Cluster Status](#checking-cluster-status)
  - [Display Extended Overall Cluster Status](#display-extended-overall-cluster-status)
  - [Detailed Cluster Tuning Parameters](#detailed-cluster-tuning-parameters)
  - [Retrieve Node Overview](#retrieve-node-overview)
  - [Perform Cluster Validation](#perform-cluster-validation)
  - [Display Database Information](#display-database-information)
- [References](#references)

## Installation and Cluster Setup

**Installation:**

1. Select a Redis Enterprise package matching the 8.0.x configuration baseline from the [vendor downloads](https://redis.io/downloads/) and check platform requirements.
2. Extract the file using `tar -xvf [filename].tar`
3. Start the installation with `sudo ./install.sh` and follow the instructions
4. After successful installation, the Management UI should be accessible via `https://<node-hostname>:8443`

**Cluster Setup:**

1. Access the Management UI
2. Select "Create new cluster"
3. Create admin credentials
4. Provide the license and FQDN
5. Configure storage and networking
6. Click "Create cluster" to initialize the cluster

> [!TIP]
> **HA Foundation:** Before creating production databases, distribute the three nodes across **three separate racks or Availability Zones**. Then activate Rack-Zone Awareness. This allows primary and replica shards to be placed across separate fault domains.

**Further Steps:**

- Add nodes to the cluster
- Create databases
- For additional configurations, see [📑 Secure Database Configuration](#secure-database-configuration)

---

## Cluster Architecture

Example cluster setup with 3 nodes and 3 databases.

**3-Node Redis Enterprise Cluster** (Version `8.0.10`)

### Infrastructure & Nodes

```mermaid
flowchart
    A --> B
    A --> C
    A --> D
    A["🗄️ Cluster"]
    B["🔴 Node 1"]
    C["⚪ Node 2"]
    D["⚪ Node 3"]
```

### Databases

1. `db:1` (`testdb`)
2. `db:2` (`rdi-database`)
3. `db:3` (`load-test`)

**Distribution of Databases Across Nodes:**

Redis Enterprise automatically schedules and distributes shards based on database, resource, and placement policies. Explicitly enable replication and Rack-Zone Awareness for production databases, then verify the resulting shard placement. The TLS labels in the diagram assume data internode encryption is enabled. RDI stands for Redis Data Integration; the illustrated integration is not configured by this guide.

```mermaid
flowchart TB
    subgraph NODE1 ["🖥️ Node 1"]
        direction TB
        S1["🔴 Primary<br>📦 db:1 (testdb)"]
    end

    subgraph DB-Server ["🖥️ DB-Server"]
        direction TB
        S3["Source Database"]
    end

    subgraph NODE2 ["🖥️ Node 2"]
        direction TB
        S2["⚪ Replica<br>📦 db:1 (testdb)"]
        S4["🔴 Primary<br>📦 db:2 (rdi-database)"]
        S6["🔴 Primary<br>📦 db:3 (load-test)"]
    end

    subgraph NODE3 ["🖥️ Node 3"]
        direction TB
        S5["⚪ Replica<br>📦 db:2 (rdi-database)"]
        S7["⚪ Replica<br>📦 db:3 (load-test)"]
    end

    %% Replication relationships (Primary to Replica)
    S1 -. "Replication (TLS)" .-> S2
    S3 -. "RDI Data Integration" .-> S4
    S4 -. "Replication (TLS)" .-> S5
    S6 -. "Replication (TLS)" .-> S7

    %% Styling for better readability in document
    classDef primary fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#000;
    classDef replica fill:#f1faee,stroke:#1d3557,stroke-width:1px,color:#000;
    classDef nodeBox fill:#f8f9fa,stroke:#333,stroke-width:2px,font-weight:bold;

    class S1,S4,S6 primary;
    class S2,S5,S7 replica;
    class NODE1,NODE2,NODE3 nodeBox;
```

---

## Secure Database Configuration

Redis Enterprise manages its own configuration. Depending on the installation, installation files, runtime data, configuration, and documentation reside in directories including:

- `/opt/redislabs`
- `/var/opt/redislabs`
- `/etc/opt/redislabs`
- `/usr/share/doc/redislabs`

> [!NOTE]
> Unlike Redis Open Source, Redis Enterprise does not use a manually maintained central `redis.conf`. Do not edit generated configuration files directly; use the Management UI, `rladmin`, or REST API.

Generally, the configuration is structured hierarchically:

1. **Cluster Level:** Global parameters and cluster state.
2. **Database Level:** Each database has its own settings and a client endpoint. Proxies route client commands to the appropriate shards.

Using the Web UI for configuration is recommended.

---

### TLS & Encryption

Limit the [REST management API](https://redis.io/docs/latest/operate/rs/networking/port-configurations/) on TCP 9443 to the management network and block plaintext management access. Replace default Cluster Manager and database proxy certificates separately using [certificate management](https://redis.io/docs/latest/operate/rs/8.0/security/certificates/updating-certificates/). For mTLS configure a trusted client CA and test with and without a valid client certificate.

Review client compatibility, installed version, maintenance window and rollback plan before changes. The first two commands set cluster-wide [minimum TLS versions](https://redis.io/docs/latest/operate/rs/8.0/security/encryption/tls/tls-protocols/). Supply the correct database ID for [internode encryption](https://redis.io/docs/latest/operate/rs/8.0/security/encryption/internode-encryption/).

```text
rladmin cluster config min_control_TLS_version 1.2
rladmin cluster config min_data_TLS_version 1.2
rladmin tune db <database_id> data_internode_encryption enabled
```

Encrypt data, persistence and backup volumes separately, for example with host LUKS. Keep keys off those volumes. Enable [audit events](https://redis.io/docs/latest/operate/rs/8.0/security/audit-events/) as supported by build and license. Verify a test login at the log destination.

[Local TLS generator](../../../../docs/TLS.md#generate-local-certificates) for testing with Python 3.8 or later and OpenSSL 3. From `Linux/`, replace the example name with the DNS name of the database endpoint.

```bash
./scripts/generate-local-tls.sh --host cache.example.test
```

For a test cluster provision `ssl/server.crt` and `ssl/server.key` as the proxy certificate using [certificate management](https://redis.io/docs/latest/operate/rs/security/certificates/). Clients receive `ssl/ca.crt`. The generator leaves the cluster and internal certificates unchanged.

Enable TLS for client connections. The "Between databases" option covers connections to other clusters for Replica Of or Active-Active synchronization; shard replication encryption within the same cluster is configured separately.

#### Implementation in Management UI

1. Select "Databases"
2. Choose the database
3. Select "Security"
4. Expand "TLS - Transport Layer Security for secure connections"
5. Enable TLS and select "Clients and databases + Between databases"

For data communication within the cluster, also enable **Internode Encryption** per database (`data_internode_encryption`). It protects shard replication and proxy-to-shard connections between nodes, among other traffic. Existing control-plane encryption does not replace this setting.

#### Verifying Configuration with `rladmin`

1. Execute the command `rladmin status extra all`
2. Under "ENDPOINTS", check the "SSL" column for the respective database

The endpoint display does not establish that internode encryption is enabled. Check both settings separately and test a client connection with CA and hostname verification.

---

### Network & Ports

The table shows selected endpoints, not a complete firewall allowlist. Check additional cluster, replication, and administration ports against the [vendor port list](https://redis.io/docs/latest/operate/rs/networking/port-configurations/) for the selected version. Restrict every rule to required sources and destinations:

**WebUI Port:**

| Parameter | Port Number | Service | Allowed Sources/Destinations |
| --- | --- | --- | --- |
| `cm_port` | `8443` | Management UI | Admin IPs only |

**Database Ports (Examples):**

| Port Number | Service | Allowed Sources/Destinations |
| --- | --- | --- |
| `12000` | `testdb` Proxy | Application servers only |
| `12001` | `rdi-database` Proxy | RDI workers / target systems only |

---

### User Management

Use role-based access control following the principle of least privilege. **RBAC** means Role-Based Access Control and names the authorization model. **Redis ACLs** (Access Control Lists) define allowed commands, keys, and channels. A role associates these rules with accessible databases; users receive roles. Assign cluster management privileges separately from database access privileges.

#### Implementing Role-Based Access Control

Creating Roles and Users:

1. Create Redis ACLs with the required access rules.
2. Create roles and associate Redis ACLs with the appropriate databases. Set **Management role: None** for application-only accounts.
3. Create users and assign the required roles.
4. Test access using those users.
5. Then disable the database's `default` user unless compatibility with clients predating Redis 6 is required.

#### Implementation in Management UI

Create ACLs and Users:

1. Select "Access Control"
2. Under "Roles" → "Data ACLs", create Redis ACLs; under "Roles", create roles with the required database/ACL associations
3. Select "Users", create users, and assign roles

Enable access exclusively through ACL users:

1. Select "Databases"
2. Choose the database
3. Select "Security"
4. Click "Edit"
5. Under "Access Control", select "Using ACL only" and choose the required roles and Redis ACLs. These roles must already be assigned to users.

---

### Logging

#### Cluster Logging

Cluster and management events are recorded in the relevant event logs. Check the required action coverage and detail against the chosen version and audit configuration; this guide does not assume a complete log of all database commands.

##### Viewing Logs in Management UI

1. Go to "Cluster" on the home page
2. Select "Logs" to view the chronological list of cluster events

##### Retrieving Logs via CLI

Logs are located by default in `/var/opt/redislabs/log`. The key files are:

* `event_log.log`: Central cluster and management events.
* `redis/`: Redis shard runtime logs; inspect actual filenames and IDs on each node.

#### Database Logging

##### Slow Log

Monitoring commands with long execution times at the shard level.

It is recommended to adapt the following parameters to your environment:

| Parameter | Meaning | Recommendation |
| --- | --- | --- |
| `slowlog-log-slower-than` | Threshold above which commands are logged | `10000` µs (10 ms, system-dependent) |
| `slowlog-max-len` | Maximum number of logged entries | `128` (system-dependent) |

#### Log Centralization (SIEM/Syslog)

Forward the required cluster and audit events to a central log management or SIEM system. Configure a supported forwarding mechanism or log agent and protect transmission with TLS. Verify event coverage and transport encryption separately.

---

### Persistence, Backups, and Restore

Persistence and periodic backups are distinct protection mechanisms:

- **Persistence** (Append-Only File/AOF or RDB snapshots) enables recovery from data stored on disk.
- **Periodic Backups** enable recovery after more severe errors or data corruption.

For every production database, define and document the backup target, retention policy, access/encryption protection, and schedule regular restore tests.

##### Setting Up Backups in Management UI

1. Select "Databases" on the home page
2. Go to "Configuration"
3. Expand the "Durability" section
4. Click "+Add backup path" to set the destination path
5. Define the backup interval

---

### High Availability (HA)

Redis Enterprise High Availability is based on an automated primary-replica shard architecture.
Explicitly check and enable replication and replica HA for each database. With replication enabled, a replica can be promoted after a primary failure. "Replica high availability" additionally helps recreate lost replicas after a node failure.

#### Checking/Enabling High Availability

1. Select "Databases" on the home page
2. Go to "Configuration"
3. Expand the "High Availability" section
4. Enable "Replication"
5. Enable "Replica high availability"

---

### Summary of Secure Configuration

* **Enable Transport Encryption (TLS):** TLS should be enabled for all databases, as otherwise unencrypted data could be read in plain text on the internal network.
* **Apply Restrictive Firewall Rules:** Critical management ports (e.g. `8443`) should only be opened for admin IP addresses. As a general rule, firewall rules should be used to monitor access to the various ports on the nodes.
* **Implement Role-Based Access Control (RBAC):** Restrict database access to required commands, keys, and channels through roles and Redis ACLs; assign cluster management privileges separately.
* **Set Up Log Centralization via Syslog:** Forward all cluster and audit events to a central SIEM system.
* **Configure Backups:** Ensure cyclic backups to external storage for every database.
* **Enable High Availability:** Enable replication for all production databases and verify fault tolerance, including placement and available resources.
* **Avoid Manual File Edits:** Manage configurations dynamically via WebUI, `rladmin`, or REST API rather than editing configuration files directly.
* **Internode Encryption:** Encrypt data communication between nodes in addition to configuring client TLS.

---

## Management & CLI Commands

### Checking Cluster Status

```bash
rladmin status
```

### Display Extended Overall Cluster Status

Shows additional status and topology information; it is not a complete measurement of replication lag or migration progress:

```bash
rladmin status extra all
```

### Detailed Cluster Tuning Parameters

```bash
rladmin info cluster
```

### Retrieve Node Overview

```bash
rladmin info node
```

### Perform Cluster Validation

Redis Enterprise’s built-in validation tools can be used to check the status of the cluster:

```bash
rladmin status issues_only
rladmin verify rack_aware
rlcheck
```

### Display Database Information

To establish an encrypted connection using specific ACL users and query database info:

```bash
redis-cli \
  -h <FQDN> \
  -p <PORT> \
  --tls \
  --cacert /path/to/trusted-ca.pem \
  --user <USER> \
  --askpass
```

The CLI example demonstrates TLS with CA validation, but does not establish hostname verification: upstream `redis-cli` 8.0 verifies the certificate chain; `--sni` alone does not add hostname checks. Check the actual client in use and use a client with both CA **and** hostname verification enabled for production connections.

Alternatively, you can supply the password via the `REDISCLI_AUTH` environment variable.

Replace hostname, port, CA path, and ACL user with actual values. The user needs appropriate read permissions for `INFO` and `SLOWLOG`. After establishing a connection:

```redis
INFO
SLOWLOG LEN
```

---

## References

- [Redis 8.0: CLI client TLS implementation](https://github.com/redis/redis/blob/8.0.0/src/cli_common.c#L36-L89)
- [Redis: rladmin status](https://redis.io/docs/latest/operate/rs/references/cli-utilities/rladmin/status/)
- [Redis: rladmin info](https://redis.io/docs/latest/operate/rs/references/cli-utilities/rladmin/info/)
- [Redis: Replica HA](https://redis.io/docs/latest/operate/rs/databases/configure/replica-ha/)
- [Redis 8.0: Roles and Redis ACLs](https://redis.io/docs/latest/operate/rs/8.0/security/access-control/create-db-roles/)
- [Redis 8.0: Manage default user](https://redis.io/docs/latest/operate/rs/8.0/security/access-control/manage-users/default-user/)
- [Redis: Enable TLS](https://redis.io/docs/latest/operate/rs/security/encryption/tls/enable-tls/)
- [Redis 8.0: Internode encryption](https://redis.io/docs/latest/operate/rs/8.0/security/encryption/internode-encryption/)
