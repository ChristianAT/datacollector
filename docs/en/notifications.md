# Notifications

Tab **Notifications**: create channels and check them with *Test*.

| Channel | What you need |
|---|---|
| Email (SMTP) | server, port, user, password, sender, recipient |
| Pushover | user key and app token |
| Telegram | bot token (via @BotFather) and chat ID |
| ntfy | server (e.g. `https://ntfy.sh`) and topic |
| Gotify | server URL and app token |
| Discord | webhook URL |
| Apprise URL | any [Apprise URL](https://github.com/caronc/apprise/wiki) (over 100 services) |

## When is a notification sent?

* A **started connection** or **active database** has been failing for longer than the set time (default 5 min). Short glitches that recover by themselves trigger nothing.
* A **buffer** is above the warning threshold.
* A **new version** is available (if the update check is on).
* Optional: a **reminder** every x hours while the fault lasts, and an **all-clear** once it works again.

The **language of the messages** is set in the same tab, independently of the interface language.
