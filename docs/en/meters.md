# Meters: electricity, water, gas, heat

![Consumption per day](../img/consumption.png)

For meter readings from reading heads, AI-on-the-Edge, Modbus meters, smart meters or wallbox energy counters.

## Setup

1. Variable **Edit → Meter**: *meter type* (electricity – import, electricity – export, water, gas, heat, other) and *unit* (kWh, m³, l …).
   With **Search variables**, reading heads (OBIS 1.8.x = import, 2.8.x = export, Tasmota `Total_in`/`Total_out`) and AI-on-the-Edge (water, m³) are already preset.
2. In tab **History** choose **Consumption per hour / day / week / month / year** at the top.
3. **Reference date** (MM-DD) for the annual consumption, e.g. `10-01` if your grid operator reads the meter on 1 October.

## Consumption bars

* Consumption per period (local time, time zone `TZ`) = reading at the end − reading at the start.
* Import and export ticked together (*Each variable its own chart* off) appear as a pair of bars.
* On hover: consumption and readings at start and end. Below the chart a **table** with total and all readings (reading on the first of the month, reference date …). *CSV* exports it.
* Also works with variables not marked as meters and with data already in the database.
* Saved as a view (*Display: consumption per …*), viewers see the bars too.

## Cleaning the meter reading

For variables marked as meters the collector cleans the reading before writing:

| Case | Behaviour |
|---|---|
| 0 value (typical read error) | dropped (can be turned off) |
| small step backwards (rounding) | ignored, reading stays |
| **Overflow at** (e.g. `65536` = 16 bit, `4294967296` = 32 bit, `100000` = 5 digits) | stored reading continues past the limit |
| large step back or jump above *Max. consumption per hour* | taken over only after 3 consistent values (**meter replacement**), then the reading continues seamlessly; single outliers are dropped |

* The variable list then shows the raw value ("meter shows …") and the last event.
* *Restart cleaning* in the variable dialog resets the state (e.g. after a wrong detection).
* Without overflow/replacement the stored reading is identical to the meter. The state survives restarts.

## Tips

* Log meter readings with *Write: every poll* or *only on change* with a short *write at the latest*.
* SML often delivers Wh: factor `0.001` and unit kWh.
* The factor is already included in *Overflow at* (give the value after the factor).
