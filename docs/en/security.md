# Security

* **Login always on**, roles are checked by the server on every request ([Users](users.md)).
* The interface never shows **passwords and tokens** of devices and databases. If the address, port or encryption of a connection changes, the password must be entered again – so nobody can redirect a connection to their own machine and have the password sent there.
* **Export** contains no passwords, tokens or HTTP headers.
* **CSRF protection** (custom header + origin check), security headers (CSP, `X-Frame-Options`), optional `ALLOWED_HOSTS`.
* **HTTPS:** Docker/Pi with `HTTPS=1` (self-signed certificate in `<data folder>/tls/`, fingerprint in the log) or your own certificate with `TLS_CERT`/`TLS_KEY`. Windows: tick *HTTPS* for web access. For access from the internet put a reverse proxy in front (e.g. Nginx Proxy Manager, SWAG).
* **Docker** runs as `PUID`/`PGID` (default 99/100), not as root. Passed-through USB devices get the required group automatically.
* **File permissions:** configuration and buffer are readable only by the collector. The Windows service restricts its data folder to *SYSTEM and Administrators only*.
* **Windows service account:** ideally a gMSA or a dedicated service account with minimal rights; do not give the password on the command line.
* **TLS verification:** HTTP sources verify certificates; S7CommPlus remembers the PLC certificate; PostgreSQL with `verify-full`; MQTT and LDAP with your own CA.
* **SQL as a source:** read queries only, admins only, use a read-only user.
* **KNX:** nothing is ever written to the bus. ETS files are only read, not stored.
* **Language files** are pure data and are never inserted as HTML.
* Dependabot checks dependencies weekly; GitHub Actions are pinned to fixed commit SHAs.

Please report security issues as a GitHub issue without details.
