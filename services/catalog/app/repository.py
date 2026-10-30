"""Persistence layer for the Catalog service.

This module contains all SQLite database operations used by the Catalog
service. Each repository operation uses its own short-lived database
connection, avoiding shared connection state across concurrent requests.

Concurrency
-----------
Stock changes are performed using atomic SQL UPDATE statements.

For stock decreases, checking that enough stock exists and updating the
quantity happen in the same SQL statement. SQLite serializes competing
writes, preventing lost updates and negative stock during concurrent
requests.
"""

import os
import sqlite3
from contextlib import closing

from .models import Book


# ---------------------------------------------------------------------------
# Initial catalog data
# ---------------------------------------------------------------------------

# Book IDs, titles, and topics come from the project specification.
# Quantity and price values are initial seed/test data.
SEED_BOOKS = [
    (
        1,
        "How to get a good grade in DOS in 40 minutes a day",
        "distributed systems",
        10,
        50.0,
    ),
    (
        2,
        "RPCs for Noobs",
        "distributed systems",
        5,
        50.0,
    ),
    (
        3,
        "Xen and the Art of Surviving Undergraduate School",
        "undergraduate school",
        8,
        40.0,
    ),
    (
        4,
        "Cooking for the Impatient Undergrad",
        "undergraduate school",
        6,
        30.0,
    ),
]


SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    id       INTEGER PRIMARY KEY,
    title    TEXT    NOT NULL,
    topic    TEXT    NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    price    REAL    NOT NULL CHECK (price >= 0)
)
"""


# ---------------------------------------------------------------------------
# Repository exceptions
# ---------------------------------------------------------------------------

class BookNotFound(Exception):
    """Raised when the requested book does not exist."""


class InsufficientStock(Exception):
    """Raised when a stock decrease exceeds the available quantity."""


# ---------------------------------------------------------------------------
# Catalog repository
# ---------------------------------------------------------------------------

class CatalogRepository:
    """Provide persistent storage operations for catalog books."""

    def __init__(self, db_path):
        self.db_path = db_path

    def _connect(self):
        """Create and configure a new SQLite connection."""
        connection = sqlite3.connect(
            self.db_path,
            timeout=10,
        )

        connection.row_factory = sqlite3.Row

        return connection

    # -----------------------------------------------------------------------
    # Database initialization
    # -----------------------------------------------------------------------

    def init_db(self):
        """Create the database schema and seed the initial catalog if empty."""
        directory = os.path.dirname(self.db_path)

        if directory:
            os.makedirs(directory, exist_ok=True)

        with closing(self._connect()) as connection, connection:
            connection.execute(SCHEMA)

            book_count = connection.execute(
                "SELECT COUNT(*) FROM books"
            ).fetchone()[0]

            if book_count == 0:
                connection.executemany(
                    """
                    INSERT INTO books (
                        id,
                        title,
                        topic,
                        quantity,
                        price
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    SEED_BOOKS,
                )

    # -----------------------------------------------------------------------
    # Queries
    # -----------------------------------------------------------------------

    def get_book_by_id(self, item_id):
        """Return a Book by item ID, or None if it does not exist."""
        with closing(self._connect()) as connection:
            row = connection.execute(
                """
                SELECT id, title, topic, quantity, price
                FROM books
                WHERE id = ?
                """,
                (item_id,),
            ).fetchone()

        return Book.from_row(row) if row else None

    def get_books_by_topic(self, topic):
        """Return all books belonging to the requested topic."""
        with closing(self._connect()) as connection:
            rows = connection.execute(
                """
                SELECT id, title, topic, quantity, price
                FROM books
                WHERE LOWER(topic) = LOWER(?)
                ORDER BY id
                """,
                (topic,),
            ).fetchall()

        return [Book.from_row(row) for row in rows]

    # -----------------------------------------------------------------------
    # Updates
    # -----------------------------------------------------------------------

    def update_price(self, item_id, new_price):
        """Update a book's price and return the updated Book."""
        if (
            not isinstance(new_price, (int, float))
            or isinstance(new_price, bool)
            or new_price < 0
        ):
            raise ValueError("price must be a non-negative number")

        with closing(self._connect()) as connection, connection:
            cursor = connection.execute(
                """
                UPDATE books
                SET price = ?
                WHERE id = ?
                """,
                (new_price, item_id),
            )

            if cursor.rowcount == 0:
                raise BookNotFound(item_id)

            row = connection.execute(
                """
                SELECT id, title, topic, quantity, price
                FROM books
                WHERE id = ?
                """,
                (item_id,),
            ).fetchone()

        return Book.from_row(row)

    def increase_stock(self, item_id, amount):
        """Increase a book's stock and return the updated Book."""
        if not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0:
            raise ValueError("amount must be a positive integer")

        with closing(self._connect()) as connection, connection:
            cursor = connection.execute(
                """
                UPDATE books
                SET quantity = quantity + ?
                WHERE id = ?
                """,
                (amount, item_id),
            )

            if cursor.rowcount == 0:
                raise BookNotFound(item_id)

            row = connection.execute(
                """
                SELECT id, title, topic, quantity, price
                FROM books
                WHERE id = ?
                """,
                (item_id,),
            ).fetchone()

        return Book.from_row(row)

    def decrease_stock(self, item_id, amount):
        """
        Atomically decrease a book's stock and return the updated Book.

        The availability check and stock modification are performed in one
        SQL statement so concurrent requests cannot oversell the item.

        Raises:
            BookNotFound:
                If the requested book does not exist.

            InsufficientStock:
                If the requested amount exceeds the available stock.
        """
        if not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0:
            raise ValueError("amount must be a positive integer")

        with closing(self._connect()) as connection, connection:
            cursor = connection.execute(
                """
                UPDATE books
                SET quantity = quantity - ?
                WHERE id = ?
                  AND quantity >= ?
                """,
                (amount, item_id, amount),
            )

            if cursor.rowcount == 0:
                exists = connection.execute(
                    """
                    SELECT 1
                    FROM books
                    WHERE id = ?
                    """,
                    (item_id,),
                ).fetchone()

                if exists is None:
                    raise BookNotFound(item_id)

                raise InsufficientStock(item_id)

            row = connection.execute(
                """
                SELECT id, title, topic, quantity, price
                FROM books
                WHERE id = ?
                """,
                (item_id,),
            ).fetchone()

        return Book.from_row(row)
