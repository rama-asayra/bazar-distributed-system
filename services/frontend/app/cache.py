"""Thread-safe in-memory cache with push invalidation."""

from threading import Lock


class BookCache:

    def __init__(self):
        self._data = {}
        self._blocked = set()
        self._versions = {}
        self._lock = Lock()

    def get(self, book_id):
        with self._lock:
            if book_id in self._blocked:
                return None

            book = self._data.get(book_id)

            if book is None:
                return None

            return book.copy()

    def put(self, book_id, book):
        with self._lock:
            if book_id in self._blocked:
                return False

            self._data[book_id] = book.copy()
            return True

    def invalidate(self, book_id):
        with self._lock:
            self._data.pop(book_id, None)

            self._versions[book_id] = (
                self._versions.get(book_id, 0) + 1
            )

    def begin_update(self, book_id):
        with self._lock:
            self._data.pop(book_id, None)
            self._blocked.add(book_id)

            self._versions[book_id] = (
                self._versions.get(book_id, 0) + 1
            )

    def end_update(self, book_id):
        with self._lock:
            self._data.pop(book_id, None)
            self._blocked.discard(book_id)

    def is_blocked(self, book_id):
        with self._lock:
            return book_id in self._blocked

    def begin_lookup(self, book_id):
        with self._lock:
            version = self._versions.get(book_id, 0)

            if book_id in self._blocked:
                return True, None, version

            book = self._data.get(book_id)

            return (
                False,
                book.copy() if book is not None else None,
                version,
            )

    def finish_lookup(
        self, book_id, book, version, store=True
    ):
        with self._lock:
            if book_id in self._blocked:
                return False

            if self._versions.get(book_id, 0) != version:
                return False

            if store:
                self._data[book_id] = book.copy()

            return True

    def clear(self):
        with self._lock:
            self._data.clear()

    def size(self):
        with self._lock:
            return len(self._data)