# Manual retest — Phase 3A

Use this checklist for native, two-client, live-site, and human acceptance only. It does not replace the automated suite, source-level checks, or unresolved implementation work. Follow the workflows in order: P3A-01 is offline package inspection, P3A-02 installs and verifies the test server, and only then may any client connect to PostgreSQL or SMB. If P3A-02 fails, stop server-dependent workflows and record them as blocked/skipped with the reason. Test only the exact Windows and Linux candidate archives below; do not rebuild between retest and publication. Do not use production data. No screenshots are required. For each test, replace [ ] with [v] PASS, [x] FAIL, or [s] SKIP, then record evidence or the reason on the following # Comments line. A skipped prerequisite is not a pass.

## Candidate under test

- Candidate source snapshot: `12e699a057aafa44df065ab36a6bb59bc66d3ed1` (validation snapshot parented by `main` at `0db8544cae7099797406f3597c6aa439d5650d75`; tree `187b65e75169a711dedf6759fc4133a1a277b43e`). This is a local validation snapshot, not a branch commit or published source revision.
- Windows: `Q:\GitHub\Release Packages\ProgTrack-0.3.0.zip`
- Windows SHA-256: `38c1a5134a48b2f6120fa3ab628f8973051c8aff57b709e9179c96ed75bd7a6e`
- Linux: `Q:\GitHub\Release Packages\ProgTrack-0.3.0-linux-x86_64.tar.gz`
- Linux SHA-256: `54adf660e91437132bdee29b9fed2337df561777f7ee361a81d8c28d910db4d6`

These exact local candidate archives are the test inputs; the source snapshot is not committed or pushed. Verify both archive hashes before testing and use these exact files. If an archive changes, stop and record the new candidate identity before continuing. The Windows and Linux package acceptance runner passed **112 tests and 4 subtests per archive**. This Windows-host package check is not native Ubuntu, live-server, or Manual Retest 3A acceptance. The Linux package was built with `PYTHONWARNINGS=error::DeprecationWarning`; the old tar extraction warning did not recur.

The current candidate contains the #339 transfer implementation and the updated four-language backend/transfer instructions. The prior archive hashes listed in older evidence are stale and must not be used. Manual Retest 3A remains unperformed. Its results must be recorded separately from these automated checks. The specialist #327 dump investigation is also a separate gate.

## Manual source for fresh-client connection values

Use the localized candidate manual's subsection **“Same-server Shared setup and connection fields”** (or its translated equivalent) as the source for the Backend dialog fields. The Windows client workflow and the Ubuntu client workflow must follow their respective columns. P3A-02 records the actual test server address and public CA file; use those actual test values where the manual gives deployment examples. The table lists every Backend dialog line and what to enter or select. Do not copy values from a second test-only connection table.

For each fresh-client workflow, compare every visible Backend dialog label and control with the corresponding manual row before entering values. Record any missing field, incorrect label/value, ambiguous instruction, or impossible step on that workflow's `# Comments:` line. Passwords are entered interactively and must never be written into this file.

P3A-02 provisions the clean Linux Mint host used by every Shared PostgreSQL and SMB test in this file. Record its actual server IP, TLS server name, CA certificate path, and share root there; do not assume the manual's example IP `172.16.9.77` is the test host. The share is `progtrack-managed`, backed by `/srv/progtrack-managed`; ProgTrack uses its `documents` and `config-assets` child directories. All client tests use this same host and authenticate to SMB as `smb_app`; PostgreSQL and SMB credentials are separate. Phase 3 tests the approved test-LAN connection and file exchange, but does not wait for #332–#335 SSH/VPN/IPv6/UFW hardening decisions in milestone 0.4.9.

The local demo-data prompt appears before a ProgTrack user has selected a language, so its locale comes from the operating-system locale (`QLocale.system()`); changing language after login does not test this prompt. Expected prompt text is: German `Beispieldaten in der lokalen Datenbank installieren?`; English `Install the sample data in the local database?`; Italian `Installare i dati di esempio nel database locale?`; Russian `Установить демонстрационные данные в локальную базу данных?`. The four source catalogs and an automated exact-text check implement #330. The rebuilt candidate archives include this wording. On the Windows candidate, compare the displayed text with the operating-system locale before answering.

## Prepare once

The test coordinator or local IT prepares:

- One clean Windows client for P3A-03's first-start workflow and a second clean Windows profile for its local sample-data choice; one Ubuntu x86_64 client for P3A-04's Linux package and CIFS checks; and access to a macOS 13+ workstation for the SMB guide walkthrough only. Neither ProgTrack client may connect to the server before P3A-02 passes. Record the Ubuntu release/version, architecture, kernel, and glibc for #49. macOS is not a ProgTrack package test.
- One clean/disposable Linux Mint server with no production data, plus a separate secured IT workstation for certificate-authority work. This Mint host is the sole server for all Shared PostgreSQL and SMB acceptance in this file. Record its actual IP, TLS name, and final paths in P3A-02. Do not use the previously tested Ubuntu server as a substitute. No credentials or certificate private keys may be recorded here.
- P3A-02 creates the PostgreSQL roles, installs the cluster catalog clock, and verifies its initial clean state. P3A-03 creates the empty application database `progtrack_test_023` through ProgTrack and transfers only the initial local Lord account into it. Thereafter keep `progtrack_test_023` for read-only #331 connection/selection checks; do not archive, restore over, transfer application data into, or delete it. Use these disposable targets for mutating checks: `progtrack_phase3_catalog_probe` (created through ProgTrack in P3A-05), `progtrack_phase3_restore_probe` (empty restore destination), and `progtrack_phase3_transfer_probe` (empty schema-compatible transfer destination). Reserve `progtrack_phase3_local_transfer_probe` as a second schema-compatible destination dedicated to P3A-07; P3A-05 creates it through ProgTrack. Confirm it has no account catalogue or first-Lord marker and do not use it for any other test. Before testing, IT must confirm these names are unused; if a name exists, assign a unique suffix and record it here. The old-schema clone in P3A-10 is separate and must never be a destructive target.
- The Mint server hosts both PostgreSQL and Samba. Its `progtrack-managed` share is backed by `/srv/progtrack-managed`; P3A-02 verifies the server-side identity and permissions. IT supplies one exact disposable test-directory path inside the share, outside live `documents`/`config-assets`, and provides the `smb_app` password directly to the tester. Do not use `psr-admin` for document access. Windows uses the actual UNC path and client-local Storage credentials; Ubuntu uses the CIFS mount authenticated as `smb_app`. The current test-LAN checks do not require unresolved SSH/VPN/IPv6/firewall policy decisions from #332–#335.
- Do not pre-create the server-side ProgTrack fixtures. During P3A-06, activate `progtrack_phase3_catalog_probe`, create Test-Lord if its first-login flow requests it, then create Test-Unit-A and Test-Unit-B in **Settings → Conventions → Institution → Organizational Units**, plus Test-Project in Projects Track. Next create accounts in **Tools → Master Track → Manage Users**: Test-Editor-Direct, Test-Editor-Job and Test-Editor-Custom (same Core parentage permission, granted directly, through an assigned job, and through a custom role; all assigned to Unit A); Test-Viewer (no parentage permission, Unit A); Test-Cross-Unit (Core parentage permission, Unit B); Test-Heritage-Editor (`heritage.view`, `heritage.edit_links`, and corresponding Core edit permission, Unit A); and Test-Session (ordinary editable account). Use Test-Session's same credentials on both clients, but sign out one client before signing in on the other. The three Test-Editor accounts also need ordinary Core permissions to open and save dialogs. Prepare a separate backend-administrator login; it is not a ProgTrack account.
- During P3A-08, create Test-Mother, Test-Father, Test-Foreign-Parent and Test-Child of one species; set all three parent birth dates before Test-Child. Assign the three Test-Editor accounts, Test-Viewer, Test-Heritage-Editor, Test-Mother, Test-Father and Test-Child to Test-Unit-A; assign Test-Cross-Unit and Test-Foreign-Parent to Test-Unit-B. Also create Test-Archived-Deceased-Parent (matching species/sex, born before Test-Child, archived/deceased) and Test-Ineligible-Parent (same species/sex but born after Test-Child). Create Test-Offspring, Test-Breeding, Test-Experimental, Test-Partner, Test-Sperm-Donor and Test-Female in the same workflow. Give Test-Editor the project-document permissions needed for upload checks. Do not pre-create these server-side animals.
- Prepare a separate local SQLite source with Test-Transfer-Animal and one managed test document for P3A-06. For P3A-07, use a third clean Windows profile with its own Standalone SQLite database. Do not use personal or production records.
- Three clean Windows OS profiles with no ProgTrack data: two for the first-start choices in P3A-03 and a third dedicated to the local SQLite transfer source in P3A-07. Use separate OS accounts or clean test profiles; do not remove or rename real user data.
- For P3A-10, prepare a disposable clone at Core schema revision 3 with the matching pre-upgrade schema state. The older client is the Windows archive from GitHub release v0.2.3, downloaded directly by the tester: https://github.com/Lindenfrost/ProgTrack-Release/releases/download/v0.2.3/ProgTrack-0.2.3.zip. Verify SHA-256 `dd58f6a6d9864f6f5bc705e81cfdf7e4477fb40f05b378af4df43231126d01b0` (134,039,228 bytes). Do not use the differently versioned Linux artifact attached to that release. Do not manually create schema objects; ProgTrack's registered schema initialization must create and verify them.

## P3A-01 — Candidate package, inventory, and Windows copyright (#49, #299)

1. Confirm this is the same pair of archives whose hashes were checked before the first launch; record the candidate commit and verified hashes.
2. In the Linux archive's component inventory, check that every bundled runtime, extension, shared library, Qt plugin, font, checksum, and license source is listed and reconciles with the package's third-party notices. If any license/component remains unresolved, mark this test FAIL for release readiness and record each unresolved entry; continue other useful tests if desired. The current archive explicitly has no reconciled license-file mapping for these bundled Psycopg dependencies: Cyrus SASL, Linux keyutils, MIT Kerberos (GSSAPI, core, crypto, and support), OpenLDAP and BER, PCRE, SELinux, libcrypt, and e2fsprogs com_err. Do not mark P3A-01 as passing until the component/license mapping is resolved.
3. Extract the Windows archive. In File Explorer, right-click Launcher.exe → Properties → Details. Confirm Copyright is exactly “Copyright © 2026 Dimitri L. Lindenwald and Deutsches Primatenzentrum GmbH”. Confirm CompanyName is “Dimitri L. Lindenwald and Deutsches Primatenzentrum GmbH”, FileDescription is “ProgTrack Launcher”, FileVersion is “0.2.1.0”, ProductName is “ProgTrack”, and ProductVersion is “0.2.1”. These are the approved unchanged version-resource values for this candidate; do not require a source checkout on the clean test machine.
4. Inspect the Windows and Linux archive contents. Confirm the mutable runtime JSON copies animal_roles.json, role_block_presets.json, identity_lifecycle_conventions.json, and Plugins/core/user_lang/messages_*.json are absent, while the packaged base translations under lang/messages_*.json remain. Confirm the current configuration seed is present for explicit initialization, not automatic Shared-database population.
5. Record whether the same two exact archives are the ones used in every later test.

[ ] P3A-01 Result
# Comments:

## P3A-02 — Linux Mint first-time server and TLS setup (#337, #215)

Use a clean/disposable Linux Mint server as the sole Shared PostgreSQL and SMB server for this entire retest, plus a secured IT workstation for certificate-authority work. Do not use production data. Follow the candidate technical guide's first-time installation from host checks through PostgreSQL, Samba, TLS, the catalog clock, and the managed-file share. Type sudo passwords, database passwords, SMB passwords, and CA-key passphrases only in their local prompts; never record them here. Record the actual server IP, TLS identity, public CA path, and share root in `# Comments:` for use in later workflows. Do not perform the unresolved firewall/SSH/VPN/IPv6 hardening work assigned to milestone 0.4.9; it must not block Phase 3 testing on the approved test LAN.

1. On the clean Mint host, record its edition/release, Ubuntu base codename, kernel, architecture, assigned server IP, and intended TLS name. Follow the guide's host-support check and PostgreSQL/Samba installation steps. Confirm the PostgreSQL repository supports this Mint Ubuntu base before using it; if it does not, stop and record the blocker rather than substituting a codename. Verify the installed PostgreSQL version and active cluster with `pg_lsclusters`, and confirm PostgreSQL and `smbd` are active. Create the separate `progtrack_app` and `progtrack_admin` roles as instructed. Do not create the ProgTrack application database yet; P3A-03 does that through the Backend dialog.
2. Choose the certificate authority. Prefer an institution-approved CA. For this disposable test only, if no institutional CA is available, create a private test CA on the separate secured IT workstation, not on the Mint server or a ProgTrack client. Confirm `openssl version` there and install OpenSSL through the IT-managed package process if it is absent. Protect and retain its encrypted private key offline; it must never leave the IT workstation. Type the prompted CA-key passphrase locally and do not write it down here. Example private-CA creation command (use IT-approved key/lifetime policy if different):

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

   Confirm the public CA certificate identifies a CA:

   ```bash
   openssl x509 -in "$HOME/progtrack-ca/certs/progtrack-ca.crt" \
     -noout -subject -dates -ext basicConstraints -ext keyUsage -ext subjectKeyIdentifier
   ```

   Keep `progtrack-ca.key.pem` and its passphrase off the server, clients, release package, and share. The example validity is not a production policy.
3. On the Mint server, inspect `pg_lsclusters` and `SHOW config_file;`. If `openssl version` is unavailable, install it with `sudo apt install openssl`. Adjust the example path below if the active cluster is not PostgreSQL `18/main`. Generate the server private key on the server itself, then its CSR. Do not copy the private key off the server:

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

   Send only `/tmp/progtrack-server.csr` to the approved CA signer. A CSR contains no private key. With an institutional CA, request a PostgreSQL TLS server certificate with SAN `DNS:ProgTrack-server` and extended key usage `serverAuth`.
4. If using the private test CA, create `progtrack-server.ext` on the IT workstation and sign the CSR there. For an institutional CA, use its approved signing process and confirm the same SAN and server-auth usage. Set validity to IT policy; `397` days is the example only:

   ```ini
   [server_cert]
   basicConstraints=critical,CA:FALSE
   keyUsage=critical,digitalSignature,keyEncipherment
   extendedKeyUsage=serverAuth
   subjectAltName=DNS:ProgTrack-server
   subjectKeyIdentifier=hash
   authorityKeyIdentifier=keyid,issuer
   ```

   ```bash
   openssl x509 -req -in progtrack-server.csr \
     -CA "$HOME/progtrack-ca/certs/progtrack-ca.crt" \
     -CAkey "$HOME/progtrack-ca/private/progtrack-ca.key.pem" \
     -CAcreateserial -out progtrack-server.crt \
     -days 397 -sha256 -extfile progtrack-server.ext \
     -extensions server_cert
   ```

   Protect the generated CA serial file and certificate-issuance record with the CA records. Record the certificate expiry and the IT renewal owner outside this test file. Transfer only the signed server certificate (and any required intermediate chain) back to the Mint server. Never transfer `progtrack-server.key` to the CA workstation.
5. On Mint, install the signed certificate, preserve the private-key owner/mode, and configure the active `postgresql.conf`. If `pg_lsclusters` reported different paths, use those actual paths:

   ```bash
   sudo install -o postgres -g postgres -m 0644 \
     /tmp/progtrack-server.crt \
     /etc/postgresql/18/main/tls/progtrack-server.crt
   sudo chown postgres:postgres /etc/postgresql/18/main/tls/progtrack-server.key
   sudo chmod 0600 /etc/postgresql/18/main/tls/progtrack-server.key
   ```

   Set the active PostgreSQL configuration to use the reserved IP plus loopback in `listen_addresses`, port `5432`, and:

   ```conf
   ssl = on
   ssl_cert_file = '/etc/postgresql/18/main/tls/progtrack-server.crt'
   ssl_key_file = '/etc/postgresql/18/main/tls/progtrack-server.key'
   ```

   Confirm only the `postgres` service account can read the server private key. `ssl_ca_file` is not required for this server-authentication-only setup; do not enable mTLS for this test. Never place the server key or CA key in a client folder.
6. Configure TLS-only `pg_hba.conf` entries for the approved test LAN, both PostgreSQL roles, the maintenance database, and the application database name `progtrack_test_023`, following the guide. Install `Resources/ExampleFiles/ProgTrack_catalog_clock.sql` once in maintenance database `postgres`, not an application database. Run the guide's read-only state and privilege queries. Record the initial `epoch`, `revision = 0`, and `dirty = f`; verify the documented least-privilege grants and that neither role has unintended ownership or broad application-table privileges. Do not create the application database or load seed data here.
7. Complete the local certificate checks after PostgreSQL has been configured. On Mint, inspect the installed certificate and reload the active cluster; confirm PostgreSQL reports SSL enabled and uses the configured paths. On the secured IT workstation, verify the signed server certificate against the public CA certificate. Adjust paths to the actual certificate-authority choice; never move either private key.

   ```bash
   # On Mint
   openssl x509 -in /etc/postgresql/18/main/tls/progtrack-server.crt \
     -noout -subject -issuer -dates -ext subjectAltName -ext extendedKeyUsage
   sudo pg_ctlcluster 18 main reload
   sudo -u postgres psql -X -d postgres \
     -c "SHOW ssl;" -c "SHOW ssl_cert_file;" -c "SHOW ssl_key_file;"

   # On the secured IT workstation, with the signed server certificate and public CA
   openssl verify -CAfile "$HOME/progtrack-ca/certs/progtrack-ca.crt" \
     -verify_hostname ProgTrack-server "$HOME/progtrack-ca/certs/progtrack-server.crt"
   ```

8. Configure Samba from the guide using `smb_app` only. Run `testparm -s` before reloading Samba, confirm the service is active, inspect the effective share and filesystem ownership/modes, and run a local authenticated `smbclient` listing as `smb_app`. Confirm a guest listing is rejected. Do not perform Windows/Ubuntu network share tests yet; they are in P3A-11.
9. Copy only the public `progtrack-ca.crt` (or the institution's public root CA bundle) to the Windows and Ubuntu test clients, for example to `Plugins/core/backend/certificates`. Do not copy `progtrack-ca.key.pem`, `progtrack-server.key`, or any other private key. Record each client-local CA path for P3A-03 and P3A-04. Do not yet open ProgTrack or test client database access.
10. After PostgreSQL, the catalog clock, and Samba are configured, test the live TLS endpoint from the secured IT workstation. Replace `MINT_SERVER_IP` with the address recorded for this test server. Require successful hostname and chain verification; do not bypass errors by changing the client to `require` or disabling verification. Then compare the English and one localized server-setup manual with the completed Mint configuration. Confirm the CA private key remains encrypted/offline, the PostgreSQL server key stays on Mint with owner `postgres` and mode `0600`, certificate expiry and renewal responsibility are recorded, TLS verification succeeded, the catalog clock is clean, and the `smb_app` share setup matches the guide. The guide's default-deny firewall/SSH/VPN/IPv6 policy is deferred to milestone 0.4.9; do not count that unrun section as a Phase 3 failure. Record other differences in `# Comments:` without credentials or key material. Only after P3A-02 passes may ProgTrack clients connect.

   ```bash
   openssl s_client -starttls postgres \
     -connect MINT_SERVER_IP:5432 \
     -servername ProgTrack-server \
     -CAfile "$HOME/progtrack-ca/certs/progtrack-ca.crt" \
     -verify_hostname ProgTrack-server \
     -verify_return_error
   ```

[ ] P3A-02 Result
# Comments:

## P3A-03 — Fresh Windows first start and Shared PostgreSQL setup (#229, #241, #327, #331, #339)

Run only after P3A-02 is complete. Begin on a clean Windows machine/profile with no existing ProgTrack data or backend profile. Follow the Windows column in the candidate manual for field names and settings, substituting the actual test server IP, TLS name, CA path, and share root recorded in P3A-02. Do not put any password in this file. For steps 3–6, enter the working `smb_app` credentials locally. If a server service is unreachable, record a server-setup prerequisite failure separately from a ProgTrack defect.

1. Extract the Windows candidate and launch ProgTrack for the first time. Confirm the initial screen does not expose the main workspace or backend maintenance before authentication. Before answering the local demo-data prompt, compare its exact text with the expected wording for the Windows system locale above and record that locale and wording in `# Comments:`. Select **No, start empty**.
2. When **Create Lord Account** appears, create the initial local Lord account named Setup-Lord; enter its password only in the dialog and sign in. Confirm the animal list is empty. Close and reopen ProgTrack; confirm it does not ask about example data again and Standalone SQLite remains empty.
3. As Setup-Lord, open **Settings → Backend** and select **Shared PostgreSQL**. Compare every visible field/control with the Windows manual column, then enter its non-secret values using the P3A-02 server handoff. Leave mTLS client certificate, key, and passphrase blank. Enter the actual Windows UNC share root in **Managed document storage**. Expand **Storage credentials**, enter `smb_app` in **Storage user**, and type its password locally. Record manual/UI mismatches in `# Comments:`.
4. Click **Refresh list** and confirm discovery succeeds without an administrator prompt. Confirm `progtrack_test_023` is absent; the fresh server may list maintenance/system databases such as `postgres`, which must not be selected or modified. Click **Create database** and create exactly `progtrack_test_023` with a fresh `progtrack_admin` authorization. Confirm the operation succeeds and the new database appears in the list. Do not load seed data into it.
5. Select `progtrack_test_023`. Separately authorize **Test connection**, **Use selected**, and **Save** with a fresh `progtrack_admin` prompt for each operation. Confirm the runtime role remains `progtrack_app`; do not give `progtrack_admin` application-table SELECT or role membership. Confirm ProgTrack checks that `progtrack_app` can read the initialized application tables.
6. While still signed in locally as Setup-Lord, use **Transfer local Master Track accounts to PostgreSQL**. Select only Setup-Lord (which must remain included as the first Lord), review the preflight, and authorize this separate operation with a fresh backend-admin prompt. Confirm the local account remains in Standalone SQLite. Do not transfer animals, seed records, projects, events, or plugin data.
7. Close ProgTrack completely and restart. Confirm it starts with Shared PostgreSQL selected and requires server authentication. Sign in as the transferred Setup-Lord. Confirm the Shared animal list is empty, the account transfer succeeded, and no local demo/SQLite data was copied. Confirm the Shared database and managed-storage path use the same Mint host recorded in P3A-02.
8. In the second clean Windows profile, repeat first launch, choose **Yes, install** for example data, create its initial Lord account, and confirm the sample animals appear only in local SQLite. Restart twice; confirm the choice is not asked again and no duplicate seed occurs. Confirm this profile has not connected to or populated PostgreSQL.

[ ] P3A-03 Result
# Comments:

## P3A-04 — Clean native Linux runtime and Shared PostgreSQL client (#49, #227)

Run after P3A-02 on the designated Ubuntu x86_64 client with the exact Linux archive above. Record `cat /etc/os-release`, `uname -m`, `uname -r`, and `ldd --version`. Do not install ProgTrack-specific Python, Qt, font, libpq, Psycopg, or other dependencies. Follow the Ubuntu column in the candidate manual and use the actual Mint server values and client CA path recorded in P3A-02.

1. Extract the archive under a read-only application directory. From the file manager, launch ProgTrack. Close it, set the working directory to the home directory, and launch the extracted ProgTrack executable again.
2. Confirm the application's writable roots are under `${XDG_DATA_HOME:-$HOME/.local/share}/ProgTrack`, `${XDG_CONFIG_HOME:-$HOME/.config}/ProgTrack`, `${XDG_CACHE_HOME:-$HOME/.cache}/ProgTrack`, and `${XDG_STATE_HOME:-$HOME/.local/state}/ProgTrack`. There is no `--diagnose-paths` command in this candidate; verify the paths by inspecting those directories after launch and confirming no files were created or changed under the extracted application directory. Run `ldd`/`readelf` on the launcher and bundled shared libraries, record OS/glibc/OpenSSL/font/display details, and confirm there are no unresolved libraries.
3. Start the local SQLite profile, create a disposable database, close and reopen it, and confirm data persist. Attempt a second writable instance and confirm the documented single-writer protection. Test stale-lock recovery only by the documented recovery procedure; do not delete a lock file manually.
4. Open every shipped plugin once from the normal application UI. Switch the UI language, inspect icons and representative text containing German, Cyrillic, Greek micro/mu, and status symbols, then export and open one Reports PDF and one spreadsheet.
5. Sign out of the Windows client before using the same ProgTrack account here. Compare every visible Backend dialog field/control with the Ubuntu manual column and configure Shared PostgreSQL using P3A-02's actual server values. Mount that same share at `/mnt/progtrack` using the manual's CIFS instructions and set `PROGTRACK_STORAGE_MOUNT_ANCHOR=/mnt/progtrack` in the desktop-launcher environment. Enter `/mnt/progtrack` as **Managed document storage**. Use **Refresh list**, select `progtrack_test_023`, then separately authorize **Test connection**, **Use selected**, and **Save** as `progtrack_admin`, each with its own prompt. Restart, sign in as Setup-Lord, and perform a normal read/write/read-back on a disposable record. Confirm pool shutdown and normal application exit. Record manual/UI mismatches in `# Comments:`. Do not wait for SSH/VPN/IPv6/UFW hardening from #332–#335 to run this approved-LAN client check.
6. In both the Standalone SQLite and Shared PostgreSQL profiles, verify that authentication is required before animal data, the main workspace, or backend-maintenance actions appear. Complete login and then logout; confirm the protected workspace closes before any new user can use it.

[ ] P3A-04 Result
# Comments:

## P3A-05 — Backend dialog, database catalog, and local cache (#214–#218)

Use the two clients with matching Shared PostgreSQL connection context and a working current LAN share. Saving or testing a Shared PostgreSQL profile also probes its managed-storage root. This check does not depend on #332–#335 firewall/SSH policy decisions.

1. On Windows, open Settings → Backend. Save a Shared PostgreSQL profile, close the dialog, reopen it, and confirm the Shared radio button, PostgreSQL page, saved non-secret fields, and last active page are restored. Repeat after selecting Standalone SQLite and confirm its radio button/page restore correctly.
2. With a saved PostgreSQL password, confirm the password control displays the fixed asterisk mask ******** and the accessible text says that a password is stored; leaving the field unchanged keeps it. The stored secret itself is never displayed. Save without typing a replacement and reconnect; confirm the stored credential still works. Confirm mTLS is collapsed by default, its toggle uses the existing SVG control, expanding/collapsing immediately changes dialog height, and entered certificate/key/passphrase values survive the toggle.
3. Inspect the discovered database list. Confirm real database names appear exactly once in the correct ProgTrack and non-ProgTrack groups, with visible nonselectable dividers; group labels cannot be selected as databases. If an unknown-status database is returned, confirm it appears in its own group. Confirm an empty list has no selectable database.
4. Confirm initial database discovery and Refresh list do not request backend-administrator credentials. Confirm the list cache persists as the client-local JSON display/selection snapshot and is not treated as authorization or current server truth.
5. Before changing the server catalog, have IT run the read-only catalog-clock query from step 6 and record `epoch`, `revision`, and `dirty`; the starting state must be clean (`dirty = false`). Keep Client B's Backend dialog closed. On Client A, use **Create database** to create exactly `progtrack_phase3_catalog_probe`, with a fresh backend-admin authorization. The server publishes a revision change with `dirty = true` before the catalog operation, then publishes a later revision with `dirty = false` after success. The in-progress state may be brief: IT may observe it with read-only queries while the operation runs, but failure to catch that moment is not a manual-test failure. Never set the marker manually or force a crash. After success, query the clock again: `dirty` must be false and `revision` must be greater than the recorded starting revision. Confirm the new database is empty and appears in A's current list. Do not select it as the active database yet. Confirm B's cached list does not change while its dialog remains closed and no heartbeat polling refreshes it. Open B's Backend dialog. Because the catalog revision changed, B must read the revision and refresh its list once to show the new database; it may reuse the cached list only when the server revision matches and `dirty = false`. If the clock is unavailable or is observed dirty, record the exact displayed state: the cached list must not be treated as current/selectable, and catalog actions must remain unavailable until IT reconciles the server clock. Repeat with explicit **Refresh list** and confirm the cache changes only after a successful, consistent server read. This is the #215 dirty-hook mutation and also satisfies the Create database authorization check in P3A-06; do not create a second catalog probe there. Do not simulate an interrupted operation; its recovery behavior belongs to automated coverage and IT reconciliation, not this manual workflow.
6. On the Mint server, rerun the read-only catalog-clock state query from the Phase 3 PostgreSQL administration guide; confirm it is still `dirty = f` and that the revision is greater than the initial `0` recorded in P3A-02 because P3A-03 created `progtrack_test_023`. Then run the privilege-check query as the PostgreSQL OS administrator. Confirm `progtrack_app` can CONNECT to `postgres`, use `progtrack_catalog`, and SELECT the revision row, but cannot UPDATE it; confirm `progtrack_admin` has the same read access and UPDATE only on the `revision` and `dirty` columns. These grants must not add role membership, database ownership, or broad application-table privileges. Do not create the clock in `progtrack_test_023` or alter application-table grants for this check. Keep the unavailable-clock fallback as a separate negative test on a disposable cluster where the clock is absent or unreadable; never remove/revoke it on the current test server. If the role grants or positive two-client refresh behavior are not verified, keep that part of #215 pending.

7. On Client A, use **Settings → Backend → Create database** to create the exact P3A-07 target name recorded under Prepare once with a fresh backend-admin authorization. Confirm it appears as an available ProgTrack database. Leave it unused and do not log into it before P3A-07; it is the dedicated empty #339 transfer target. IT must confirm it has no account catalogue or first-Lord marker.

[ ] P3A-05 Result
# Comments:

## P3A-06 — Backend-admin prompts and managed-storage settings (#219, #226, #228)

Use disposable server databases and the current test share, with `smb_app` credentials that pass the LAN access check. A new backend-admin authorization is required separately for each operation below; never substitute the ProgTrack user's password. Cancel/rejected credentials must make no server change. Test connection and Save also probe the configured storage root, so this workflow cannot pass unless `smb_app` can access it. No SSH/VPN/IPv6/UFW acceptance is required for this client workflow.

1. Start without an active backend-admin authorization. P3A-03 already tests **Test connection**, **Use selected** and **Save** on `progtrack_test_023`, and P3A-05 creates `progtrack_phase3_catalog_probe`. Archive and then unarchive only `progtrack_phase3_catalog_probe`, authorizing each operation separately. Confirm its state and list grouping update after each operation. Then use **Use selected** and **Save**, with separate fresh authorizations on Clients A and B, to make `progtrack_phase3_catalog_probe` the active database for P3A-08 and P3A-09. Confirm it starts empty, with no demo animals/events/plugin records. If its first-start flow requests the initial Lord account, create Test-Lord. Create Test-Unit-A and Test-Unit-B through **Settings → Conventions → Institution → Organizational Units**, and create Test-Project in Projects Track. Then use Test-Lord → **Tools → Master Track → Manage Users** to create the remaining named accounts and permission paths listed under **Prepare once**. For **Transfer SQLite to selected database**, select only `progtrack_phase3_transfer_probe`, review the preflight counts, transfer Test-Transfer-Animal and its managed test document, and confirm both on the Shared client. Do not select `progtrack_test_023` as a transfer target. P3A-09 separately tests Backup, Restore and Delete against its named disposable targets. Every operation must get its own fresh backend-admin prompt; never reuse a successful authorization.
2. Cancel one prompt, then try empty, invalid, and underprivileged backend-admin credentials on disposable operations. Confirm no mutation occurs and there is no fallback to the ordinary ProgTrack login. Confirm repeated Discovery/Refresh stays prompt-free.
3. On Windows Clients A and B, configure the client-local storage override separately with the same `smb_app` username and the same SMB password provisioned by IT. Use a fresh `progtrack_admin` authorization for each **Save**. Confirm the saved password is masked and neither the password nor storage path is written to PostgreSQL or catalog JSON. Do not use a different SMB account/password on Client B. The independent blank-field fallback behavior is covered by the automated #226 provider tests; this manual step verifies the real shared-account setup.
4. First save a valid managed-storage path while the IT share is reachable. Have IT make that mount unavailable, then restart Client A. Confirm ProgTrack still starts, PostgreSQL-backed animal operations remain available, and the warning identifies the client-local storage problem. Confirm startup creates no share directory. Restore the mount, use Test connection to revalidate, and confirm the warning clears and a managed document can be read/written.
5. Inspect audit/log output for the backend-admin actor and operation result; confirm passwords, key passphrases, and storage credentials are absent.

[ ] P3A-06 Result
# Comments:

## P3A-07 — Local-first setup and separate SQLite-to-Shared transfers (#339, #241, #219, #220)

The exact Windows candidate pinned above includes #339. Use only that archive and the dedicated P3A-07 target name recorded under Prepare once and created in P3A-05; it must remain unused until this workflow and have no account catalogue or first-Lord marker. Keep progtrack_test_023 and the other probes untouched.

1. On a third clean Windows profile, launch the pinned Windows candidate. Compare the first-run prompt with the Windows system locale, choose **No, start empty**, and create the initial local Lord as Transfer-Lord. Confirm the account is authenticated and the Standalone SQLite database is empty.
2. Create Test-Transfer-Unit through **Settings → Conventions → Institution → Organizational Units**. Then create Test-Transfer-User through **Tools → Master Track → Manage Users**, assign the normal User role and Test-Transfer-Unit, and save. Confirm both accounts and the Unit are present in the local source. Keep Standalone SQLite active.
3. Open **Settings → Backend**, select **Shared PostgreSQL**, click **Refresh list**, and select the dedicated P3A-07 target name recorded under Prepare once. Click **Use selected** and authenticate in that operation's fresh backend-admin prompt. Then click **Save** and complete its separate fresh authorization. Do not restart. Confirm ProgTrack remains in the authenticated local session and the local accounts/Unit remain present; selecting or saving the profile must not transfer or delete them.
4. Click **Transfer SQLite to selected database**. Select the active local SQLite database as the source. Review the preview counts: domain records must be nonzero because Test-Transfer-Unit is present; the package must not include Master Track accounts. Authorize the application-data transfer with a new backend-admin prompt and confirm it. Do not restart or log into the target yet.
5. Click **Transfer local Master Track accounts to selected database**. Confirm Transfer-Lord is required and cannot be unchecked; select Test-Transfer-User. The preflight must be valid even though the Unit/application data now exists in the target, and the confirmation must identify the destination as an empty Shared account catalogue. This proves the two operations check separate write sets. Confirm with another fresh backend-admin prompt. If the preflight reports a missing Unit/job mapping or a populated account-catalogue target, stop and record the exact message; do not edit the database manually.
6. Before restarting, confirm the local source still contains Transfer-Lord, Test-Transfer-User, and Test-Transfer-Unit. Restart into the saved Shared profile and sign in as Transfer-Lord. Confirm no sample-data prompt or local seed data appears. Confirm Test-Transfer-Unit and Test-Transfer-User are present in Master Track. Sign out and sign in as Test-Transfer-User; confirm authentication succeeds. Do not record either password.

[ ] P3A-07 Result
# Comments:

## P3A-08 — Shared records, parentage, sessions, account revocation, and config sync (#50, #156, #220, #232, #246)

Use the named Test-Editor-Direct, Test-Editor-Job, Test-Editor-Custom, Test-Viewer, Test-Cross-Unit, Test-Heritage-Editor, Test-Session, Test-Lord, Test-Mother, Test-Father, Test-Foreign-Parent, Test-Child and both real clients in `progtrack_phase3_catalog_probe`. Both clients authenticate to managed storage with the shared `smb_app` transport account; each signs in to ProgTrack with its own named test account. This verifies current LAN behavior and does not wait for #332–#335 network-hardening decisions.

1. Sign in as Test-Editor-Direct on Client A. Create Test-Mother, Test-Father, Test-Foreign-Parent, Test-Child, Test-Archived-Deceased-Parent and Test-Ineligible-Parent in **All → New Animal**; assign their Unit/project and date values from **Prepare once**. Then, with Heritage still enabled, use **Tools → Heritage Track** to disable Heritage and create the six role witnesses (Test-Offspring, Test-Breeding, Test-Experimental, Test-Partner, Test-Sperm-Donor and Test-Female) through **All → New Animal**. For each role witness, confirm the Parents controls are present, searchable, and filter candidates by species and sex; save eligible parent links. Reopen each through **All → select animal → Edit** and confirm Core parentage persisted. Re-enable Heritage through the same Tools checkbox; confirm these records appear as Core-backed animals, not duplicate Heritage-only placeholders.
2. With Heritage enabled, open the real Core Test-Child node in Heritage using Test-Editor-Direct, Test-Editor-Job and Test-Editor-Custom. Confirm both parent controls are visibly disabled/read-only and cannot be changed. In the Heritage Track toolbar, use the button whose tooltip is **Placeholder animal** to create `Test-Heritage-Dummy` while signed in as Test-Heritage-Editor. Open that node's edit action, set its parent links and save. Confirm its parent controls use the controlled picker and the saved change stays on the dummy without creating or changing a Core animal.
3. In **All**, test Test-Child parentage with Test-Editor-Direct, Test-Editor-Job and Test-Editor-Custom; each must save. As Test-Editor-Direct in Unit A, also try to set Test-Foreign-Parent (Unit B) as a parent; confirm it is unavailable or the save is denied with no write. As Test-Viewer in Unit A, confirm a same-Unit edit is denied for lack of permission. As Test-Cross-Unit in Unit B, confirm editing Test-Child in Unit A is denied for target-scope reasons. Confirm the eligible archived/deceased parent remains available with marker ✟ and the ineligible candidate is rejected. Repeat one allowed and one denied edit after setting **Settings → Language** to English, Deutsch, Italiano and Русский. Confirm localized messages, persisted parentage, and audit actor usernames; no secret or SMB identity may appear in the audit.
4. On Clients A and B, open Edit for the same Core Test-Child before either saves. Save a parent change from A, then save B's now-stale dialog. Confirm B receives the localized changed-data warning and that B's rejected save changes no Core parent field, Heritage projection, audit entry, or cache. Refresh/reopen on both clients and confirm A's committed state is authoritative. Do not inject database failures manually; the failed-transaction rollback case belongs to automated/instrumented verification.
5. Keep both clients connected to the same share as `smb_app`. Sign in to ProgTrack as Test-Editor-Direct on Client A and a different ProgTrack user on Client B. Open Test-Child in an editable dialog on A. On B, confirm the other ProgTrack user sees the active lease and cannot edit the same animal. The lease owner and audit actor must be the authenticated ProgTrack username/session, never `smb_app`. Cancel on A and use the normal list refresh on B; confirm the lock indicator clears. Confirm two different animals can still be edited by different users. Then select Test-Child in Reports on A and confirm B shows its row grey/read-only; switch A to All and confirm the grey state clears on B after the normal lease refresh. Repeat for Medi Track. Select Test-Child only in All, Plots and Heritage in turn and confirm B does not show a lease from those selections. Finally, with no active lease, have A and B open Test-Child for editing simultaneously; at most one gets an editable dialog and the other is read-only/rejected. Cancel the opened dialog and confirm the lock clears.
6. Sign in as Test-Session on Client A, then sign in as Test-Session on Client B. On A's next protected action, confirm its session is revoked and it cannot save or renew its old lease; B remains active. Confirm cleanup of A's old session does not remove B's replacement session/lease.
7. While Test-Session is active on Client B, use Test-Lord on Client A → Master Track → Manage Users. Change one target-account field per cycle (job, role/custom-role membership, direct permission, and Unit); after each save, confirm only Test-Session is forced to log in again, then sign it in again before the next cycle. Confirm editing another account does not revoke Test-Lord. If testing a self-account change, use a disposable administrator and confirm it commits before that administrator is returned to login.
8. On the fresh Shared database, sign in as Test-Viewer and open **Settings → Initialize Core configuration**. Confirm initialization is denied and the configuration records are not implicitly created. Sign in as Test-Lord and use the same action. Confirm the seven server-owned configuration records are initialized: animal-roles, role-block-presets, identity-lifecycle-conventions, and user-message-overrides for de, en, it and ru. Confirm base translations remain available and localized overrides display correctly.
9. In **Settings → Conventions → Role setup** and **Settings → Conventions → Identity and lifecycle conventions**, make one reversible change in the disposable database. Confirm the server owns the change and Client B receives it through its existing authenticated configuration refresh/heartbeat. This is separate from #215: do not use the backend-list dirty hook for configuration sync. Restore the original setting afterward.

[ ] P3A-08 Result
# Comments:

## P3A-09 — Managed documents, backup/restore, and branded PDFs (#50, #219, #230, #326)

Use the same currently reachable test share and disposable Shared database. Never use production documents. This client test does not depend on unresolved SSH/VPN/IPv6/UFW rules.

1. In Projects Track, select Test-Project, expand Documents, click Upload, and confirm Test-Editor can upload a file. Open it from Client B, upload a replacement, and confirm Client B sees the replacement after refresh. Keep the file until the backup check below.
2. As Test-Lord, set a disposable institution name/logo in Settings → Conventions → Institution, then replace the logo with a second test image. On Windows and Linux, open All, select Test-Child, open Reports, choose a year and month, export the PDF, and open it. Confirm the institution name/logo appear, report text and pages remain intact, and no overlay is missing or clipped.
3. In `progtrack_phase3_catalog_probe`, use a fresh per-operation backend-admin prompt to back up the database plus managed files, then restore that backup into the empty `progtrack_phase3_restore_probe` destination using another fresh prompt. Confirm the project document and institution logo both survive and their bytes/checksums match. Delete only `progtrack_phase3_restore_probe` after verification, using its exact typed name and its own fresh authorization. Never restore over or delete `progtrack_test_023` or the source `progtrack_phase3_catalog_probe`.
4. In Settings → Backend, run Check current managed documents in read-only mode. Confirm it reports no unexpected missing payload, checksum/size mismatch, stale staging file, or unreferenced file. Do not run destructive cleanup.
5. Have IT make the test share unavailable while PostgreSQL remains reachable. Confirm a managed-document operation fails with a recoverable warning while ordinary database operations continue; no local fallback or false-success is allowed. Restore the share and confirm the document is readable again. Then, through the normal UI, delete the test project document and remove the test logo; confirm both changes persist after refresh/restart. Run Check current managed documents again and record any finding.

[ ] P3A-09 Result
# Comments:

## P3A-10 — Schema migration and old-client compatibility (#50, #231)

Use a disposable clone of the prior schema. Do not point an old client at a shared database containing real data. The tester downloads the older Windows archive directly from GitHub release v0.2.3: https://github.com/Lindenfrost/ProgTrack-Release/releases/download/v0.2.3/ProgTrack-0.2.3.zip. Verify SHA-256 dd58f6a6d9864f6f5bc705e81cfdf7e4477fb40f05b378af4df43231126d01b0 (134,039,228 bytes). Do not use the differently versioned Linux artifact attached to that release.

1. Restore the Core-revision-3 clone to a disposable test database using the approved database backup/restore procedure. Record the starting Core and plugin revisions. Do not manually create entity_leases or other ProgTrack tables.
2. Start the candidate through its normal startup and authorized migration flow. Confirm the registered schema migration creates/verifies the complete required structure, including entity_leases, and records the new schema version only after success.
3. Restart the candidate twice. Confirm migration is idempotent: no duplicate schema objects or data, and the current client remains usable.
4. Download the Windows 0.2.3 archive from the link in Prepare once and verify SHA-256 dd58f6a6d9864f6f5bc705e81cfdf7e4477fb40f05b378af4df43231126d01b0. Run it from a separate Windows profile against the migrated disposable database. Confirm the compatibility gate rejects it before an incompatible read/write, the new candidate still connects, and the old client changed no data. Record the outcome without credentials.

[ ] P3A-10 Result
# Comments:

## P3A-11 — Review localized PostgreSQL/SMB manuals and verify client access (#227, #226)

Use the current LAN server and the exact disposable directory path supplied by IT. Do not perform privileged Samba, UFW, or PostgreSQL host changes here. This test checks working client file access only; it does not wait for or verify the SSH, VPN, IPv6, UFW, or unapproved-network policy work in #332–#335. All clients authenticate to SMB as `smb_app`; each person still signs in to ProgTrack with their own account.

1. Open the four candidate manuals: `manual/ProgTrack_User_Guide - en.html`, `manual/ProgTrack_User_Guide - de.html`, `manual/ProgTrack_User_Guide - it.html`, and `manual/ProgTrack_User_Guide - ru.html`. Confirm the field-by-field Backend rows and localized labels match the shipped UI. Each manual must identify `smb_app` as the Windows storage override and Linux/macOS mount identity, keep PostgreSQL credentials separate, and show one server-side share with platform-specific client paths. It must not contain passwords or private keys; any example IP/CIDR must be clearly labeled as deployment-specific and replaced with the values recorded in P3A-02. Linux CIFS instructions must explicitly tell IT to put `username=smb_app` in the root-only credentials file; the password is entered there locally and must not be displayed or recorded. In the Linux server section, verify the ordered steps to create/verify the non-login Unix identity, set/reset the Samba passdb password interactively, confirm the enabled `[U]` status, inspect the effective `username map`, remove only the conflicting `psr-admin = smb_app` alias if present, validate with `testparm` before reloading Samba, and run a local authenticated `smbclient` listing. Do not execute privileged server changes during P3A-11 or record any password.
2. Replace `TEST_SERVER_IP` below with the actual Mint IPv4 address recorded in P3A-02. On the ordinary Windows account used for ProgTrack, follow the Windows manual. Open `\\TEST_SERVER_IP\progtrack-managed` and authenticate as `smb_app`. Confirm the profile prepared in P3A-03 uses this UNC root and `smb_app` under **Settings → Backend → Shared PostgreSQL → Storage credentials → Storage user**. In the exact IT-supplied disposable directory, create one uniquely named file. If Windows reports an existing connection with different credentials, stop and follow the manual/IT resolution; do not disconnect unrelated shares.
3. On the ordinary Ubuntu account, follow the Linux manual. Mount `//TEST_SERVER_IP/progtrack-managed` at `/mnt/progtrack` using the root-only `/etc/samba/credentials-progtrack` file. Without displaying or copying the password, confirm that the file is root-owned, mode `0600`, and contains `username=smb_app`. Confirm `findmnt --mountpoint /mnt/progtrack --output SOURCE,FSTYPE,TARGET` reports the expected CIFS mount. Confirm the desktop launcher has `PROGTRACK_STORAGE_MOUNT_ANCHOR=/mnt/progtrack` and Backend **Managed document storage** is `/mnt/progtrack`, the share root. Read and rename the file created in step 2 from the IT-supplied directory.
4. On macOS 13+, follow the manual's Finder → Go → Connect to Server steps from the approved LAN or institution-managed VPN, authenticate as `smb_app`, and confirm the renamed test file is visible. This is an OS/client-guide check only, not native macOS package acceptance.
5. Delete the test file from a client and confirm it disappears from the other available clients. Confirm P3A-03/P3A-04 are using the same share root. P3A-09 owns ProgTrack-mediated document upload/read/delete and outage checks; direct File Explorer/Finder/shell operations here prove SMB connectivity only. Record any wrong label, translation, account, path, mount, reconnect step, or external link. Do not record credentials.

[ ] P3A-11 Result
# Comments:

## P3A-12 — Login-first gate and restricted outage recovery (#229, #327)

Use two disposable Windows OS profiles preconfigured by IT with the same Shared connection profile: one with no prior Lord marker and one for sequential ProgTrack sign-ins. Keep a known-good Shared profile.

1. With the server reachable, start the candidate as an ordinary user. Confirm the locked login surface appears first: no main window, animals, menus, backend maintenance, second startup gate, or server operation is visible before authentication. Sign in and confirm only the authenticated user's authorized UI is created.
2. In the OS profile with no prior Lord login, make the configured server unreachable and restart. Confirm an ordinary user sees only the localized unavailable warning and Exit; no login/data/SQLite/seed or recovery controls are exposed.
3. In the second OS profile, connect while the server is reachable and sign in live as Test-Lord. Close ProgTrack, make the server unreachable, and restart. Confirm only client-local connection settings, Erneut verbinden, and Exit are available; no server-side discovery, create/archive/backup/restore/delete/transfer, or migration action is available.
4. Restore the server and reconnect. Sign in live as an ordinary non-Lord in that same OS profile, close ProgTrack, disconnect the server, and restart. Confirm the previous Lord marker has been cleared and the profile now shows only the ordinary-user warning and Exit.
5. With the server reachable, test rejected PostgreSQL credentials and an incompatible schema. Confirm neither is misclassified as a network outage or unlocks Lord recovery. Test normal logout and cancelled reauthentication; confirm protected UI/data are removed and no hidden unauthenticated application remains.

[ ] P3A-12 Result
# Comments:

## Specialist check — Windows fault-dump attribution (#327)

The first-chance WinDbg/CDB investigation of 0x8001010d and 0x80040155 is separate from the ordinary 3A pass. Use tests/manual tests phase 3a dump check 327.md if a debugger is available. If unavailable, mark that specialist check as skipped in its separate file; do not claim the historical dumps are explained.

## Issue coverage

| Open issue | Manual checks |
|---|---|
| #49 Linux runtime/package/license readiness | P3A-01, P3A-04 |
| #50 Shared database, transactions, transfer, leases, storage, backup | P3A-03, P3A-05 through P3A-10 |
| #156 Core parentage on Shared PostgreSQL | P3A-08 |
| #214–#218 Backend profile, database list, mask, mTLS, grouping/cache | P3A-03, P3A-05 |
| #219 Separate per-operation backend-admin authorization | P3A-03, P3A-06, P3A-09 |
| #220 One active session across clients | P3A-08 |
| #226 Managed-storage credentials | P3A-03, P3A-06, P3A-11 |
| #227 Localized PostgreSQL/SMB manuals and IT walkthrough | P3A-03, P3A-04, P3A-11 |
| #228 Invalid managed-storage path warning/recovery | P3A-06, P3A-09, P3A-11 |
| #229 Empty locked Shared startup and reconnect | P3A-03, P3A-12 |
| #230 Managed-document integrity and reconciliation | P3A-09, P3A-11 |
| #231 Schema migration and old-client compatibility | P3A-10; checksum-pinned 0.2.3 Windows release downloaded by tester |
| #232 Account-change session revocation | P3A-08 |
| #241 No automatic Shared seed; explicit local demo choice | P3A-03, P3A-06 |
| #246 Backend-owned mutable configuration and client sync | P3A-05, P3A-08 |
| #299 Windows launcher copyright property | P3A-01 |
| #326 Branded PDF output | P3A-09 |
| #327 Login-first gate and restricted recovery | P3A-03, P3A-12 |
| #327 Fresh Windows dump attribution | Separate specialist checklist in tests/manual tests phase 3a dump check 327.md |
| #331 Select with separate backend administrator and runtime account; keep catalog-clock failure separate | P3A-03 steps 4–5, P3A-05 step 6 |
| #330 First-run demo prompt wording | P3A-03: prompt is in the pinned candidate; visually confirm wording and unchanged Yes/No behavior |
| #328 SyntaxWarning audit and warning-as-error guard | Automated only; complete. No manual step. |
| #337 Linux Mint server setup guide | P3A-02: disposable Mint server setup; P3A-03/P3A-04: Windows and Linux client connection |
| #339 Local first start and separate account/application-data transfers | P3A-03: initial local Lord bootstrap into the new Shared database; P3A-07: separate account/application-data transfers into the dedicated disposable target |
