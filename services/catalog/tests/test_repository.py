import pytest

from app.repository import (
    BookNotFound,
    CatalogRepository,
    InsufficientStock,
)
from concurrent.futures import ThreadPoolExecutor

@pytest.fixture
def repository(tmp_path):
    """Create an isolated Catalog repository for each test."""

    db_path = tmp_path / "catalog_test.db"

    repo = CatalogRepository(str(db_path))
    repo.init_db()

    return repo

def test_database_initialization_seeds_catalog(repository):
    """Verify that database initialization creates the required seed books."""
    expected_books = {
    1: "How to get a good grade in DOS in 40 minutes a day",
    2: "RPCs for Noobs",
    3: "Xen and the Art of Surviving Undergraduate School",
    4: "Cooking for the Impatient Undergrad",
    5: "How to finish Project 3 on time",
    6: "Why theory classes are so hard.",
    7: "Spring in the Pioneer Valley",}

    for item_id, expected_title in expected_books.items():
        book = repository.get_book_by_id(item_id)

        assert book is not None
        assert book.id == item_id
        assert book.title == expected_title

def test_seeded_book_contains_expected_catalog_data(repository):
    """Verify the seeded data for the catalog item shown in the specification"""
    book = repository.get_book_by_id(2)

    assert book is not None
    assert book.title == "RPCs for Noobs"
    assert book.topic == "distributed systems"
    assert book.quantity == 5
    assert book.price == 50.0

# Query tests

def test_get_book_by_id_returns_expected_book(repository):
    """Verify that an existing book can be retrieved using its item ID."""
    book = repository.get_book_by_id(1)

    assert book is not None
    assert book.id == 1
    assert book.title == "How to get a good grade in DOS in 40 minutes a day"
    assert book.topic == "distributed systems"


def test_get_book_by_id_returns_none_for_missing_book(repository):
    """Verify that querying a nonexistent item ID returns None."""
    book = repository.get_book_by_id(999)

    assert book is None


def test_get_books_by_topic_returns_matching_books(repository):
    """Verify that a topic query returns all books belonging to that topic."""
    books = repository.get_books_by_topic("distributed systems")

    assert len(books) == 3
    assert [book.id for book in books] == [1, 2, 5]
    assert all(book.topic == "distributed systems" for book in books)


def test_get_books_by_topic_is_case_insensitive(repository):
    """Verify that topic searches do not depend on letter casing."""
    books = repository.get_books_by_topic("DISTRIBUTED SYSTEMS")
    
    assert [book.id for book in books] == [1, 2, 5]

def test_get_books_by_topic_returns_empty_list_for_unknown_topic(repository):
    """Verify that an unknown topic produces an empty result set."""
    books = repository.get_books_by_topic("unknown topic")

    assert books == []

# Update tests

def test_update_price_changes_and_persists_price(repository):
    """Verify that updating a price changes the value stored in the database."""
    updated_book = repository.update_price(2, 55.0)

    assert updated_book.price == 55.0

    stored_book = repository.get_book_by_id(2)

    assert stored_book is not None
    assert stored_book.price == 55.0


def test_increase_stock_changes_and_persists_quantity(repository):
    """Verify that increasing stock updates the stored book quantity."""
    original_book = repository.get_book_by_id(2)

    assert original_book is not None

    updated_book = repository.increase_stock(2, 3)

    assert updated_book.quantity == original_book.quantity + 3

    stored_book = repository.get_book_by_id(2)

    assert stored_book is not None
    assert stored_book.quantity == original_book.quantity + 3


def test_decrease_stock_changes_and_persists_quantity(repository):
    """Verify that decreasing stock updates the stored book quantity."""
    original_book = repository.get_book_by_id(2)

    assert original_book is not None

    updated_book = repository.decrease_stock(2, 2)

    assert updated_book.quantity == original_book.quantity - 2

    stored_book = repository.get_book_by_id(2)

    assert stored_book is not None
    assert stored_book.quantity == original_book.quantity - 2

# Validation and error-handling tests

def test_update_price_raises_error_for_missing_book(repository):
    """Verify that updating the price of a nonexistent book is rejected."""
    with pytest.raises(BookNotFound):
        repository.update_price(999, 50.0)


def test_increase_stock_raises_error_for_missing_book(repository):
    """Verify that increasing stock for a nonexistent book is rejected."""
    with pytest.raises(BookNotFound):
        repository.increase_stock(999, 2)


def test_decrease_stock_raises_error_for_missing_book(repository):
    """Verify that decreasing stock for a nonexistent book is rejected."""
    with pytest.raises(BookNotFound):
        repository.decrease_stock(999, 1)


def test_update_price_rejects_negative_price(repository):
    """Verify that a negative book price is rejected."""
    with pytest.raises(ValueError, match="price must be a non-negative number"):
        repository.update_price(2, -5.0)


def test_stock_updates_reject_invalid_amounts(repository):
    """Verify that stock changes require a positive integer amount."""
    invalid_amounts = [0, -1, 1.5, True]

    for amount in invalid_amounts:
        with pytest.raises(ValueError, match="amount must be a positive integer"):
            repository.increase_stock(2, amount)

        with pytest.raises(ValueError, match="amount must be a positive integer"):
            repository.decrease_stock(2, amount)


def test_decrease_stock_rejects_insufficient_stock_without_changing_quantity(
    repository,
):
    """Verify that an unsuccessful stock decrease leaves stored data unchanged."""
    original_book = repository.get_book_by_id(2)

    assert original_book is not None

    with pytest.raises(InsufficientStock):
        repository.decrease_stock(2, original_book.quantity + 1)

    stored_book = repository.get_book_by_id(2)

    assert stored_book is not None
    assert stored_book.quantity == original_book.quantity

# Concurrency tests

def test_concurrent_stock_decrease_prevents_overselling(repository):
    """Verify that concurrent stock decreases cannot oversell a book.
    """
    book = repository.get_book_by_id(1)

    assert book is not None

    repository.decrease_stock(1, book.quantity - 1)

    def decrease_once():
        """Attempt to remove one item and report the operation result."""
        try:
            repository.decrease_stock(1, 1)
            return "SUCCESS"
        except InsufficientStock:
            return "INSUFFICIENT_STOCK"

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: decrease_once(), range(2)))

    assert results.count("SUCCESS") == 1
    assert results.count("INSUFFICIENT_STOCK") == 1

    stored_book = repository.get_book_by_id(1)

    assert stored_book is not None
    assert stored_book.quantity == 0
    
def test_undergraduate_topic_contains_lab2_books(repository):
    """Verify that the undergraduate topic includes new books."""

    books = repository.get_books_by_topic("undergraduate school")

    assert len(books) == 4
    assert [book.id for book in books] == [3, 4, 6, 7]


def test_init_db_preserves_existing_data(repository):
    """Verify that initialization does not reset existing data."""

    repository.update_price(1, 75.0)
    repository.decrease_stock(1, 2)

    repository.init_db()

    book = repository.get_book_by_id(1)

    assert book.price == 75.0
    assert book.quantity == 8

    for item_id in range(1, 8):
        assert repository.get_book_by_id(item_id) is not None


def test_init_db_adds_missing_lab2_books(repository):
    """Verify that existing Lab 1 databases receive Lab 2 books."""

    import sqlite3

    with sqlite3.connect(repository.db_path) as connection:
        connection.execute(
            "DELETE FROM books WHERE id IN (5, 6, 7)"
        )

    repository.update_price(1, 75.0)
    repository.decrease_stock(1, 2)

    repository.init_db()

    for item_id in (5, 6, 7):
        assert repository.get_book_by_id(item_id) is not None

    book = repository.get_book_by_id(1)

    assert book.price == 75.0
    assert book.quantity == 8