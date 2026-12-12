# KNX

Echt getestet mit MDT SCN-IP000.03 (Tunneling UDP). Verbindungstyp **KNX (KNXnet/IP)** über eine KNX-IP-Schnittstelle oder einen KNX-IP-Router. Es wird **nie auf den Bus geschrieben**, nur gelesen (Leseanfragen, max. 20 Telegramme/s).

## Verbindungsart

* *Tunneling (UDP)* für die meisten IP-Schnittstellen (MDT, Weinzierl, Gira, Siemens …).
* *Tunneling (TCP)* für neuere Schnittstellen und KNX Secure.
* *Routing (Multicast)* für IP-Router. Unter Docker nur mit Netzwerktyp `host`.
* *Automatisch* sucht eine Schnittstelle im Netz (Multicast, unter Docker nur im `host`-Netz). Ist eine IP eingetragen, wird direkt per Tunneling verbunden.

**Unraid/Docker im Bridge-Netz:** *Tunneling (UDP)* mit der IP der Schnittstelle. Der NAT-Modus (Route Back) wird automatisch eingeschaltet. Ältere Schnittstellen (z. B. MDT SCN-IP000.03) haben nur **einen Tunnel** – ist er durch ETS, Visualisierung oder Home Assistant belegt, lehnt die Schnittstelle ab.

## Variablen

* **Gruppenadresse** (z. B. `1/2/3`) und **DPT** wie in der ETS: 9.001 Temperatur, 14.056 Leistung, 13.013 Energie kWh, 1.001 Schalten. *auto* rät nur aus der Telegrammlänge.
* Der Collector hört alle Gruppentelegramme mit und schreibt je Zyklus den letzten Wert (oder nur bei neuen Telegrammen).
* *Leseanfragen senden*: „nur beim Start“ (Standard) holt fehlende Werte einmal, „jeder Zyklus“ fragt regelmäßig (Bus-Last!). Antworten kommen nur von Objekten mit Lese-Flag.
* **Suchen** hört 20 s am Bus mit und listet alle gesehenen Gruppenadressen mit Wert und vermutetem DPT.

## ETS-Import

Knopf **ETS-Import** bei der KNX-Verbindung: Projektdatei `.knxproj` (ETS 5/6, auch mit Projektpasswort) oder Gruppenadressen-Export als XML/CSV. Alle Gruppenadressen erscheinen mit Namen, nach Haupt- und Mittelgruppe sortiert und mit DPT. Ganze Gruppen lassen sich mit einem Häkchen auswählen, auf- und zuklappen und filtern. Die Datei wird nur gelesen und nicht gespeichert (max. 60 MB).

## KNX IP Secure

Keyring (`.knxkeys`) aus der ETS exportieren, in den Datenordner legen (z. B. `/data/haus.knxkeys`), Pfad und Keyring-Passwort eintragen.

## Einstellungen

<!-- AUTO:conn:knx -->
**KNX (KNXnet/IP)** – KNX über eine IP-Schnittstelle (Tunneling) oder einen IP-Router (Routing). Liest Gruppenadressen mit Datenpunkttyp (DPT) durch Mithören und optionale Leseanfragen; schreibt nichts auf den Bus.

**Variablen suchen** wird unterstützt.

*Einstellungen der Verbindung*

| Feld | Standard | Hinweis |
|---|---|---|
| Verbindungsart | `Tunneling (UDP)` | Tunneling (UDP): KNX-IP-Schnittstellen wie MDT SCN-IP000, Weinzierl, Gira (empfohlen). TCP nur bei neueren Geräten/KNX Secure. Routing: KNX-IP-Router per Multicast (Docker: Netzwerk 'host' nötig). · Auswahl: `Tunneling (UDP)`, `Tunneling (TCP)`, `Routing (Multicast)`, `Automatisch (Schnittstelle suchen)` |
| Schnittstelle / Router (IP) |  | IP der KNX-IP-Schnittstelle. Leer nur bei Routing oder automatischer Suche (Suche geht nicht im Docker-Bridge-Netz). |
| Port | `3671` |  |
| Eigene IP (optional) |  | Nur bei mehreren Netzwerkkarten bzw. für Routing |
| NAT / Route Back | `automatisch` | Automatisch: an, wenn der Collector im Docker-Bridge-Netz läuft (z. B. Unraid). Die Schnittstelle antwortet dann an die Absender-Adresse. Nur bei Tunneling UDP relevant. · Auswahl: `automatisch`, `an`, `aus` |
| Physikalische Adresse (optional) |  | z. B. 1.1.250 (Routing). Tunneling: leer = von der Schnittstelle |
| KNX IP Secure | `aus` | Keyring-Datei (.knxkeys) aus der ETS exportieren und in den Datenordner legen · Auswahl: `aus`, `KNX IP Secure (Keyring-Datei)` |
| Keyring-Datei |  | z. B. /data/haus.knxkeys |
| Keyring-Passwort |  | 🔒 wird nie angezeigt oder exportiert |
| Leseanfragen senden | `nur beim Start` | Nur Gruppenadressen mit gesetztem Lese-Flag antworten. 'jeder Zyklus' belastet den Bus: Intervall nicht zu kurz wählen. · Auswahl: `nur beim Start`, `jeder Zyklus`, `nie (nur mithören)` |
| KNX-Werte schreiben | `jeder Zyklus` | 'jeder Zyklus': letzter Wert in jedem Intervall. 'nur neue Telegramme': nur wenn seitdem ein Telegramm kam. · Auswahl: `jeder Zyklus`, `nur neue Telegramme` |
| Suchen: Mithören (s) | `20` | So lange werden Telegramme gesammelt |

*Einstellungen je Variable*

| Feld | Standard | Hinweis |
|---|---|---|
| Gruppenadresse (Pflichtfeld) |  | z. B. 1/2/3 (3-stufig), 1/234 (2-stufig) oder 2563 |
| Datenpunkttyp (DPT) | `auto` | Wie in der ETS. 'auto' rät aus der Länge (2 Byte = 9.xxx, 4 Byte = 14.xxx) – besser genau angeben. · Auswahl: `auto`, `1.001 Schalten (Ein/Aus)`, `1.002 Bool`, `1.009 Offen/Geschlossen`, `1.019 Fenster/Tür`, `5.001 Prozent (0-100 %)`, `5.003 Winkel (°)`, `5.004 Prozent (0-255)`, `5.010 Zähler (0-255)`, `6.010 Zähler (-128..127)`, `7.001 Impulse (16 bit)`, `7.012 Strom (mA)`, `8.001 Impulse (±16 bit)`, `9.001 Temperatur (°C)`, `9.002 Temperaturdifferenz (K)`, `9.004 Helligkeit (Lux)`, `9.005 Windgeschwindigkeit (m/s)`, `9.006 Luftdruck (Pa)`, `9.007 Luftfeuchte (%)`, `9.008 Luftqualität (ppm)`, `9.020 Spannung (mV)`, `9.021 Strom (mA)`, `9.024 Leistung (kW)`, `9.025 Volumenstrom (l/h)`, `12.001 Zähler (32 bit)`, `13.001 Zähler (±32 bit)`, `13.010 Wirkenergie (Wh)`, `13.013 Wirkenergie (kWh)`, `14.019 Strom (A)`, `14.027 Spannung (V)`, `14.033 Frequenz (Hz)`, `14.056 Leistung (W)`, `14.068 Temperatur (°C, 4 Byte)`, `14.076 Volumen (m³)`, `16.000 Text (ASCII)`, `16.001 Text (Latin-1)`, `17.001 Szenennummer`, `20.102 Heizbetriebsart`, `232.600 RGB-Farbe` |
| Max. Alter (s) |  | Ältere Werte nicht schreiben. Leer = egal. |
<!-- /AUTO -->

## Fehlerbehebung

| Meldung / Verhalten | Ursache und Lösung |
|---|---|
| Keine freie Verbindung / abgelehnt | Tunnel belegt (ETS, Visualisierung). Anderes Programm trennen oder Schnittstelle mit mehr Tunneln. |
| Verbunden, aber keine Werte | Lese-Flag fehlt und kein Telegramm seit Start → warten oder „jeder Zyklus“. |
| Unsinnige Werte | DPT falsch – aus der ETS übernehmen. |
| Docker: Routing/Automatisch findet nichts | Multicast geht nur im Netzwerk `host`. Tunneling mit IP verwenden. |
