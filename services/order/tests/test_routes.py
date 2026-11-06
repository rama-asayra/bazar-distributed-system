import threading

from app.clients import catalog_client as cc

BOOK = {"title": "RPCs for Noobs", "quantity": 5, "price": 50}


def test_successful_purchase(client, monkeypatch):
    monkeypatch.setattr(cc, "get_item", lambda item_id: BOOK)
    monkeypatch.setattr(cc, "decrement_stock", lambda item_id: {})
    response = client.post("/purchase/2")
    assert response.status_code == 201
    assert response.get_json()["message"] == "bought book RPCs for Noobs"
    assert response.get_json()["order"]["item_id"] == 2
    assert len(client.get("/orders").get_json()) == 1


def test_item_not_found(client, monkeypatch):
    def not_found(item_id):
        raise cc.ItemNotFound()
    monkeypatch.setattr(cc, "get_item", not_found)
    assert client.post("/purchase/99").status_code == 404
    assert client.get("/orders").get_json() == []


def test_out_of_stock(client, monkeypatch):
    monkeypatch.setattr(cc, "get_item", lambda item_id: {**BOOK, "quantity": 0})
    assert client.post("/purchase/2").status_code == 409
    assert client.get("/orders").get_json() == []


def test_catalog_down(client, monkeypatch):
    def unavailable(item_id):
        raise cc.CatalogUnavailable()
    monkeypatch.setattr(cc, "get_item", unavailable)
    assert client.post("/purchase/2").status_code == 503
    assert client.get("/orders").get_json() == []


def test_stock_depleted_during_purchase(client, monkeypatch):
    monkeypatch.setattr(cc, "get_item", lambda item_id: {**BOOK, "quantity": 1})
    def out_of_stock(item_id):
        raise cc.OutOfStock()
    monkeypatch.setattr(cc, "decrement_stock", out_of_stock)
    assert client.post("/purchase/2").status_code == 409
    assert client.get("/orders").get_json() == []


def test_catalog_unavailable_during_decrement(client, monkeypatch):
    monkeypatch.setattr(cc, "get_item", lambda item_id: BOOK)
    def unavailable(item_id):
        raise cc.CatalogUnavailable()
    monkeypatch.setattr(cc, "decrement_stock", unavailable)
    assert client.post("/purchase/2").status_code == 503
    assert client.get("/orders").get_json() == []


def test_order_database_failure(client, monkeypatch):
    from app import repository
    monkeypatch.setattr(cc, "get_item", lambda item_id: BOOK)
    monkeypatch.setattr(cc, "decrement_stock", lambda item_id: {})
    def fail_to_record(order):
        import sqlite3
        raise sqlite3.OperationalError("disk full")
    monkeypatch.setattr(repository, "add_order", fail_to_record)
    response = client.post("/purchase/2")
    assert response.status_code == 500
    assert "stock may have changed" in response.get_json()["error"]


def test_concurrent_purchases_of_last_copy(client, monkeypatch):
    stock = {"qty": 1}
    def fake_get(item_id):
        return {**BOOK, "quantity": stock["qty"]}
    def fake_decrement(item_id):
        stock["qty"] -= 1
        return {}
    monkeypatch.setattr(cc, "get_item", fake_get)
    monkeypatch.setattr(cc, "decrement_stock", fake_decrement)
    app = client.application
    results = []
    def buy():
        with app.test_client() as worker_client:
            results.append(worker_client.post("/purchase/2").status_code)
    threads = [threading.Thread(target=buy) for _ in range(5)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert results.count(201) == 1
    assert results.count(409) == 4
    assert len(client.get("/orders").get_json()) == 1
