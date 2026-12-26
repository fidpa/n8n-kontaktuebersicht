"""Nimmt werkzeuge/ in den Suchpfad auf, damit jeder Test die Skripte importieren kann."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "werkzeuge"))
