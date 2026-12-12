# Writing and buffer

## Write only on change

By default every value read is written. In the connection you can choose **Write: only on change**:

* **Deadband:** a value is only written once it differs from the last written value by *more* than this amount (e.g. `0.5` for 0.5 °C). `0` = every change.
* **Write at the latest after (s):** forced write even without a change (default 600 s) so charts have no gaps. `0` = never.
* Each variable can override this (e.g. meter readings always, temperatures only on change). The interface still shows every value read.

## Factor and offset

What is stored is `raw value × factor + offset`. Example: meter in Wh, wanted kWh → factor `0.001`. For structs/JSON the factor applies to every numeric field.

> Up to version 0.21 the factor was accidentally applied twice to single values when writing (the display was correct). This is fixed in 0.22.0; older data with factor ≠ 1 is scaled wrongly accordingly.

## Buffer when a database is down

If a database fails, the collector buffers for exactly that database and writes everything once it is reachable again.

* After 30 s of downtime (or from 20,000 waiting values) the buffer moves to disk (`/data/puffer/`, on Windows in the data folder) and survives a restart.
* Size per database in tab **Databases → Buffer on failure**, default **3 GB** (≈ 24 million values). Example: 100 variables every second = 4.3 million values in 12 h ≈ 560 MB.
* When the buffer is full, the oldest values are dropped. From the set fill level (default 80 %) a [notification](notifications.md) is sent.

## Bulk changes and CSV

* **Several connections:** *Select multiple* → tick connections → **Start**, **Stop**, **Delete** or **Edit …** (interval, measurement, tags, write mode, target databases). Only filled-in fields are changed.
* **Several variables:** tick them on the left → **Enable**, **Disable**, **Delete** or **Edit together …** (factor, offset, measurement, tags, write mode, data type …).
* **Export / import CSV:** variable list as CSV (`;`, opens in Excel). Existing names are updated, new ones created. Columns: `name`, `enabled`, `scale`, `offset`, `measurement`, `tags`, `schreiben`, `totzone`, `spaetestens_s` and the parameters of the connection type. This also lets you copy variables between connections.

## Backup

Tab **Backup**: *Export* saves the whole configuration as JSON (without passwords, tokens and HTTP headers), *Import* reads it back (e.g. from the Docker container into the Windows program). Enter passwords again afterwards.
