# Zähler: Strom, Wasser, Gas, Wärme

![Verbrauch je Tag](../img/consumption.png)

Für Zählerstände aus Leseköpfen, AI-on-the-Edge, Modbus-Zählern, Smart Metern oder Wallbox-Energiezählern.

## Einrichten

1. Variable **Bearbeiten → Zähler**: *Zählerart* (Strom – Bezug, Strom – Einspeisung, Wasser, Gas, Wärme, sonstiger) und *Einheit* (kWh, m³, l …).
   Beim **Variablen suchen** sind Leseköpfe (OBIS 1.8.x = Bezug, 2.8.x = Einspeisung, Tasmota `Total_in`/`Total_out`) und AI-on-the-Edge (Wasser, m³) schon vorbelegt.
2. Im Reiter **Verlauf** oben **Verbrauch je Stunde / Tag / Woche / Monat / Jahr** wählen.
3. **Stichtag** (MM-TT) für den Jahresverbrauch, z. B. `10-01`, wenn der Netzbetreiber am 1. Oktober abliest.

## Verbrauchsbalken

* Verbrauch je Zeitraum (Ortszeit, Zeitzone `TZ`) = Zählerstand am Ende − Zählerstand am Beginn.
* Bezug und Einspeisung zusammen angehakt (*Jede Variable eigenes Diagramm* aus) erscheinen als Balkenpaar.
* Beim Überfahren: Verbrauch und Zählerstand am Beginn und Ende. Darunter eine **Tabelle** mit Summe und allen Zählerständen (Ablesung zum Monatsersten, Stichtag …). *CSV* exportiert sie.
* Funktioniert auch mit Variablen ohne Zähler-Kennzeichnung und mit Daten, die schon in der Datenbank liegen.
* Als Ansicht gespeichert (*Darstellung: Verbrauch je …*) sehen auch Betrachter die Balken.

## Bereinigung des Zählerstands

Als Zähler gekennzeichnet bereinigt der Collector den Stand vor dem Schreiben:

| Fall | Verhalten |
|---|---|
| 0-Wert (typischer Lesefehler) | verworfen (abschaltbar) |
| kleines Rückwärtslaufen (Rundung) | ignoriert, Stand bleibt |
| **Überlauf bei** (z. B. `65536` = 16 Bit, `4294967296` = 32 Bit, `100000` = 5 Stellen) | gespeicherter Stand läuft über die Grenze weiter |
| großer Rücksprung oder Sprung über *Max. Verbrauch pro Stunde* | erst nach 3 passenden Werten übernommen (**Zählertausch**), dann läuft der Stand nahtlos weiter; einzelne Ausreißer werden verworfen |

* In der Variablenliste stehen dann der Rohwert („Zähler zeigt …“) und das letzte Ereignis.
* *Bereinigung neu beginnen* im Variablen-Dialog setzt den Zustand zurück (z. B. nach falscher Erkennung).
* Ohne Überlauf/Tausch ist der gespeicherte Stand identisch mit dem Zähler. Der Zustand bleibt über Neustarts erhalten.

## Tipps

* Zählerstände am besten mit *Schreiben: jede Abfrage* oder *nur bei Änderung* mit kurzem *Spätestens schreiben* loggen.
* SML liefert oft Wh: Faktor `0.001` und Einheit kWh.
* Faktor ist im *Überlauf bei* schon eingerechnet (Wert nach Faktor angeben).
