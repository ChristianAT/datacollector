# Sprachen

Die Oberfläche gibt es auf **Deutsch, English, Français, Italiano, Español, Nederlands, Polski und Čeština**. Die Auswahl steht oben rechts im Benutzermenü und auf der Anmeldeseite.

* Beim ersten Aufruf gilt die Sprache des Browsers, sonst Deutsch.
* Mit Anmeldung wird die Sprache **pro Benutzer** gespeichert und gilt auf jedem Gerät.
* Namen von Verbindungen, Variablen, Datenbanken und Ansichten werden nie übersetzt. Fehlt eine Übersetzung, erscheint der englische und notfalls der deutsche Text.
* Benachrichtigungen haben eine eigene Spracheinstellung. Das Windows-Tray folgt der Windows-Sprache.

## Eigene Sprache beisteuern

Die Übersetzungen sind JSON-Dateien in `app/static/lang/`: links der deutsche Originaltext, rechts die Übersetzung.

```sh
python tools/i18n_check.py --new sv   # legt sv.json mit den englischen Texten als Vorlage an
python tools/i18n_check.py            # meldet fehlende Texte und falsche Platzhalter
```

Platzhalter wie `{0}` müssen erhalten bleiben, `_name` ist der Name der Sprache in der Sprache selbst. Dann einen Pull Request schicken – die neue Sprache erscheint automatisch in der Auswahl.
