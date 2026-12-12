# Unterstützte Geräte und Verbindungen

Stand: v0.20.0 (Dezember 2026). Diese Liste zeigt, welche Geräte der Datencollector lesen kann, über welche Schnittstelle und wie weit das geprüft ist.

**Teststand**
* ✅ **Echt im Einsatz:** im eigenen Betrieb an echter Hardware bzw. echtem Dienst bestätigt.
* 🧪 **Testserver:** gegen einen echten Server der jeweiligen Software geprüft (z. B. Mosquitto, OPC-UA-Server, Datenbank-Container) oder gegen eine Nachbildung der Geräte-Schnittstelle nach Herstellerdoku. An echter Hardware ist das noch nicht bestätigt.
* 📄 **Nach Doku:** Registerliste bzw. API aus der Herstellerdokumentation, ohne Gerät geprüft.

Wer ein Gerät erfolgreich (oder erfolglos) betreibt: bitte als Issue melden, dann wird der Teststand hier nachgetragen.

## Steuerungen (SPS) und Industrie

| Gerät | Verbindung | Schnittstelle | Teststand |
|---|---|---|---|
| Siemens S7-1200 (auch G2), S7-1500 | Siemens S7 (S7CommPlus) | TCP 102, optional TLS, symbolisch | ✅ (S7-1214C G2) |
| Siemens S7-300/400, S7-1200/1500 mit PUT/GET | Siemens S7 (PUT/GET, klassisch) | TCP 102, absolute Adressen | 🧪 |
| Jede Modbus-TCP-Steuerung bzw. jedes Modbus-TCP-Gerät | Modbus TCP | TCP 502 | 🧪 |
| Jedes Modbus-RTU-Gerät | Modbus RTU (RS485) | USB-RS485-Adapter oder RS485-zu-TCP | 🧪 |
| OPC-UA-Server (SPS, Leitsysteme, Gateways) | OPC UA | TCP 4840, None/Sign/SignAndEncrypt | 🧪 |
| Netzwerkgeräte (Router, Switches, z. B. UniFi), NAS (Synology), USV, Drucker | SNMP v1/v2c/v3 mit automatischer Erkennung (Ports, Datenrate, CPU, RAM, Temperaturen, USV) | UDP 161 | ✅ (UniFi UDM Pro SE) |

## Gebäudeautomation

| Gerät | Verbindung | Schnittstelle | Teststand |
|---|---|---|---|
| KNX über IP-Schnittstelle (MDT, Weinzierl, Gira, Siemens, ABB …) | KNX (KNXnet/IP), Tunneling UDP/TCP, Gruppenadressen per ETS-Import | UDP/TCP 3671, optional KNX IP Secure | ✅ (MDT SCN-IP000.03, Tunneling UDP) |
| KNX-IP-Router | KNX (KNXnet/IP), Routing | Multicast 224.0.23.12 | 🧪 |

## Wechselrichter und Zähler (PV)

| Gerät | Verbindung | Schnittstelle | Teststand |
|---|---|---|---|
| Fronius Symo/Primo/Gen24/Tauro | Fronius (Solar API) | HTTP, ohne Anmeldung | 🧪 |
| Fronius (Wechselrichter) | Modbus TCP, Vorlage „Fronius (SunSpec Float)“ | TCP 502 | 📄 |
| Fronius Smart Meter | Modbus TCP, Vorlage „Fronius Smart Meter (Unit-ID 200)“ | über den Wechselrichter | 📄 |
| SMA Wechselrichter | Modbus TCP, Vorlage „SMA (Unit-ID 3)“ | TCP 502 | 📄 |
| SolarEdge und andere SunSpec-Geräte | Modbus TCP, Vorlage „SolarEdge / SunSpec Int+SF“ | TCP 502 | 📄 |
| Eastron SDM630 / SDM120 / SDM72 | Modbus RTU oder TCP, Vorlage „Eastron“ | RS485 bzw. Gateway | 📄 |
| Stromzähler mit SML (z. B. EMH, ISKRA, EasyMeter, DZG) | Stromzähler (SML/D0-Lesekopf) | IR-Lesekopf an USB oder TCP | 🧪 |
| Stromzähler mit D0 (IEC 62056-21) | Stromzähler (SML/D0-Lesekopf) | IR-Lesekopf an USB oder TCP | 🧪 |
| WLAN-Lesekopf mit Tasmota (z. B. Hichi, bitShake) | Stromzähler (WLAN-Lesekopf, Tasmota) | HTTP | 🧪 |
| Wasser- und Gaszähler mit ESP32-CAM | Wasser-/Gaszähler (AI-on-the-Edge) | HTTP | 🧪 |

Zählerstände (Strom Bezug/Einspeisung, Wasser, Gas, Wärme) jeder Quelle lassen sich als **Zähler** kennzeichnen: Verbrauch je Stunde/Tag/Woche/Monat/Jahr als Balken, Überlauf, Zählertausch und Ausreißer werden ausgeglichen (siehe README, *Zähler*). Leseköpfe und AI-on-the-Edge sind beim Variablen-Suchen schon vorbelegt.

## Wallboxen und Laden

| Gerät | Verbindung | Schnittstelle | Teststand |
|---|---|---|---|
| KEBA KeContact P20/P30 c- und x-Serie | KEBA Wallbox (UDP) | UDP 7090 | 🧪 |
| KEBA P30 x-Serie / P40 | Modbus TCP, Vorlage „KEBA“ | TCP 502, Unit-ID 255 | 📄 |
| go-e Charger (HOMEfix, HOME+, Gemini) | go-e Charger | HTTP API v1/v2 | 🧪 |
| Alfen Eve | Modbus TCP, Vorlage „Alfen Eve“ | TCP 502 | 📄 |
| Phoenix Contact / Wallbe | Modbus TCP, Vorlage „Phoenix Contact / Wallbe“ | TCP 502 | 📄 |
| Webasto Unite / Vestel EVC04 | Modbus TCP, Vorlage „Webasto Unite / Vestel“ | TCP 502 | 📄 |
| Webasto Next | Modbus TCP, Vorlage „Webasto Next“ | TCP 502 | 📄 |
| Mennekes AMTRON Compact 2.0s | Modbus TCP, Vorlage „Mennekes“ | TCP 502 | 📄 |
| openWB | MQTT (openWB-Broker) | MQTT | 📄 |
| evcc (alle von evcc unterstützten Wallboxen, Fahrzeuge, Zähler) | evcc | HTTP API | 🧪 |
| ABL, Easee und weitere | über evcc | HTTP API | 📄 |

## Smart Home und Gateways

| Gerät | Verbindung | Schnittstelle | Teststand |
|---|---|---|---|
| Shelly (Gen1, Gen2/Plus/Pro) | Shelly | HTTP | 🧪 |
| Tasmota-Geräte | Tasmota | HTTP | 🧪 |
| Home Assistant (alle Entitäten) | Home Assistant | REST API mit Token | 🧪 |
| IP-Symcon (alle Variablen) | IP-Symcon | JSON-RPC | 🧪 |
| Alles mit MQTT (Zigbee2MQTT, ioBroker, Node-RED, ESPHome …) | MQTT | MQTT, optional TLS | ✅ |
| Alles mit JSON-Schnittstelle | HTTP/REST (JSON) | HTTP(S), Basic/Digest/Token | 🧪 |

## Datenbanken als Quelle

| Datenbank | Verbindung | Teststand |
|---|---|---|
| Microsoft SQL Server | SQL-Abfrage (nur lesen) | 🧪 |
| MariaDB / MySQL | SQL-Abfrage (nur lesen) | 🧪 |
| PostgreSQL | SQL-Abfrage (nur lesen) | 🧪 |
| Simulator (Testwerte) | Simulator | ✅ |

## Ziele (wohin geschrieben wird)

| Datenbank | Teststand |
|---|---|
| InfluxDB 2.x | ✅ (Unraid, InfluxDB 2.10) |
| Microsoft SQL Server | 🧪 (Zeilen- und Spaltenformat, eine oder mehrere Tabellen) |
| MariaDB / MySQL | 🧪 |
| PostgreSQL | 🧪 |

## In Arbeit bzw. geplant

| Gerät / Schnittstelle | Geplant als |
|---|---|
| Huawei SUN2000, Kostal, Victron, Growatt, GoodWe, Sungrow, SolaX | Modbus-Vorlagen für Wechselrichter |
| Lambda, iDM, Stiebel Eltron, Nibe, Ochsner | Modbus-Vorlagen für Wärmepumpen |
| Viessmann, Vaillant, Daikin | wird geprüft (teils nur Cloud bzw. eigenes Protokoll) |
| BACnet/IP | eigene Verbindung |
| EtherNet/IP (Allen-Bradley u. a.) | eigene Verbindung |

Geräte ohne eigene Vorlage lassen sich meist trotzdem anbinden: mit **Modbus TCP/RTU** und der Registerliste des Herstellers, per **MQTT** oder **HTTP/REST (JSON)**.
