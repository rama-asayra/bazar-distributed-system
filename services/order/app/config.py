import os

# Catalog service address
CATALOG_URL = os.environ.get(
    "CATALOG_URL", "http://localhost:5001"
)

# SQLite database path
DB_PATH = os.environ.get(
    "ORDER_DB_PATH", "orders.db"
)

# Order service port
PORT = int(os.environ.get("ORDER_PORT", "5002"))

# Catalog request timeout
CATALOG_TIMEOUT = float(
    os.environ.get("CATALOG_TIMEOUT", "3")
)

# Replica configuration
REPLICA_ID = os.environ.get(
    "REPLICA_ID", "order-1"
)

REPLICA_ROLE = os.environ.get(
    "REPLICA_ROLE", "primary"
)

PEER_URL = os.environ.get(
    "PEER_URL", ""
)

REPLICATION_TIMEOUT = float(
    os.environ.get("REPLICATION_TIMEOUT", "3")
)

PURCHASE_FORWARD_TIMEOUT = float(
    os.environ.get("PURCHASE_FORWARD_TIMEOUT", "15")
)

SYNCHRONOUS_REPLICATION = (
    os.environ.get(
        "SYNCHRONOUS_REPLICATION", "false"
    ).strip().lower() == "true"
)