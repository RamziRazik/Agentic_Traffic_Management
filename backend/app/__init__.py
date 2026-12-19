import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]


os.environ.setdefault("PYJABBER_HOME", str(BACKEND_DIR / ".pyjabber"))
