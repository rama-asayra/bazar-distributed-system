import os

# Address of the Catalog service. In Docker Compose this will be the
# service name (e.g. http://catalog:5001), not localhost.
CATALOG_URL = os.environ.get("CATALOG_URL", "http://localhost:5001")

# Path of the SQLite file that stores the order log.
DB_PATH = os.environ.get("ORDER_DB_PATH", "orders.db")

# Port this service listens on.
PORT = int(os.environ.get("ORDER_PORT", "5002"))

# How long (seconds) we wait for the Catalog before giving up.
CATALOG_TIMEOUT = float(os.environ.get("CATALOG_TIMEOUT", "3"))