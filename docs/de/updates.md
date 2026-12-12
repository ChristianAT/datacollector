# Updates

Der Collector fragt alle 12 Stunden bei GitHub nach der neuesten Version (nur die Versionsnummer, es werden keine Daten über die Installation gesendet). Ist eine neuere da, erscheint für Admins oben ein Hinweis, im Log eine Meldung und optional eine [Benachrichtigung](notifications.md). Einstellungen und *Jetzt suchen* im Reiter **Sicherung → Updates**; ganz abschalten mit `UPDATE_CHECK=0`.

| Plattform | Update |
|---|---|
| **Windows** (Programm und Dienst) | *Jetzt installieren* lädt `Datencollector.exe` aus dem Release, prüft sie gegen `SHA256SUMS.txt`, tauscht sie aus und startet neu. Bei falscher Prüfsumme wird nichts geändert. |
| **Docker/Unraid** | Unraid: *Nach Updates suchen → Update anwenden*. Docker: `docker pull ghcr.io/badfrog18/datacollector:latest` und Container neu erstellen. |
| **Raspberry Pi/Linux** | Installationsbefehl erneut ausführen, Daten bleiben erhalten. |

Nach einem Update die Oberfläche mit Strg+F5 neu laden. Die laufende Version steht unter `/api/status` und oben im Menü.
