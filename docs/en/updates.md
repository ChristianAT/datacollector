# Updates

Every 12 hours the collector asks GitHub for the latest version (only the version number; no data about your installation is sent). If a newer one exists, admins see a notice at the top, the log shows a message and optionally a [notification](notifications.md) is sent. Settings and *Check now* in tab **Backup → Updates**; switch it off completely with `UPDATE_CHECK=0`.

| Platform | Update |
|---|---|
| **Windows** (program and service) | *Install now* downloads `Datencollector.exe` from the release, verifies it against `SHA256SUMS.txt`, replaces it and restarts. With a wrong checksum nothing is changed. |
| **Docker/Unraid** | Unraid: *Check for updates → Apply update*. Docker: `docker pull ghcr.io/badfrog18/datacollector:latest` and recreate the container. |
| **Raspberry Pi/Linux** | Run the install command again; data is kept. |

After an update reload the interface with Ctrl+F5. The running version is shown at `/api/status` and at the top of the menu.
