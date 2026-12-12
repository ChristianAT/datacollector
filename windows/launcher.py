"""Einstiegspunkt für die Windows-EXE (PyInstaller)."""
import sys

from app.win_main import main

if __name__ == "__main__":
    sys.exit(main())
