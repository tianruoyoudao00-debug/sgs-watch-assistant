"""Bundled read-only assets and per-user runtime data are kept separate."""
import os
from pathlib import Path

BUNDLE_DIR=Path(__file__).resolve().parent
DATA_DIR=Path(os.environ.get('SGS_DATA_DIR') or (Path(os.environ.get('LOCALAPPDATA') or Path.home()/'.local'/'share')/'SGSWatchAssistant'))

def ensure_data_dir():
    DATA_DIR.mkdir(parents=True,exist_ok=True)
    return DATA_DIR
