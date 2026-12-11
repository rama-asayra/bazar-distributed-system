import os
import sqlite3
from contextlib import closing

from .models import Book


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
    (
        5,
        "How to finish Project 3 on time",
        "distributed systems",
        10,
        45.0,
    ),
    (
        6,
        "Why theory classes are so hard.",
        "undergraduate school",
        8,
        35.0,
    ),
    (
        7,
        "Spring in the Pioneer Valley",
        "undergraduate school",
        12,
        25.0,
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


# Repository exceptions

class BookNotFound(Exception):
    """Raised when the requested book does not exist."""


class InsufficientStock(Exception):
    """Raised when a stock decrease exceeds the available quantity."""


# Catalog repository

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

    # Database initialization

    def init_db(self):
        """Create the database and insert missing seed books."""

        directory = os.path.dirname(self.db_path)

        if directory:
            os.makedirs(directory, exist_ok=True)

        with closing(self._connect()) as connection, connection:
            connection.execute(SCHEMA)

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
                ON CONFLICT(id) DO NOTHING
                """,
                SEED_BOOKS,
            )

    # Queries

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

    def get_all_books(self):
        """Return all books for replica synchronization."""

        with closing(self._connect()) as connection:
            rows = connection.execute(
                """
                SELECT id, title, topic, quantity, price
                FROM books
                ORDER BY id
                """
            ).fetchall()

        return [dict(row) for row in rows]

    def replace_all_books(self, books):
        """Replace the local catalog with a primary snapshot."""

        records = [
            (
                book["id"],
                book["title"],
                book["topic"],
                book["quantity"],
                book["price"],
            )
            for book in books
        ]

        with closing(self._connect()) as connection, connection:
            connection.execute("DELETE FROM books")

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
                records,
            )

    # Updates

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
