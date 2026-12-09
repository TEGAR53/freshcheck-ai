"""Konfigurasi terpusat untuk FreshCheck AI."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.getenv("FRESHCHECK_DB_PATH", str(BASE_DIR / "freshcheck.db")))

DEVICE_RECONNECTING_THRESHOLD_SEC = int(os.getenv("FRESHCHECK_RECONNECTING_SEC", "6"))
DEVICE_OFFLINE_TIMEOUT_SEC = int(os.getenv("FRESHCHECK_OFFLINE_TIMEOUT_SEC", "10"))
DEFAULT_DEVICE_ID = os.getenv("FRESHCHECK_DEFAULT_DEVICE_ID", "esp32-freshcheck-01")
DEFAULT_DEVICE_NAME = os.getenv("FRESHCHECK_DEFAULT_DEVICE_NAME", "FreshCheck ESP32 DevKit V1")
DEFAULT_EXPECTED_INTERVAL_SEC = int(os.getenv("FRESHCHECK_INTERVAL_SEC", "2"))

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("FRESHCHECK_CORS_ORIGINS", "*").split(",")
    if origin.strip()
] or ["*"]
