"""Gerätevorlagen für Modbus TCP/RTU.

Adressen sind Protokoll-Adressen (0-basiert, so wie sie auf dem Bus übertragen werden).
Beim Übernehmen werden sie an die Adressierung der Verbindung angepasst.
Felder: (Name, Beschreibung, Registertyp, Adresse, Datentyp, Faktor, SF-Register, Ungültig-Wert, Unit-ID)
"""
HR, IR = "Holding Register (FC3)", "Input Register (FC4)"

# SMA Sunny Boy / Tripower (SMA-Modbus, Unit-ID 3). FIX1 = 0,1, FIX2 = 0,01, FIX3 = 0,001
_S32, _U32, _U64 = "0x80000000", "0xFFFFFFFF", "0xFFFFFFFFFFFFFFFF"
SMA = [
    ("ac_leistung", "AC-Leistung gesamt [W]", HR, 30775, "INT32", 1, None, _S32, 3),
    ("ertrag_gesamt", "Gesamtertrag [Wh]", HR, 30529, "UINT32", 1, None, _U32, 3),
    ("ertrag_tag", "Tagesertrag [Wh]", HR, 30535, "UINT32", 1, None, _U32, 3),
    ("spannung_l1", "Netzspannung L1 [V]", HR, 30783, "UINT32", 0.01, None, _U32, 3),
    ("spannung_l2", "Netzspannung L2 [V]", HR, 30785, "UINT32", 0.01, None, _U32, 3),
    ("spannung_l3", "Netzspannung L3 [V]", HR, 30787, "UINT32", 0.01, None, _U32, 3),
    ("frequenz", "Netzfrequenz [Hz]", HR, 30803, "UINT32", 0.01, None, _U32, 3),
    ("strom_l1", "Netzstrom L1 [A]", HR, 30977, "INT32", 0.001, None, _S32, 3),
    ("dc_a_strom", "DC-Eingang A Strom [A]", HR, 30769, "INT32", 0.001, None, _S32, 3),
    ("dc_a_spannung", "DC-Eingang A Spannung [V]", HR, 30771, "INT32", 0.01, None, _S32, 3),
    ("dc_a_leistung", "DC-Eingang A Leistung [W]", HR, 30773, "INT32", 1, None, _S32, 3),
    ("dc_b_strom", "DC-Eingang B Strom [A]", HR, 30957, "INT32", 0.001, None, _S32, 3),
    ("dc_b_spannung", "DC-Eingang B Spannung [V]", HR, 30959, "INT32", 0.01, None, _S32, 3),
    ("dc_b_leistung", "DC-Eingang B Leistung [W]", HR, 30961, "INT32", 1, None, _S32, 3),
    ("temperatur", "Innentemperatur [°C]", HR, 30953, "INT32", 0.1, None, _S32, 3),
    ("status", "Zustand (307 = Ok, 455 = Warnung, 35 = Fehler, 303 = Aus)", HR, 30201, "UINT32", 1, None, _U32, 3),
]

# Fronius Symo/Primo/Gen24 – SunSpec "float" (Modell 111–113, Unit-ID 1).
FRONIUS = [(n, l, HR, a, "FLOAT32", 1, None, None, None) for n, l, a in [
    ("ac_strom", "AC-Strom gesamt [A]", 40071),
    ("strom_l1", "AC-Strom L1 [A]", 40073), ("strom_l2", "AC-Strom L2 [A]", 40075), ("strom_l3", "AC-Strom L3 [A]", 40077),
    ("spannung_l1", "Spannung L1-N [V]", 40085), ("spannung_l2", "Spannung L2-N [V]", 40087),
    ("spannung_l3", "Spannung L3-N [V]", 40089),
    ("ac_leistung", "AC-Leistung [W]", 40091), ("frequenz", "Netzfrequenz [Hz]", 40093),
    ("scheinleistung", "Scheinleistung [VA]", 40095), ("blindleistung", "Blindleistung [var]", 40097),
    ("leistungsfaktor", "Leistungsfaktor [%]", 40099), ("ertrag_gesamt", "Gesamtertrag [Wh]", 40101),
    ("dc_strom", "DC-Strom [A]", 40103), ("dc_spannung", "DC-Spannung [V]", 40105), ("dc_leistung", "DC-Leistung [W]", 40107),
    ("temperatur", "Temperatur Gehäuse [°C]", 40109),
]] + [("status", "Betriebszustand (SunSpec: 4 = Einspeisung)", HR, 40117, "UINT16", 1, None, "0xFFFF", None)]

# SolarEdge und andere SunSpec-Wechselrichter mit Integer + Skalierungsfaktor (Modell 101–103, Unit-ID 1).
_I16, _U16 = "0x8000", "0xFFFF"
SUNSPEC_INT = [
    ("ac_strom", "AC-Strom gesamt [A]", HR, 40071, "UINT16", 1, 40075, _U16, None),
    ("strom_l1", "AC-Strom L1 [A]", HR, 40072, "UINT16", 1, 40075, _U16, None),
    ("strom_l2", "AC-Strom L2 [A]", HR, 40073, "UINT16", 1, 40075, _U16, None),
    ("strom_l3", "AC-Strom L3 [A]", HR, 40074, "UINT16", 1, 40075, _U16, None),
    ("spannung_l1", "Spannung L1-N [V]", HR, 40079, "UINT16", 1, 40082, _U16, None),
    ("spannung_l2", "Spannung L2-N [V]", HR, 40080, "UINT16", 1, 40082, _U16, None),
    ("spannung_l3", "Spannung L3-N [V]", HR, 40081, "UINT16", 1, 40082, _U16, None),
    ("ac_leistung", "AC-Leistung [W]", HR, 40083, "INT16", 1, 40084, _I16, None),
    ("frequenz", "Netzfrequenz [Hz]", HR, 40085, "UINT16", 1, 40086, _U16, None),
    ("scheinleistung", "Scheinleistung [VA]", HR, 40087, "INT16", 1, 40088, _I16, None),
    ("blindleistung", "Blindleistung [var]", HR, 40089, "INT16", 1, 40090, _I16, None),
    ("leistungsfaktor", "Leistungsfaktor [%]", HR, 40091, "INT16", 1, 40092, _I16, None),
    ("ertrag_gesamt", "Gesamtertrag [Wh]", HR, 40093, "UINT32", 1, 40095, None, None),
    ("dc_strom", "DC-Strom [A]", HR, 40096, "UINT16", 1, 40097, _U16, None),
    ("dc_spannung", "DC-Spannung [V]", HR, 40098, "UINT16", 1, 40099, _U16, None),
    ("dc_leistung", "DC-Leistung [W]", HR, 40100, "INT16", 1, 40101, _I16, None),
    ("temperatur", "Kühlkörpertemperatur [°C]", HR, 40103, "INT16", 1, 40106, _I16, None),
    ("status", "Betriebszustand (4 = Einspeisung)", HR, 40107, "UINT16", 1, None, _U16, None),
]

# Eastron SDM630 / SDM120 / SDM72 (meist RS485, Input-Register, FLOAT32).
SDM = [(n, l, IR, a, "FLOAT32", 1, None, None, None) for n, l, a in [
    ("spannung_l1", "Spannung L1 [V]", 0), ("spannung_l2", "Spannung L2 [V]", 2), ("spannung_l3", "Spannung L3 [V]", 4),
    ("strom_l1", "Strom L1 [A]", 6), ("strom_l2", "Strom L2 [A]", 8), ("strom_l3", "Strom L3 [A]", 10),
    ("leistung_l1", "Leistung L1 [W]", 12), ("leistung_l2", "Leistung L2 [W]", 14), ("leistung_l3", "Leistung L3 [W]", 16),
    ("leistung", "Leistung gesamt [W]", 52), ("frequenz", "Frequenz [Hz]", 70),
    ("bezug_kwh", "Bezug gesamt [kWh]", 72), ("einspeisung_kwh", "Einspeisung gesamt [kWh]", 74),
    ("energie_kwh", "Energie gesamt [kWh]", 342),
]]

# Fronius Smart Meter am Wechselrichter (SunSpec Float Modell 213, Unit-ID 200; Abfrage über den Wechselrichter).
FRONIUS_METER = [(n, l, HR, a, "FLOAT32", 1, None, None, 200) for n, l, a in [
    ("strom", "Strom gesamt [A]", 40071),
    ("strom_l1", "Strom L1 [A]", 40073), ("strom_l2", "Strom L2 [A]", 40075), ("strom_l3", "Strom L3 [A]", 40077),
    ("spannung_l1", "Spannung L1-N [V]", 40081), ("spannung_l2", "Spannung L2-N [V]", 40083),
    ("spannung_l3", "Spannung L3-N [V]", 40085), ("frequenz", "Frequenz [Hz]", 40095),
    ("leistung", "Wirkleistung gesamt [W] (Vorzeichen je nach Einbauort prüfen)", 40097),
    ("leistung_l1", "Wirkleistung L1 [W]", 40099), ("leistung_l2", "Wirkleistung L2 [W]", 40101),
    ("leistung_l3", "Wirkleistung L3 [W]", 40103), ("scheinleistung", "Scheinleistung [VA]", 40105),
    ("blindleistung", "Blindleistung [var]", 40113), ("leistungsfaktor", "Leistungsfaktor", 40121),
    ("energie_export", "Energie exportiert [Wh]", 40129), ("energie_import", "Energie importiert [Wh]", 40137),
]]

# KEBA KeContact P30 x-Serie / P40 über Modbus TCP (Unit-ID 255, Port 502, alle Werte UINT32).
KEBA = [(n, l, HR, a, "UINT32", f, None, None, 255) for n, l, a, f in [
    ("ladezustand", "Ladezustand (0 Start, 1 nicht bereit, 2 bereit, 3 lädt, 4 Fehler, 5 unterbrochen)", 1000, 1),
    ("kabelzustand", "Kabelzustand (7 = Fahrzeug gesteckt und verriegelt)", 1004, 1),
    ("fehlercode", "Fehlercode", 1006, 1),
    ("strom_l1", "Ladestrom L1 [A]", 1008, 0.001), ("strom_l2", "Ladestrom L2 [A]", 1010, 0.001),
    ("strom_l3", "Ladestrom L3 [A]", 1012, 0.001),
    ("leistung", "Ladeleistung [W]", 1020, 0.001),
    ("energie_gesamt", "Energie gesamt [kWh]", 1036, 0.0001),
    ("spannung_l1", "Spannung L1 [V]", 1040, 1), ("spannung_l2", "Spannung L2 [V]", 1042, 1),
    ("spannung_l3", "Spannung L3 [V]", 1044, 1),
    ("leistungsfaktor", "Leistungsfaktor [%]", 1046, 0.1),
    ("max_strom", "Vorgabe Ladestrom [A]", 1100, 0.001),
    ("energie_sitzung", "Energie aktuelle Ladung [kWh]", 1502, 0.0001),
]]

# --- Wallboxen (Register laut Herstellerdokumentation; Quelle u. a. evcc) ---
# Alfen Eve (Modbus-TCP-Lizenz „Active Load Balancing“ nötig), Ladepunkt = Unit-ID 1, Float32
ALFEN = [(n, l, HR, a, t, f, None, None, 1) for n, l, a, t, f in [
    ("spannung_l1", "Spannung L1 [V]", 306, "FLOAT32", 1), ("spannung_l2", "Spannung L2 [V]", 308, "FLOAT32", 1),
    ("spannung_l3", "Spannung L3 [V]", 310, "FLOAT32", 1),
    ("strom_l1", "Strom L1 [A]", 320, "FLOAT32", 1), ("strom_l2", "Strom L2 [A]", 322, "FLOAT32", 1),
    ("strom_l3", "Strom L3 [A]", 324, "FLOAT32", 1),
    ("leistung", "Ladeleistung [W]", 344, "FLOAT32", 1),
    ("energie_gesamt", "Energie gesamt [kWh]", 374, "FLOAT64", 0.001),
    ("max_strom", "Strom-Vorgabe [A]", 1210, "FLOAT32", 1),
    ("phasen", "Phasen (1/3)", 1215, "UINT16", 1),
]] + [("zustand", "Zustand (Mode 3: A, B1, C2 …)", HR, 1201, "STRING", 1, None, None, 1, {"length": 5})]

# Phoenix Contact EV-Charge-Control / Wallbe (Unit-ID 255), 32-Bit-Werte mit niederwertigem Wort zuerst
_CD = "CDAB (Word Swap)"
PHOENIX = [(n, l, IR, a, t, f, None, None, 255, {"byte_order": _CD}) for n, l, a, t, f in [
    ("spannung_l1", "Spannung L1 [V]", 108, "INT32", 1), ("spannung_l2", "Spannung L2 [V]", 110, "INT32", 1),
    ("spannung_l3", "Spannung L3 [V]", 112, "INT32", 1),
    ("strom_l1", "Strom L1 [A]", 114, "INT32", 1), ("strom_l2", "Strom L2 [A]", 116, "INT32", 1),
    ("strom_l3", "Strom L3 [A]", 118, "INT32", 1),
    ("leistung", "Ladeleistung [W]", 120, "INT32", 1),
    ("ladedauer", "Ladedauer [s]", 102, "UINT32", 1),
]] + [
    ("zustand", "Zustand (A frei, B Auto da, C lädt, D, E/F Fehler)", IR, 100, "STRING", 1, None, None, 255,
     {"length": 1, "byte_order": "BADC (Byte Swap)"}),
    ("energie_gesamt", "Energie gesamt [kWh] (Phoenix; Wallbe siehe unten)", HR, 904, "UINT32", 0.001, None, None, 255,
     {"byte_order": _CD}),
    ("energie_gesamt_wallbe", "Energie gesamt [kWh] (Wallbe)", HR, 2980, "UINT64", 0.001, None, None, 255,
     {"byte_order": _CD}),
]

# Webasto Unite / Vestel EVC04 / Ampure Unite (Unit-ID 255, Input-Register)
VESTEL = [(n, l, IR, a, t, f, None, None, 255) for n, l, a, t, f in [
    ("zustand", "Ladezustand (0 kein Laden, 1 lädt)", 1001, "UINT16", 1),
    ("kabel", "Kabel (0 nicht gesteckt, 2/3 Fahrzeug verbunden)", 1004, "UINT16", 1),
    ("strom_l1", "Strom L1 [A]", 1008, "UINT16", 0.001), ("strom_l2", "Strom L2 [A]", 1010, "UINT16", 0.001),
    ("strom_l3", "Strom L3 [A]", 1012, "UINT16", 0.001),
    ("spannung_l1", "Spannung L1 [V]", 1014, "UINT16", 1), ("spannung_l2", "Spannung L2 [V]", 1016, "UINT16", 1),
    ("spannung_l3", "Spannung L3 [V]", 1018, "UINT16", 1),
    ("leistung", "Ladeleistung [W]", 1020, "UINT32", 1),
    ("energie_gesamt", "Energie gesamt [kWh]", 1036, "UINT32", 0.1),
    ("energie_ladung", "Energie aktuelle Ladung [kWh]", 1502, "UINT32", 0.001),
    ("ladedauer", "Ladedauer [s]", 1508, "UINT32", 1),
]]

# Webasto Next / Ampure Next (Unit-ID 255)
WEBASTO_NEXT = [
    ("zustand", "Zustand (0 frei, 1/4 Fahrzeug verbunden, 3 lädt, 7 Fehler)", HR, 1000, "UINT16", 1, None, None, 255),
    ("strom_l1", "Strom L1 [A]", IR, 1008, "UINT16", 0.001, None, None, 255),
    ("strom_l2", "Strom L2 [A]", IR, 1010, "UINT16", 0.001, None, None, 255),
    ("strom_l3", "Strom L3 [A]", IR, 1012, "UINT16", 0.001, None, None, 255),
    ("leistung", "Ladeleistung [W]", HR, 1020, "UINT32", 1, None, None, 255),
    ("energie_gesamt", "Energie gesamt [kWh]", HR, 1036, "UINT32", 0.001, None, None, 255),
    ("ladedauer", "Ladedauer [s]", HR, 1508, "UINT32", 1, None, None, 255),
]

# Mennekes AMTRON Compact 2.0s (Unit-ID 50, Float32)
MENNEKES = [(n, l, HR, a, t, 1, None, None, 50) for n, l, a, t in [
    ("zustand", "Zustand (1 frei, 2–4 Fahrzeug verbunden, 5 lädt, 6 Fehler)", 0x0100, "UINT16"),
    ("strom_l1", "Strom L1 [A]", 0x0500, "FLOAT32"), ("strom_l2", "Strom L2 [A]", 0x0502, "FLOAT32"),
    ("strom_l3", "Strom L3 [A]", 0x0504, "FLOAT32"),
    ("spannung_l1", "Spannung L1 [V]", 0x0506, "FLOAT32"), ("spannung_l2", "Spannung L2 [V]", 0x0508, "FLOAT32"),
    ("spannung_l3", "Spannung L3 [V]", 0x050A, "FLOAT32"),
    ("leistung", "Ladeleistung [W]", 0x0512, "FLOAT32"),
    ("energie_ladung", "Energie aktuelle Ladung [kWh]", 0x0B02, "FLOAT32"),
    ("ladedauer", "Ladedauer [s]", 0x0B04, "UINT32"),
    ("energie_gesamt", "Energie gesamt [kWh]", 0x1000, "FLOAT32"),
]]

TEMPLATES = {
    "SMA Wechselrichter (Unit-ID 3)": SMA,
    "Fronius (SunSpec Float)": FRONIUS,
    "SolarEdge / SunSpec Int+SF": SUNSPEC_INT,
    "Fronius Smart Meter (über Wechselrichter, Unit-ID 200)": FRONIUS_METER,
    "Eastron SDM630/SDM120/SDM72 Zähler": SDM,
    "KEBA P30 x-Serie / P40 Wallbox (Unit-ID 255)": KEBA,
    "Alfen Eve Wallbox (Unit-ID 1)": ALFEN,
    "Phoenix Contact / Wallbe Wallbox (Unit-ID 255)": PHOENIX,
    "Webasto Unite / Vestel EVC04 Wallbox (Unit-ID 255)": VESTEL,
    "Webasto Next Wallbox (Unit-ID 255)": WEBASTO_NEXT,
    "Mennekes AMTRON Compact 2.0s Wallbox (Unit-ID 50)": MENNEKES,
}
NONE = "keine"


def browse_items(name: str, address_base: str):
    if not name or name == NONE:
        raise ValueError("Modbus-Geräte können nicht durchsucht werden. Bitte in der Verbindung eine Gerätevorlage wählen.")
    rows = TEMPLATES.get(name)
    if rows is None:
        raise ValueError(f"Unbekannte Vorlage {name}")
    off = 1 if address_base == "1-basiert" else 0
    items = []
    for row in rows:
        n, label, rtype, addr, dtype, scale, sf, invalid, unit = row[:9]
        extra = row[9] if len(row) > 9 else {}
        params = {"register_type": rtype, "address": addr + off, "datatype": dtype, **extra}
        if sf is not None:
            params["sf_address"] = sf + off
        if invalid:
            params["invalid"] = invalid
        if unit:
            params["unit_id"] = unit
        info = f"{dtype} @ {addr + off}" + (f" × {scale:g}" if scale != 1 else "") + (" + SF" if sf else "")
        items.append({"name": n, "label": label, "info": info, "params": params, "scale": scale})
    return items
