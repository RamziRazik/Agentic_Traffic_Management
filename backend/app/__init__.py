"""Intelligent Traffic Management and Coordination System - backend."""
import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]

# SPADE's embedded XMPP server writes certificates to %LOCALAPPDATA% by default;
# keep them inside the project instead.
os.environ.setdefault("PYJABBER_HOME", str(BACKEND_DIR / ".pyjabber"))
