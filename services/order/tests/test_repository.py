import sqlite3

from app import repository
from app.models import Order


def test_init_db_creates_table(client):
    with repository._connect() as connection:
        row = connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='orders'"
        ).fetchone()
    assert row is not None


def test_add_order_assigns_id_and_timestamp(client):
    order = repository.add_order(Order(item_id=2, title="RPCs for Noobs"))
    assert isinstance(order.id, int)
    assert order.created_at
    stored = repository.get_all_orders()
    assert len(stored) == 1
    assert stored[0].id == order.id
    assert stored[0].title == "RPCs for Noobs"


def test_get_all_orders_oldest_first(client):
    first = repository.add_order(Order(item_id=1, title="Book One"))
    second = repository.add_order(Order(item_id=2, title="Book Two"))
    assert [order.id for order in repository.get_all_orders()] == [first.id, second.id]


def test_orders_persist_after_reconnection(client):
    repository.add_order(Order(item_id=2, title="RPCs for Noobs"))
    # The repository opens a fresh SQLite connection for every read.
    assert len(repository.get_all_orders()) == 1
    assert len(repository.get_all_orders()) == 1


def test_init_db_does_not_erase_orders(client):
    repository.add_order(Order(item_id=2, title="RPCs for Noobs"))
    repository.init_db()
    assert len(repository.get_all_orders()) == 1
