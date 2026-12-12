"""Windows-Programm ohne Docker: eigenes App-Fenster + Tray-Symbol.

- Die Oberfläche läuft in einem eigenen Windows-Fenster (Edge WebView2, in Windows 11 enthalten),
  kein Browser. Der interne Server lauscht nur auf 127.0.0.1, ist also von außen nicht erreichbar.
- Fenster schließen = in den Infobereich (Tray) minimieren, das Sammeln läuft weiter.
  Beenden über das Tray-Menü.
- Daten liegen in %LOCALAPPDATA%\\Datencollector (collector.db, Log)
- --minimized: im Tray starten (für Autostart)
- --no-window: ohne Fenster/Tray, nur Collector (z. B. als Dienst über NSSM)
- --selftest: startet kurz, prüft die API, beendet sich (für CI)
"""
from __future__ import annotations

import argparse
import logging
import os
import socket
import sys
import threading
import time
import urllib.request

APP_NAME = "Datencollector"


def data_dir() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    d = os.path.join(base, APP_NAME)
    os.makedirs(d, exist_ok=True)
    return d


def port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


def message_box(text: str, title: str = APP_NAME):
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, text, title, 0x10)
    except Exception:
        print(text, file=sys.stderr)


# ---------- Autostart (HKCU\...\Run) ----------
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def _exe_cmd():
    return f'"{sys.executable}"' if getattr(sys, "frozen", False) else f'"{sys.executable}" -m app.win_main'


def autostart_enabled() -> bool:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, APP_NAME)
            return True
    except Exception:
        return False


def set_autostart(on: bool):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, _exe_cmd() + " --minimized")
        else:
            try:
                winreg.DeleteValue(k, APP_NAME)
            except FileNotFoundError:
                pass


# ---------- Server ----------
def run_server(port: int, host: str):
    import uvicorn
    from app.main import app
    config = uvicorn.Config(app, host=host, port=port, log_config=None, access_log=False)
    server = uvicorn.Server(config)
    t = threading.Thread(target=server.run, name="uvicorn", daemon=True)
    t.start()
    return server, t


def wait_ready(url: str, timeout: float = 30) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        try:
            with urllib.request.urlopen(url + "/health", timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.3)
    return False


def make_icon():
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((4, 4, 60, 60), 12, fill=(11, 107, 203))
    for i, h in enumerate((18, 30, 42)):
        d.rectangle((14 + i * 14, 52 - h, 22 + i * 14, 52), fill="white")
    return img


def gui(url: str, server, ddir: str, minimized: bool):
    import pystray
    import webview

    webview.settings["ALLOW_DOWNLOADS"] = True
    state = {"quit": False}
    window = webview.create_window(APP_NAME, url, width=1280, height=860, min_size=(900, 600),
                                   hidden=minimized, text_select=True)

    def show(icon=None, item=None):
        window.show()
        window.restore()

    def toggle_autostart(icon, item):
        try:
            set_autostart(not autostart_enabled())
        except Exception as e:
            message_box(f"Autostart konnte nicht geändert werden:\n{e}")

    def open_dir(icon, item):
        os.startfile(ddir)

    def quit_app(icon, item):
        state["quit"] = True
        icon.stop()
        server.should_exit = True
        window.destroy()

    def on_closing():
        if state["quit"]:
            return True
        window.hide()  # weiter im Tray sammeln
        if not state.get("hinted"):
            state["hinted"] = True
            try:
                tray_icon.notify("Läuft im Infobereich weiter. Beenden über Rechtsklick auf das Symbol.", APP_NAME)
            except Exception:
                pass
        return False

    window.events.closing += on_closing
    tray_icon = pystray.Icon(APP_NAME, make_icon(), APP_NAME, pystray.Menu(
        pystray.MenuItem("Öffnen", show, default=True),
        pystray.MenuItem("Mit Windows starten", toggle_autostart, checked=lambda item: autostart_enabled()),
        pystray.MenuItem("Datenordner öffnen", open_dir),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Beenden", quit_app),
    ))
    tray_icon.run_detached()
    webview.start(private_mode=False, storage_path=os.path.join(ddir, "webview"))
    # Fenster weg (Beenden) -> alles stoppen
    server.should_exit = True
    try:
        tray_icon.stop()
    except Exception:
        pass


def already_running() -> bool:
    """Ein Programm pro Benutzer (benannter Mutex)."""
    try:
        import ctypes
        ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\DatencollectorSingleInstance")
        return ctypes.windll.kernel32.GetLastError() == 183  # ERROR_ALREADY_EXISTS
    except Exception:
        return False


def main():
    ap = argparse.ArgumentParser(prog=APP_NAME)
    ap.add_argument("--port", type=int, default=int(os.environ.get("DATACOLLECTOR_PORT", "8091")),
                    help="interner Port (nur 127.0.0.1)")
    ap.add_argument("--data", default=os.environ.get("DATACOLLECTOR_DATA") or data_dir())
    ap.add_argument("--minimized", action="store_true")
    ap.add_argument("--no-window", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()

    os.makedirs(args.data, exist_ok=True)
    os.environ["COLLECTOR_DB"] = os.path.join(args.data, "collector.db")
    handlers = [logging.FileHandler(os.path.join(args.data, "datacollector.log"), encoding="utf-8")]
    if sys.stderr:
        handlers.append(logging.StreamHandler(sys.stderr))
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"),
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s", handlers=handlers, force=True)

    if not args.selftest and already_running():
        message_box("Der Datencollector läuft bereits. Öffnen über das Symbol im Infobereich (rechts unten).")
        return 0
    if not port_free(args.port):
        message_box(f"Interner Port {args.port} ist belegt. Programm mit --port <andere Nummer> starten.")
        return 1

    server, thread = run_server(args.port, "127.0.0.1")
    url = f"http://127.0.0.1:{args.port}"
    if not wait_ready(url):
        message_box("Der Collector ist nicht gestartet. Details im Log:\n" + os.path.join(args.data, "datacollector.log"))
        return 1

    if args.selftest:
        import json
        with urllib.request.urlopen(url + "/api/plugins", timeout=5) as r:
            plugins = sorted(p["type_id"] for p in json.load(r))
        with urllib.request.urlopen(url + "/api/target-types", timeout=5) as r:
            ttypes = sorted(t["type_id"] for t in json.load(r))
        with urllib.request.urlopen(url + "/", timeout=5) as r:
            ok_ui = b"Datencollector" in r.read()
        try:
            import webview, pystray  # noqa: F401  (prüfen, dass GUI-Teile im Paket sind)
            ok_gui = True
        except Exception as e:
            print("GUI-Import fehlgeschlagen:", e)
            ok_gui = False
        drivers = {}
        for mod in ("pymssql", "pymysql", "psycopg", "s7commplus", "s7", "pymodbus", "paho.mqtt.client", "influxdb_client", "asyncua.sync"):
            try:
                __import__(mod)
                drivers[mod] = "ok"
            except Exception as e:
                drivers[mod] = f"FEHLER {e}"
        try:
            import psycopg
            drivers["psycopg-impl"] = psycopg.pq.__impl__
        except Exception as e:
            drivers["psycopg-impl"] = f"FEHLER {e}"
        print("Treiber:", drivers)
        logging.getLogger("selftest").info("Treiber: %s", drivers)
        ok_drivers = all(v == "ok" for k, v in drivers.items() if k != "psycopg-impl") and drivers["psycopg-impl"] == "binary"
        print("Plugins:", plugins)
        print("Ziele:", ttypes)
        print("Oberflaeche:", ok_ui, "GUI-Module:", ok_gui)
        server.should_exit = True
        thread.join(10)
        need = {"s7plus", "s7putget", "modbus_tcp", "mqtt", "opcua", "simulator", "mssql", "mariadb", "postgres"}
        return 0 if need <= set(plugins) and len(ttypes) == 4 and ok_ui and ok_gui and ok_drivers else 2

    if args.no_window:
        try:
            while thread.is_alive():
                thread.join(1)
        except KeyboardInterrupt:
            server.should_exit = True
    else:
        gui(url, server, args.data, args.minimized)
    thread.join(10)
    return 0


if __name__ == "__main__":
    sys.exit(main())
