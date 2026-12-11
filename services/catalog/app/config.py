"""Catalog service configuration."""

import os


class Config:

    DATABASE_PATH = os.environ.get(
        "DATABASE_PATH", "data/catalog.db"
    )

    PORT = int(
        os.environ.get("PORT", "5001")
    )

    LOG_LEVEL = os.environ.get(
        "LOG_LEVEL", "INFO"
    )

    REPLICA_ID = os.environ.get(
        "REPLICA_ID", "catalog-1"
    )

    REPLICA_ROLE = os.environ.get(
        "REPLICA_ROLE", "primary"
    )

    PEER_URL = os.environ.get(
        "PEER_URL", ""
    )

    FRONTEND_URL = os.environ.get(
        "FRONTEND_URL", "http://frontend:5000"
    )

    REPLICATION_TIMEOUT = float(
        os.environ.get("REPLICATION_TIMEOUT", "3")
    )

    WRITE_FORWARD_TIMEOUT = float(
        os.environ.get("WRITE_FORWARD_TIMEOUT", "15")
    )

    SYNCHRONOUS_REPLICATION = (
        os.environ.get(
            "SYNCHRONOUS_REPLICATION", "false"
        ).strip().lower() == "true"
    )

    CACHE_INVALIDATION_ENABLED = (
        os.environ.get(
            "CACHE_INVALIDATION_ENABLED", "false"
        ).strip().lower() == "true"
    )

    CACHE_TIMEOUT = float(
        os.environ.get("CACHE_TIMEOUT", "3")
    )