# KNX

Tested on real hardware with an MDT SCN-IP000.03 (tunneling UDP). Connection type **KNX (KNXnet/IP)** through a KNX IP interface or KNX IP router. The collector **never writes to the bus**, it only reads (read requests, max. 20 telegrams/s).

## Connection type

* *Tunneling (UDP)* for most IP interfaces (MDT, Weinzierl, Gira, Siemens …).
* *Tunneling (TCP)* for newer interfaces and KNX Secure.
* *Routing (multicast)* for IP routers. Under Docker only with network type `host`.
* *Automatic* searches for an interface on the network (multicast, under Docker only in the `host` network). If an IP is entered, it connects directly via tunneling.

**Unraid/Docker in bridge network:** *Tunneling (UDP)* with the IP of the interface. NAT mode (route back) is switched on automatically. Older interfaces (e.g. MDT SCN-IP000.03) have only **one tunnel** – if ETS, a visualisation or Home Assistant is using it, the interface refuses.

## Variables

* **Group address** (e.g. `1/2/3`) and **DPT** as in ETS: 9.001 temperature, 14.056 power, 13.013 energy kWh, 1.001 switch. *auto* only guesses from the telegram length.
* The collector listens to all group telegrams and writes the latest value per cycle (or only on new telegrams).
* *Send read requests*: "only at start" (default) fetches missing values once, "every cycle" asks regularly (bus load!). Only objects with the read flag answer.
* **Search** listens to the bus for 20 s and lists every group address seen, with value and guessed DPT.

## ETS import

Button **ETS import** on the KNX connection: project file `.knxproj` (ETS 5/6, also with project password) or a group address export as XML/CSV. All group addresses appear with names, sorted by main and middle group and with DPT. Whole groups can be selected with one tick, expanded, collapsed and filtered. The file is only read and not stored (max. 60 MB).

## KNX IP Secure

Export the keyring (`.knxkeys`) from ETS, put it into the data folder (e.g. `/data/house.knxkeys`) and enter the path and keyring password.

## Settings

<!-- AUTO:conn:knx -->
**KNX (KNXnet/IP)** – KNX via an IP interface (tunneling) or an IP router (routing). Reads group addresses with datapoint type (DPT) by listening and optional read requests; writes nothing to the bus.

**Search variables** is supported.

*Connection settings*

| Field | Default | Notes |
|---|---|---|
| Connection type | `Tunneling (UDP)` | Tunneling (UDP): KNX IP interfaces like MDT SCN-IP000, Weinzierl, Gira (recommended). TCP only for newer devices/KNX Secure. Routing: KNX IP router via multicast (Docker: network 'host' required). · Options: `Tunneling (UDP)`, `Tunneling (TCP)`, `Routing (multicast)`, `Automatic (search for interface)` |
| Interface / router (IP) |  | IP of the KNX IP interface. Empty only for routing or automatic search (search does not work in a Docker bridge network). |
| Port | `3671` |  |
| Own IP (optional) |  | Only with several network cards or for routing |
| NAT / Route Back | `automatic` | Automatic: on if the collector runs in a Docker bridge network (e.g. Unraid). The interface then answers to the sender address. Only relevant for tunneling UDP. · Options: `automatic`, `on`, `off` |
| Individual address (optional) |  | e.g. 1.1.250 (routing). Tunneling: empty = from the interface |
| KNX IP Secure | `off` | Export the keyring file (.knxkeys) from ETS and put it into the data folder · Options: `off`, `KNX IP Secure (keyring file)` |
| Keyring file |  | e.g. /data/haus.knxkeys |
| Keyring password |  | 🔒 never shown or exported |
| Send read requests | `only at start` | Only group addresses with the read flag set answer. 'every cycle' loads the bus: do not choose too short an interval. · Options: `only at start`, `every cycle`, `never (listen only)` |
| Write KNX values | `every cycle` | 'every cycle': last value in every interval. 'only new telegrams': only if a telegram arrived since then. · Options: `every cycle`, `only new telegrams` |
| Search: listen (s) | `20` | Telegrams are collected for this long |

*Settings per variable*

| Field | Default | Notes |
|---|---|---|
| Group address (required) |  | e.g. 1/2/3 (3-level), 1/234 (2-level) or 2563 |
| Datapoint type (DPT) | `auto` | As in ETS. 'auto' guesses from the length (2 byte = 9.xxx, 4 byte = 14.xxx) – better specify exactly. · Options: `auto`, `1.001 Switch (on/off)`, `1.002 Bool`, `1.009 Open/closed`, `1.019 Window/door`, `5.001 Percent (0-100 %)`, `5.003 Angle (°)`, `5.004 Percent (0-255)`, `5.010 Counter (0-255)`, `6.010 Counter (-128..127)`, `7.001 Pulses (16 bit)`, `7.012 Current (mA)`, `8.001 Pulses (±16 bit)`, `9.001 Temperature (°C)`, `9.002 Temperature difference (K)`, `9.004 Brightness (lux)`, `9.005 Wind speed (m/s)`, `9.006 Air pressure (Pa)`, `9.007 Humidity (%)`, `9.008 Air quality (ppm)`, `9.020 Voltage (mV)`, `9.021 Current (mA)`, `9.024 Power (kW)`, `9.025 Volume flow (l/h)`, `12.001 Counter (32 bit)`, `13.001 Counter (±32 bit)`, `13.010 Active energy (Wh)`, `13.013 Active energy (kWh)`, `14.019 Current (A)`, `14.027 Voltage (V)`, `14.033 Frequency (Hz)`, `14.056 Power (W)`, `14.068 Temperature (°C, 4 byte)`, `14.076 Volume (m³)`, `16.000 Text (ASCII)`, `16.001 Text (Latin-1)`, `17.001 Scene number`, `20.102 Heating mode`, `232.600 RGB colour` |
| Max. age (s) |  | Do not write older values. Empty = any. |
<!-- /AUTO -->

## Troubleshooting

| Message / behaviour | Cause and fix |
|---|---|
| No free connection / refused | Tunnel in use (ETS, visualisation). Disconnect the other program or use an interface with more tunnels. |
| Connected but no values | No read flag and no telegram since start → wait or use "every cycle". |
| Nonsense values | Wrong DPT – take it from ETS. |
| Docker: routing/automatic finds nothing | Multicast only works in the `host` network. Use tunneling with an IP. |
