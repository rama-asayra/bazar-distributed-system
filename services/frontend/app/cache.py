
"""Thread-safe in-memory cache for book lookups."""

from threading import Lock


class BookCache:
    """Store recently retrieved book information."""

    def __init__(self):
        self._data = {}
        self._lock = Lock()

    def get(self, book_id):
        """Return cached book information or None."""
        with self._lock:
            book = self._data.get(book_id)
            return book.copy() if book is not None else None

    def put(self, book_id, book):
        """Store book information in the cache."""
        with self._lock:
            self._data[book_id] = book.copy()

    def invalidate(self, book_id):
        """Remove an outdated cached book."""
        with self._lock:
            self._data.pop(book_id, None)

    def clear(self):
        """Remove all cached entries."""
        with self._lock:
            self._data.clear()

    def size(self):
        """Return the number of cached books."""
        with self._lock:
            return len(self._data)
