"""Erzeugt windows/datacollector.ico aus dem Tray-Symbol."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.win_main import make_icon  # noqa: E402

img = make_icon().resize((256, 256))
img.save(os.path.join(os.path.dirname(os.path.abspath(__file__)), "datacollector.ico"),
         sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("ico ok")
