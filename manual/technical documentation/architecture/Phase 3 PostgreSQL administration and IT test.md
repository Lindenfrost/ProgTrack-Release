<!-- Part of: ProgTrack 0.3.0. Required ProgTrack version: 0.3.0 or newer. -->
# Phase 3 PostgreSQL administration and IT test

ProgTrack supports two backend profiles:

- **Tiny/Standalone SQLite** for one local workstation, tests, demos, and
  disposable example data;
- **Shared PostgreSQL** for concurrent networked use from clients on the same
  internal LAN as the server or through an explicitly approved, institution-
  managed VPN. Other VPNs and subnets are outside this deployment boundary.

The Shared PostgreSQL profile is configured only by a Lord. The backend dialog
supports password authentication, server TLS, and optional mutual TLS. `verify-
ca` and `verify-full` require a readable CA bundle; a client certificate and
matching private key are required together. Private-key passphrases are stored
in the operating-system credential store and never in profile JSON, logs, seed
data, or exports.

## Server database administration

After a successful secure connection, the Lord can enumerate authorized
databases, see their availability and ProgTrack schema compatibility, create a
new database, select the active database for the next clean restart, archive or
unarchive a database, create a complete backup, restore a verified backup, and
delete a database only after a verified backup and typed-name confirmation.

All actions are audited. A failed operation leaves the previously active target
unchanged. Other roles cannot use these controls.

## Application-schema ownership and migration privileges

The example deployment separates database administration from application
table ownership: `progtrack_admin` owns the database and performs fresh,
operation-scoped backend-administrator authorization; `progtrack_app` is the
runtime identity and owns the ProgTrack tables. Do not grant
`progtrack_admin` `SELECT` on application tables, membership in the runtime
role, or broad table privileges.

When the Backend dialog creates a new database, it grants only `CREATE` on
that database's `public` schema to the configured runtime role, then initializes
the schema through a runtime connection. For an IT-precreated database that
ProgTrack must initialize or upgrade, the database owner/IT must connect to
that application database and grant the runtime role `USAGE, CREATE` on
`public`, for example:

```sql
GRANT USAGE, CREATE ON SCHEMA public TO progtrack_app;
```

This grant is on the application schema, not the cluster catalog clock in
`postgres`. Schema migration first authenticates the separately entered
backend administrator, checks owner authority and pins the target database
OID, then executes the locked DDL through `progtrack_app`, which owns the
application relations. The migration audit records the authenticated
administrator. This allows additive migrations such as Core 3→4 to alter
runtime-owned tables without granting the administrator table access or
changing table owners. A new database is not automatically migrated from
ordinary startup; use the explicit maintenance flow.

## Cluster-wide database catalog clock

The catalog clock used for server-database discovery is installed once per PostgreSQL cluster in the `postgres` maintenance database. It is cluster metadata, not part of `progtrack_test_023` or another application database. The release includes `Resources/ExampleFiles/ProgTrack_catalog_clock.sql`; the script creates `progtrack_catalog.database_revision` and its initial row, but grants no privileges. Run it as the PostgreSQL operating-system administrator from the extracted ProgTrack package root:

```bash
sudo -u postgres psql -X -v ON_ERROR_STOP=1 -d postgres \
  -f Resources/ExampleFiles/ProgTrack_catalog_clock.sql
```

For the example deployment, grant only the required maintenance-database access (replace role names if the installation differs):

```bash
sudo -u postgres psql -X -v ON_ERROR_STOP=1 -d postgres \
  -c "GRANT CONNECT ON DATABASE postgres TO progtrack_app, progtrack_admin" \
  -c "GRANT USAGE ON SCHEMA progtrack_catalog TO progtrack_app, progtrack_admin" \
  -c "GRANT SELECT ON TABLE progtrack_catalog.database_revision TO progtrack_app, progtrack_admin" \
  -c "GRANT UPDATE (revision, dirty) ON TABLE progtrack_catalog.database_revision TO progtrack_admin"

sudo -u postgres psql -X -P pager=off -d postgres \
  -c "SELECT singleton, epoch, revision, dirty FROM progtrack_catalog.database_revision;"

sudo -u postgres psql -X -P pager=off -d postgres \
  -c "SELECT role_name, has_database_privilege(role_name, 'postgres', 'CONNECT') AS can_connect, has_schema_privilege(role_name, 'progtrack_catalog', 'USAGE') AS schema_usage, has_table_privilege(role_name, 'progtrack_catalog.database_revision', 'SELECT') AS can_select, has_column_privilege(role_name, 'progtrack_catalog.database_revision', 'revision', 'UPDATE') AS can_update_revision, has_column_privilege(role_name, 'progtrack_catalog.database_revision', 'dirty', 'UPDATE') AS can_update_dirty FROM (VALUES ('progtrack_app'), ('progtrack_admin')) AS roles(role_name);"
```

After first installation, the state query should return one row with `revision = 0` and `dirty = f`. In the privilege query, the `progtrack_app` row should show `can_connect`, `schema_usage`, and `can_select` true and both `can_update_*` fields false. The `progtrack_admin` row should show all five permission fields true. Re-running the installation script does not reset an existing revision. Discovery requires the runtime role to read this row; catalog mutations require the authorized backend-administration role to read and update only `revision` and `dirty`. The script contains recovery and epoch-rotation instructions for interrupted operations and database/cluster restoration. If the clock shows `dirty = t`, stop catalog mutations: the application rejects them before side effects, and reopening the dialog or using Refresh does not clear the marker. IT must inspect and resolve the actual PostgreSQL database list, archive/ProgTrack-compatibility metadata, and affected managed-storage state before running the documented lock-protected recovery update. Never clear `dirty` as a routine retry or without reconciling possible partial effects. Do not install this table in an application database, grant database ownership, or grant broad table privileges for this purpose. If the SQL file is not present on the server, transfer it through the approved IT process and adjust the `-f` path.

## Canonical SQLite transfer

The dialog can select a local SQLite source and a PostgreSQL target. ProgTrack
exports the source through the versioned canonical interchange package, shows a
preflight/validation result, and imports only when the complete application-data
write set is empty. The package covers supported animal, measurement/event,
domain, settings, and managed-document data with checksums. It does **not**
transfer the Master Track user/account catalogue; #339 provides its separate,
explicit account-transfer operation. Existing records are never merged or
overwritten. Unexpected package members, checksum errors, or partial imports
are rejected and rolled back.

## Managed documents

In Shared PostgreSQL mode, each client stores its absolute managed-document
root and any optional storage credentials in that client's local backend
profile. Client paths may differ, but IT must configure them to reach the same
logical managed share. PostgreSQL stores document IDs, ownership links, safe
relative references, MIME type, size, and checksums; it must not store or
override a client's absolute path or storage credentials. The runtime must not
fall back to a local directory when the configured share is unavailable.
Ordinary documents remain external files. See #226 for the client-local path
and credential contract and #230 for the recoverable file/database protocol.

The complete PostgreSQL backup envelope contains a `pg_dump` archive and the
managed-document payloads with checksums. Restore verifies all payloads before
publishing them.

## First-time Shared server installation (empty database)

This procedure creates a new Shared PostgreSQL service and an empty ProgTrack
application database. It does not move or restore an existing deployment. Do
not use a `.ptbackup`, `pg_dump`, SQLite application-data transfer, or seed import
for this first installation. The separate account bootstrap below copies only
the newly created first Lord account into the empty Shared account catalogue.

### 1. Confirm the host and network plan

Use a supported Ubuntu Server release on the server. The example deployment
uses PostgreSQL 18, host address `172.16.9.77`, DNS/TLS name
`ProgTrack-server`, LAN `172.16.0.0/16`, PostgreSQL TCP `5432`, and SMB TCP
`445`. These are example/current deployment values; have IT reserve the actual
server address and DNS name before issuing certificates or configuring clients.
The SSH port currently in use is TCP `22`; confirm it with `sshd -T` before
applying firewall policy. Record approved VPN CIDRs and whether clients require
IPv6. Do not invent network ranges. Inventory all listeners before enabling a
firewall.

For Linux Mint, inspect `/etc/os-release` and its `UBUNTU_CODENAME`. Use the
PostgreSQL Apt repository only when that Ubuntu base is listed as supported by
the official repository. If it is not supported or the repository setup tool
cannot identify it reliably, stop and use an IT-approved supported Ubuntu
server release; do not substitute the Mint codename as an Ubuntu suite.

### 2. Install PostgreSQL 18 and Samba

Run in a visible server terminal as an administrator. The PostgreSQL project
currently documents the following automated Apt-repository setup for supported
Ubuntu releases:

```bash
sudo apt update
sudo apt install -y ca-certificates postgresql-common
sudo /usr/share/postgresql-common/pgdg/apt.postgresql.org.sh
sudo apt update
sudo apt install -y postgresql-18 postgresql-client-18 samba smbclient acl ufw openssl
sudo systemctl enable --now postgresql
sudo systemctl enable --now smbd
pg_lsclusters
```

Confirm an online PostgreSQL 18 cluster (normally `18/main`) before continuing.
The PGDG support list and installation instructions can change; consult the
[official PostgreSQL Ubuntu installation page](https://www.postgresql.org/download/linux/ubuntu/).
The server version must be one supported by the ProgTrack release being
installed. Do not upgrade to another PostgreSQL major version merely because it
is newer.

### 3. Create the separate PostgreSQL roles

On this new cluster, create only the two ProgTrack roles. Enter passwords at
the `\password` prompts; do not put passwords in SQL commands, shell history,
manuals, or chat. `progtrack_admin` is a database administrator for the ProgTrack
Backend operations, not a PostgreSQL superuser. `progtrack_app` is the runtime
role.

```bash
sudo -u postgres psql -X -d postgres
```

At the `psql` prompt:

```sql
CREATE ROLE progtrack_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;
\password progtrack_app
CREATE ROLE progtrack_admin LOGIN CREATEDB NOSUPERUSER NOCREATEROLE;
\password progtrack_admin
\du
\q
```

If either name already exists on a supposedly fresh cluster, stop and inspect
why before altering it. Do not grant `progtrack_admin` membership in
`progtrack_app`, superuser rights, or application-table `SELECT`. The Backend
Create database operation creates the application database owned by
`progtrack_admin`, grants the runtime role the required schema-creation right,
and initializes application tables through `progtrack_app`.

### 4. Configure PostgreSQL listening, TLS, and client authentication

Ask PostgreSQL for the active configuration paths:

```bash
sudo -u postgres psql -X -d postgres -c "SHOW config_file;" -c "SHOW hba_file;"
```

#### Create and install the PostgreSQL TLS certificate

Prefer the institution's existing certificate authority (CA). If there is no
institutional CA, IT may operate a private CA for this deployment. Create that
CA on a separate, secured IT workstation, not on the database server or a
ProgTrack client. Keep its encrypted private key offline with restricted access
and a protected backup. Never copy the CA private key to the server, clients,
ProgTrack package, or shared file store. The CA certificate is public and is
the only CA file distributed to clients.

For a private CA, on the secured IT workstation:

```bash
umask 077
mkdir -p "$HOME/progtrack-ca/private" "$HOME/progtrack-ca/certs"
openssl req -x509 -newkey rsa:4096 -sha256 -days 3650 \
  -keyout "$HOME/progtrack-ca/private/progtrack-ca.key.pem" \
  -out "$HOME/progtrack-ca/certs/progtrack-ca.crt" \
  -subj "/CN=ProgTrack internal CA" \
  -addext "basicConstraints=critical,CA:TRUE,pathlen:0" \
  -addext "keyUsage=critical,keyCertSign,cRLSign" \
  -addext "subjectKeyIdentifier=hash"
```

The example CA and server-certificate lifetimes are not policy requirements;
set them to the institution's certificate policy. OpenSSL prompts for and
encrypts the CA private key. Store its passphrase separately.

Generate the PostgreSQL server private key and certificate signing request
(CSR) on Ubuntu. The private key is created directly on the server and never
leaves it. The example paths assume the standard PostgreSQL `18/main` cluster;
replace them if `pg_lsclusters` reports a different cluster name or data layout:

```bash
sudo install -d -o postgres -g postgres -m 0700 /etc/postgresql/18/main/tls
sudo -u postgres openssl genpkey -algorithm RSA \
  -pkeyopt rsa_keygen_bits:3072 \
  -out /etc/postgresql/18/main/tls/progtrack-server.key
sudo chmod 0600 /etc/postgresql/18/main/tls/progtrack-server.key
sudo -u postgres openssl req -new \
  -key /etc/postgresql/18/main/tls/progtrack-server.key \
  -out /tmp/progtrack-server.csr \
  -subj "/CN=ProgTrack-server" \
  -addext "subjectAltName=DNS:ProgTrack-server"
sudo chmod 0644 /tmp/progtrack-server.csr
```

Send only `/tmp/progtrack-server.csr` to the CA signer through the approved IT
channel. A CSR contains the public key, not the server private key. Sign it on
the CA workstation. For a private CA, create `progtrack-server.ext` with:

```ini
[server_cert]
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:ProgTrack-server
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
```

Then issue the leaf certificate (set `-days` to the approved validity):

```bash
openssl x509 -req -in progtrack-server.csr \
  -CA "$HOME/progtrack-ca/certs/progtrack-ca.crt" \
  -CAkey "$HOME/progtrack-ca/private/progtrack-ca.key.pem" \
  -CAcreateserial -out progtrack-server.crt \
  -days 397 -sha256 -extfile progtrack-server.ext \
  -extensions server_cert
```

With an institutional CA, submit the CSR under its server-authentication
profile and ensure the issued leaf has the same `DNS:ProgTrack-server` SAN and
`serverAuth` extended key usage. If the CA uses intermediates, install the
server leaf followed by required intermediate certificates as PostgreSQL's
certificate chain; clients must trust the appropriate root CA bundle.

Transfer the signed server certificate to Ubuntu. Install it next to the key,
owned by PostgreSQL; keep the private key mode at `0600`:

```bash
sudo install -o postgres -g postgres -m 0644 \
  /tmp/progtrack-server.crt \
  /etc/postgresql/18/main/tls/progtrack-server.crt
sudo chown postgres:postgres /etc/postgresql/18/main/tls/progtrack-server.key
sudo chmod 0600 /etc/postgresql/18/main/tls/progtrack-server.key
```

In the active `postgresql.conf`, set the server address plus loopback in
`listen_addresses`, keep port `5432`, and configure:

```conf
ssl = on
ssl_cert_file = '/etc/postgresql/18/main/tls/progtrack-server.crt'
ssl_key_file = '/etc/postgresql/18/main/tls/progtrack-server.key'
```

The private key must remain readable only by the PostgreSQL service account.
`ssl_ca_file` is not needed for this CA-only server-authentication setup; it is
used when PostgreSQL verifies client certificates for mTLS. For the documented
CA-only setup, leave ProgTrack's client-certificate, client-key, and passphrase
fields empty.

Copy only the public root CA certificate (for this example,
`progtrack-ca.crt`) to each client's
`Plugins/core/backend/certificates` directory, or another approved local path,
and select that file in the Backend dialog. Never put the CA private key or
PostgreSQL server private key in a client package or client certificate folder.
The client uses SSL mode `verify-full` and TLS server name `ProgTrack-server`;
the issued server certificate SAN must match that name exactly. ProgTrack
connects to the configured Host address while verifying the separate TLS server
name.

Verify the issued certificate before enabling the client profile:

```bash
openssl x509 -in /etc/postgresql/18/main/tls/progtrack-server.crt \
  -noout -subject -issuer -dates -ext subjectAltName -ext extendedKeyUsage
openssl verify -CAfile progtrack-ca.crt \
  -verify_hostname ProgTrack-server progtrack-server.crt
```

After setting the certificate paths, validate and reload the active PostgreSQL
cluster. From a client with the CA file installed, verify the live PostgreSQL
TLS handshake:

```bash
openssl s_client -starttls postgres \
  -connect 172.16.9.77:5432 \
  -servername ProgTrack-server \
  -CAfile progtrack-ca.crt \
  -verify_hostname ProgTrack-server \
  -verify_return_error
```

Expect successful certificate verification. Renew the server certificate
before it expires, and repeat the SAN, chain, permission, and client-handshake
checks. If the CA changes, distribute and verify the replacement public CA
certificate on every client before switching the server certificate. Record
expiry and renewal responsibility with IT; do not weaken TLS verification to
work around an expired certificate.

In `pg_hba.conf`, permit only TLS connections from approved client networks to
the maintenance database for catalog discovery and to the application database
for its runtime/admin roles. Put these specific rules above any broader network
rules. For the example LAN, the entries are:

```conf
hostssl postgres           progtrack_app    172.16.0.0/16  scram-sha-256
hostssl postgres           progtrack_admin  172.16.0.0/16  scram-sha-256
hostssl progtrack_test_023 progtrack_app    172.16.0.0/16  scram-sha-256
hostssl progtrack_test_023 progtrack_admin  172.16.0.0/16  scram-sha-256
```

Replace the example network and database name if IT assigns different values.
Add separately approved VPN or IPv6 ranges only after they are confirmed. Do
not add `0.0.0.0/0`, `::/0`, or an unencrypted `host` rule. Validate the
configuration, reload PostgreSQL, and confirm TLS is active before client
configuration. The firewall is an additional boundary; it does not replace
`pg_hba.conf`.

### 5. Install the cluster catalog clock

Before using Backend database discovery or catalog operations, install the
catalog clock once in the cluster maintenance database `postgres`, and apply
the exact grants described in [Cluster-wide database catalog clock](#cluster-wide-database-catalog-clock)
above. Use the SQL script shipped at
`Resources/ExampleFiles/ProgTrack_catalog_clock.sql`. A first installation must
report `revision = 0` and `dirty = f`. Do not create the catalog table in the
ProgTrack application database.

### 6. Create the empty managed-file share for `smb_app`

Create the Unix group, non-interactive service account, and empty storage
folders. Set the SMB password interactively; the SMB password is separate from
both PostgreSQL passwords.

```bash
sudo groupadd --system progtrack
sudo useradd --system --no-create-home --home-dir /nonexistent \
  --shell /usr/sbin/nologin --gid progtrack smb_app
sudo smbpasswd -a smb_app
sudo smbpasswd -e smb_app
sudo install -d -o root -g progtrack -m 2770 /srv/progtrack-managed
sudo install -d -o root -g progtrack -m 2770 \
  /srv/progtrack-managed/documents /srv/progtrack-managed/config-assets
```

In the existing `/etc/samba/smb.conf`, configure the global settings and one
share. Do not add a second copy of either section, guest access, or a group-based
Samba authorization rule. In particular, do not add `psr-admin = smb_app` to
`/etc/samba/smbusers`.

```ini
[global]
   netbios name = PROGTRACK
   disable netbios = yes
   server smb transports = tcp
   server min protocol = SMB2_02
   ntlm auth = ntlmv2-only
   map to guest = Never
   usershare allow guests = No

[progtrack-managed]
   path = /srv/progtrack-managed
   browseable = no
   read only = no
   guest ok = no
   valid users = smb_app
   force group = progtrack
   create mask = 0660
   directory mask = 02770
```

Validate before restarting Samba:

```bash
sudo testparm -s
sudo systemctl restart smbd
sudo systemctl --no-pager --full status smbd
sudo ss -lntp | grep -E ':(139|445)\b'
smbclient //127.0.0.1/progtrack-managed -U smb_app -c 'ls'
smbclient //127.0.0.1/progtrack-managed -N -c 'ls'
```

Expected: `testparm` succeeds, authenticated access as `smb_app` works, guest
access fails, TCP `445` is listening, and TCP `139` is not. Restrict the share
with `valid users = smb_app`; `progtrack` is a filesystem group only.

### 7. Apply a default-deny inbound firewall after the inventory

Enable IPv6 filtering in `/etc/default/ufw` (`IPV6=yes`). Confirm the actual SSH
port and keep an existing administrator session open. The example below allows
the confirmed LAN only; add approved VPN ranges only after IT supplies them.
No IPv6 source range is currently approved, so do not add an IPv6 allow rule.

```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow from 172.16.0.0/16 to any port 22 proto tcp
sudo ufw allow from 172.16.0.0/16 to any port 445 proto tcp
sudo ufw allow from 172.16.0.0/16 to any port 5432 proto tcp
sudo ufw status numbered
sudo ufw show added
```

Check that no broad allow rules remain and that no rule exposes TCP `139` or
UDP `137`/`138`. Only after the rules are correct, activate UFW and verify a
second SSH connection from an approved network before closing the original
session:

```bash
sudo ufw enable
sudo ufw status verbose
```

Do not activate the firewall until the actual SSH port and all required
server-side listeners have been reviewed. Clients outside the approved LAN
remain blocked until IT adds a confirmed VPN range.

### 8. Bootstrap ProgTrack on a new client without importing application data

1. Start ProgTrack on the new client. It creates a new local SQLite database;
   create the first local Lord account. The optional example-data prompt applies
   only to this new local SQLite database. Choose **No** for an empty production
   start. No application seed is ever automatically imported into Shared
   PostgreSQL.
2. While signed in as that local Lord, open **Settings → Backend**, select
   Shared PostgreSQL, and enter the host, port, runtime user, TLS name, CA, and
   shared-storage root from the deployment configuration. Discover the server
   databases and create the new application database through the Backend
   dialog, authorizing that operation separately as `progtrack_admin`.
3. While the client is still using local SQLite, use the separate
   **Transfer local Master Track accounts to PostgreSQL** action, authorizing it
   separately as `progtrack_admin`. Select only
   the newly created Lord account. The target Shared account catalogue must be
   empty. The operation copies accounts and their assignments only; it does not
   copy animals, projects, events, settings, documents, or seed records.
4. Separately authorize **Use selected** and **Save** as `progtrack_admin`, then cleanly
   restart into Shared PostgreSQL and sign in as the transferred Lord. The new
   Shared animal list must be empty.
5. Configure every Windows client to use
   `\\172.16.9.77\progtrack-managed`. Configure every Linux client to mount
   `//172.16.9.77/progtrack-managed` at its local mount point, for example
   `/mnt/progtrack`, using the OS-protected credentials for `smb_app`. Point
   ProgTrack's local managed-storage setting at that root. If the share is
   unavailable, do not substitute a local storage folder.

The account bootstrap is an explicit creation step for the new installation,
not a migration. Do not use database restore, SQLite application-data transfer,
manual copying of old documents, or seed import in this workflow.

### 9. First-install acceptance

From one Windows and one Linux client, verify database discovery, TLS
`verify-full`, login with the new Lord, and read/write access to the same
managed-file share. Restart both clients and confirm the Shared animal list
remains empty and the backend does not fall back to local SQLite when the
Shared server is unavailable. Also verify the guest SMB attempt fails and the
server exposes only the intended ports from approved networks.

## IT validation gate

The development workstation cannot prove a real PostgreSQL deployment. Before
Issue #50 can close, IT must run the accompanying request in:

`Q:\GitHub\Issue Tracker\Documentation\Phase 3 PostgreSQL IT test request.md`

The gate must cover same-LAN and approved institutional-VPN access, rejection
from unapproved networks, TLS and mutual TLS,
two-client locks, database lifecycle operations, SQLite transfer, complete
backup/restore, managed-document availability, and the no-local-fallback rule.
