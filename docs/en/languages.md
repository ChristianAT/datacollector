# Languages

The interface is available in **Deutsch, English, Français, Italiano, Español, Nederlands, Polski and Čeština**. The selector is in the user menu at the top right and on the login page.

* On the first visit the browser language is used, otherwise German.
* When logged in, the language is stored **per user** and applies on every device.
* Names of connections, variables, databases and views are never translated. If a translation is missing, the English and, as a last resort, the German text appears.
* Notifications have their own language setting. The Windows tray follows the Windows language.

## Contribute a language

Translations are JSON files in `app/static/lang/`: the German original text on the left, the translation on the right.

```sh
python tools/i18n_check.py --new sv   # creates sv.json with the English texts as a template
python tools/i18n_check.py            # reports missing texts and wrong placeholders
```

Placeholders like `{0}` must be kept; `_name` is the language's name in the language itself. Then send a pull request – the new language appears in the selector automatically.
