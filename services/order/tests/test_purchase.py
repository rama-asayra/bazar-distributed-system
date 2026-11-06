import threading

from app.clients import catalog_client as cc

BOOK = {"title": "RPCs for Noobs", "quantity": 5, "price": 50}


def test_successful_purchase(client, monkeypatch):
    monkeypatch.setattr(cc, "get_item", lambda i: BOOK)
    monkeypatch.setattr(cc, "decrement_stock", lambda i: {})

    resp = client.post("/purchase/2")

    assert resp.status_code == 201
    assert "bought book RPCs for Noobs" in resp.get_json()["message"]
    assert len(client.get("/orders").get_json()) == 1


def test_item_not_found(client, monkeypatch):
    def raise_nf(i):
        raise cc.ItemNotFound()
    monkeypatch.setattr(cc, "get_item", raise_nf)

    resp = client.post("/purchase/99")

    assert resp.status_code == 404
    assert client.get("/orders").get_json() == []


def test_out_of_stock(client, monkeypatch):
    monkeypatch.setattr(cc, "get_item", lambda i: {**BOOK, "quantity": 0})

    resp = client.post("/purchase/2")

    assert resp.status_code == 409
    assert client.get("/orders").get_json() == []


def test_catalog_down(client, monkeypatch):
    def raise_down(i):
        raise cc.CatalogUnavailable()
    monkeypatch.setattr(cc, "get_item", raise_down)

    resp = client.post("/purchase/2")

    assert resp.status_code == 503
    assert client.get("/orders").get_json() == []


def test_concurrent_purchases_of_last_copy(client, monkeypatch):
    # Fake catalog with exactly ONE copy left.
    stock = {"qty": 1}

    def fake_get(i):
        return {**BOOK, "quantity": stock["qty"]}

    def fake_dec(i):
        stock["qty"] -= 1
        return {}

    monkeypatch.setattr(cc, "get_item", fake_get)
    monkeypatch.setattr(cc, "decrement_stock", fake_dec)

    results = []

    def buy():
        results.append(client.post("/purchase/2").status_code)

    threads = [threading.Thread(target=buy) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    # Exactly one buyer wins, the others get "out of stock".
    assert results.count(201) == 1
    assert results.count(409) == 4
    assert len(client.get("/orders").get_json()) == 1