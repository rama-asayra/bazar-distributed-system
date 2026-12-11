import sqlite3
from contextlib import closing

from .config import DB_PATH
from .models import Order


def _connect() -> sqlite3.Connection:
    """Open a new connection. One connection per call keeps it thread-safe,
    since Flask may handle several requests at the same time."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # lets us read columns by name
    return conn


def init_db() -> None:
    """Create the orders table if it does not exist yet."""
    with closing(_connect()) as conn, conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id    INTEGER NOT NULL,
                title      TEXT    NOT NULL,
                created_at TEXT    NOT NULL
            )
            """
        )


def add_order(order: Order) -> Order:
    """Insert one order and return it with its generated id."""
    with closing(_connect()) as conn, conn:
        cur = conn.execute(
            "INSERT INTO orders (item_id, title, created_at) VALUES (?, ?, ?)",
            (order.item_id, order.title, order.created_at),
        )
        order.id = cur.lastrowid
    return order


def get_all_orders() -> list[Order]:
    """Return every order, oldest first."""
    with closing(_connect()) as conn:
        rows = conn.execute("SELECT * FROM orders ORDER BY id").fetchall()
    return [
        Order(id=r["id"], item_id=r["item_id"], title=r["title"], created_at=r["created_at"])
        for r in rows
    ]

def get_orders_snapshot() -> list[dict]:
    """Export all orders for replica synchronization."""

    with closing(_connect()) as conn:

        rows = conn.execute(
            """
            SELECT id, item_id, title, created_at
            FROM orders
            ORDER BY id
            """
        ).fetchall()

    return [dict(row) for row in rows]


def replace_all_orders(orders: list[dict]) -> None:
    """Atomically replace orders with a primary snapshot."""

    values = [
        (
            order["id"],
            order["item_id"],
            order["title"],
            order["created_at"],
        )
        for order in orders
    ]

    with closing(_connect()) as conn, conn:

        conn.execute("DELETE FROM orders")

        conn.executemany(
            """
            INSERT INTO orders (
                id,
                item_id,
                title,
                created_at
            )
            VALUES (?, ?, ?, ?)
            """,
            values,
        )