
"""Unit tests for the in-memory book cache."""

from concurrent.futures import ThreadPoolExecutor

from app.cache import BookCache
from concurrent.futures import ThreadPoolExecutor

def test_cache_miss():
    cache = BookCache()
    assert cache.get(1) is None


def test_cache_hit():
    cache = BookCache()

    book = {
        "title": "RPCs for Noobs",
        "price": 50.0,
        "quantity": 3,
    }

    cache.put(2, book)

    assert cache.get(2) == book


def test_cache_update():
    cache = BookCache()

    cache.put(2, {"quantity": 5})
    cache.put(2, {"quantity": 3})

    assert cache.get(2)["quantity"] == 3
def test_cache_invalidation():
    cache = BookCache()

    cache.put(2, {"quantity": 3})
    cache.invalidate(2)

    assert cache.get(2) is None


def test_invalidate_missing_book():
    cache = BookCache()

    cache.invalidate(999)

    assert cache.size() == 0


def test_cache_clear():
    cache = BookCache()

    cache.put(1, {"quantity": 10})
    cache.put(2, {"quantity": 3})

    cache.clear()

    assert cache.size() == 0


def test_cache_returns_independent_copy():
    cache = BookCache()

    book = {"quantity": 3}

    cache.put(2, book)

    book["quantity"] = 100

    result = cache.get(2)
    result["quantity"] = 200

    assert cache.get(2)["quantity"] == 3


def test_concurrent_cache_access():
    cache = BookCache()

    def store_book(book_id):
        cache.put(book_id, {
            "quantity": book_id
        })

        return cache.get(book_id)

    with ThreadPoolExecutor(max_workers=10) as executor:
        results = list(
            executor.map(store_book, range(1, 101))
        )

    assert cache.size() == 100

    assert all(
        result["quantity"] == index
        for index, result in enumerate(results, start=1)
    )