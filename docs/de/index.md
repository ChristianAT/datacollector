# Datencollector – Wiki

Der Datencollector liest Werte aus Steuerungen, Wechselrichtern, Wallboxen, Zählern und Smart-Home-Systemen und schreibt sie in eine oder mehrere Datenbanken (InfluxDB, Microsoft SQL Server, MariaDB/MySQL, PostgreSQL). Eingerichtet wird alles im Browser: Verbindung anlegen, Variablen anhaken, starten.

![Verbindungen mit Live-Werten](../img/connections.png)

## Schnellstart

1. [Installation](installation.md) – Unraid, Docker, Windows oder Raspberry Pi
2. [Erste Schritte](getting-started.md) – erster Admin, Datenbank, erste Verbindung
3. [Verbindungstypen](connections/index.md) – Einstellungen, Beispiele und Fehlerbehebung je Gerät

## Themen

| Thema | Inhalt |
|---|---|
| [Datenbanken](databases.md) | InfluxDB und SQL, Tabellen- und Spaltenformat, Rechte |
| [Schreiben und Puffer](writing.md) | Nur bei Änderung, Totzone, Puffer bei Ausfall, Massenänderungen, CSV |
| [Verlauf und Ansichten](history.md) | Diagramme, Zoom, CSV, voreingestellte Ansichten für Betrachter |
| [Zähler](meters.md) | Strom, Wasser, Gas, Wärme: Verbrauch je Tag/Monat/Jahr, Zählertausch, Überlauf |
| [Benutzer und Anmeldung](users.md) | Rollen, Active Directory, Notfall-Zugang |
| [Benachrichtigung](notifications.md) | E-Mail, Telegram, Pushover, ntfy … bei Störungen |
| [Updates](updates.md) | Update-Suche, Ein-Klick-Update unter Windows |
| [Sicherheit](security.md) | HTTPS, Rechte, Passwörter, Härtung |
| [Sprachen](languages.md) | Sprachumschaltung, eigene Übersetzung beisteuern |
| [FAQ und Fehlerbehebung](faq.md) | Häufige Fragen und Probleme |
| [Entwicklung](development.md) | Eigenen Verbindungstyp schreiben, Wiki pflegen |

Welche Geräte schon an echter Hardware getestet sind, steht in der [Geräteliste](https://github.com/badfrog18/datacollector/blob/main/GERAETE.md).
