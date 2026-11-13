"""Pytest configuration: make the project importable and keep the tests fast, offline and isolated."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Settings are read when `python_backend.config` is first imported, so set them BEFORE any import.
os.environ.setdefault("PD_DB_PATH", ":memory:")      # never write a database file during tests
os.environ.setdefault("PD_FORECASTER", "ridge")      # deterministic, no PyTorch needed
os.environ.setdefault("PD_BOOTSTRAP_SIMS", "20000")  # smaller simulation = faster tests
os.environ.setdefault("PD_TICK_SECONDS", "0.2")
