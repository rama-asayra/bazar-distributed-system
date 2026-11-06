
"""Configuration settings for the Frontend service."""

import os

# Backend service URLs.
CATALOG_URL = os.getenv(
    "CATALOG_URL",
    "http://localhost:5001"
)

ORDER_URL = os.getenv(
    "ORDER_URL",
    "http://localhost:5002"
)

# Frontend server port.
PORT = int(os.getenv("FRONTEND_PORT", "5000"))

# Timeout for HTTP requests to backend services.
REQUEST_TIMEOUT = float(
    os.getenv("REQUEST_TIMEOUT", "3")
)
