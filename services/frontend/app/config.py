
"""Configuration settings for the Frontend service."""

import os

CACHE_ENABLED = os.getenv(
    "CACHE_ENABLED", "true"
).strip().lower() == "true"

# Backend service URLs.
CATALOG_URL = os.getenv(
    "CATALOG_URL",
    "http://localhost:5001"
)

ORDER_URL = os.getenv(
    "ORDER_URL",
    "http://localhost:5002"
)

CATALOG_URLS = [
    url.strip()
    for url in os.getenv(
        "CATALOG_URLS",
        CATALOG_URL
    ).split(",")
    if url.strip()
]

ORDER_URLS = [
    url.strip()
    for url in os.getenv(
        "ORDER_URLS",
        ORDER_URL
    ).split(",")
    if url.strip()
]

# Frontend server port.
PORT = int(os.getenv("FRONTEND_PORT", "5000"))

# Timeout for HTTP requests to backend services.
REQUEST_TIMEOUT = float(
    os.getenv("REQUEST_TIMEOUT", "3")
)
