# Datencollector in Unraid Community Applications (CA) einreichen

Stand: Dezember 2026, geprüft gegen https://ca.unraid.net/submit/help

## Was im Repo schon fertig ist

| Datei | Zweck |
|---|---|
| `LICENSE` (MIT, Wurzel) | CA verlangt eine OSI-Lizenz im Stammverzeichnis |
| `ca_profile.xml` (Wurzel) | Profil des Repos, `<Profile>` darf nicht leer sein |
| `unraid/datacollector.xml` | Docker-Vorlage mit Overview, Category, Icon, Project, Support, Requires, TemplateURL, allen Ports/Pfaden/Variablen |
| `unraid/icon.png` / `icon.svg` | Eigenes Icon (512×512) |

Die Vorlage hat **kein Standardpasswort**: der erste Admin wird mit dem Einrichtungscode aus dem Container-Log angelegt. Das Notfall-Passwort ist leer und versteckt (erweiterte Ansicht).

Die Vorlage bleibt im Hauptrepo. Ein eigenes Repo `unraid-templates` braucht es nur, wenn der CA-Scan das Unterverzeichnis `unraid/` nicht findet (dann: Repo aus https://github.com/unraid/unraid-community-apps-starter erzeugen, `ca_profile.xml` in die Wurzel und die Vorlage nach `templates/` kopieren, `TemplateURL` anpassen).

## Schritt 1: Support-Thread im Unraid-Forum anlegen

Forum: https://forums.unraid.net → *Docker Containers* (Bereich für Support-Threads von Docker-Vorlagen). Mit dem eigenen Forum-Konto anmelden und einen neuen Thread mit folgendem Text anlegen.

**Titel:** `[Support] badfrog18 - Datencollector`

**Text:**

```
Support thread for the Datencollector container.

Datencollector is a plugin based data collector with a web UI. It reads values from PLCs,
energy and smart home devices and writes them to InfluxDB 2, Microsoft SQL Server,
MariaDB/MySQL or PostgreSQL. The web UI is in German.

Sources (selection): Siemens S7 (S7CommPlus and PUT/GET), Modbus TCP/RTU with wallbox templates,
MQTT, OPC UA, KNX/IP with ETS project import, SNMP, Fronius Solar API, KEBA, go-e, evcc,
Shelly, Tasmota, Home Assistant, IP-Symcon, smart meter IR reader (SML/D0),
AI-on-the-edge water meter, HTTP/JSON, SQL.

Features: browse devices and pick variables, write only on change, disk buffer while the
database is offline, history charts, users with roles (admin/editor/viewer), optional
Active Directory/LDAP login, viewer page with preset charts, Apprise notifications, HTTPS.

Project / source: https://github.com/badfrog18/datacollector
Supported devices: https://github.com/badfrog18/datacollector/blob/main/GERAETE.md
Image: ghcr.io/badfrog18/datacollector:latest (amd64 and arm64)

FIRST START
1. Install the app from Community Applications. Default web UI port is 8090.
2. Open the web UI. It asks for a setup code. The code is in the container log
   (line "ERSTEINRICHTUNG") and in /mnt/user/appdata/datacollector/EINRICHTUNGSCODE.txt.
3. Enter the code and create the first admin. There is no default password.
4. Add a target (Ziele), e.g. your InfluxDB, then add connections (Verbindungen) and variables.

NOTES
- KEBA wallboxes reply on UDP port 7090: use network type Host or map 7090/udp.
- USB IR readers / RS485 adapters: add them as Device, preferably /dev/serial/by-id/...
- KNX in bridge network: choose "Tunneling (UDP)" and enter the IP of the interface.
  NAT (route back) is switched on automatically inside the container.
- HTTPS: set HTTPS=1, then open https://<server-ip>:8090.

When asking for help please post: version (shown in the web UI), the container log
(Docker > Datencollector > Logs) and a screenshot of the connection status.
Passwords and tokens are never needed, please remove them from logs/screenshots.

Deutsch: Fragen gerne auch auf Deutsch.
```

Danach die Adresse des Threads kopieren (z. B. `https://forums.unraid.net/topic/123456-support-badfrog18-datencollector/`).

## Schritt 2: Thread-Adresse eintragen

Die Adresse muss an zwei Stellen statt des GitHub-Issues-Links stehen:

* `unraid/datacollector.xml` → `<Support>…</Support>`
* `ca_profile.xml` → `<Forum>…</Forum>`

Einfach die Adresse an Claude schicken, dann wird das eingetragen und gepusht.

## Schritt 3: Bei CA einreichen

1. https://ca.unraid.net/submit öffnen und anmelden.
2. **Submit → new**, Repository-Adresse eingeben: `https://github.com/badfrog18/datacollector`
3. **Validate** ausführen. Gemeldete Fehler/Warnungen an Claude schicken.
4. **Scan** ausführen. Er muss die Vorlage *Datencollector* finden.
5. Einreichen. Den Status gibt es unter **My submissions**.

Nach jeder größeren Änderung an der Vorlage erneut **Validate** und **Scan** laufen lassen. Mit der Einreichung stimmt man der Datenschutzerklärung, EULA und den Nutzungsbedingungen von Unraid zu.

## Nach der Aufnahme

* Updates laufen weiter automatisch: jeder Push auf `main` baut das Image neu, Unraid zeigt das Update an.
* Änderungen an `unraid/datacollector.xml` übernimmt CA beim nächsten Abgleich.
* Den Forum-Thread im Blick behalten (CA erwartet, dass Support-Anfragen beantwortet werden).
