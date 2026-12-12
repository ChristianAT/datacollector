# Benachrichtigung

Reiter **Benachrichtigung**: Kanäle anlegen und mit *Testen* prüfen.

| Kanal | Was man braucht |
|---|---|
| E-Mail (SMTP) | Server, Port, Benutzer, Passwort, Absender, Empfänger |
| Pushover | User-Key und App-Token |
| Telegram | Bot-Token (über @BotFather) und Chat-ID |
| ntfy | Server (z. B. `https://ntfy.sh`) und Topic |
| Gotify | Server-URL und App-Token |
| Discord | Webhook-URL |
| Apprise-URL | jede [Apprise-URL](https://github.com/caronc/apprise/wiki) (über 100 Dienste) |

## Wann wird gemeldet?

* Eine **gestartete Verbindung** oder **aktive Datenbank** ist länger als die eingestellte Zeit gestört (Standard 5 min). Kurze Aussetzer, die sich selbst erholen, lösen nichts aus.
* Ein **Puffer** ist über der Warnschwelle.
* Eine **neue Version** ist verfügbar (wenn die Update-Suche an ist).
* Optional: **Erinnerung** alle x Stunden, solange die Störung anhält, und **Entwarnung**, sobald es wieder läuft.

Die **Sprache der Meldungen** wird im selben Reiter eingestellt, unabhängig von der Sprache der Oberfläche.
