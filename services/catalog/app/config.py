"""Catalog service configuration with environment-based overrides."""

import os


class Config:
    DATABASE_PATH = os.environ.get("DATABASE_PATH", "data/catalog.db")
    PORT = int(os.environ.get("PORT", "5001"))
    LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")