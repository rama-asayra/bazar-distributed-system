import pytest
import requests

from app.clients import catalog_client as cc


class FakeResponse:
    def __init__(self, status_code=200, data=None, invalid_json=False):
        self.status_code = status_code
        self.data = data
        self.invalid_json = invalid_json

    def json(self):
        if self.invalid_json:
            raise ValueError("invalid JSON")
        return self.data


def test_get_item_uses_catalog_info_api(monkeypatch):
    def fake_get(url, timeout):
        assert url == f"{cc.CATALOG_URL}/info/2"
        assert timeout == cc.CATALOG_TIMEOUT
        return FakeResponse(data={"title": "RPCs for Noobs", "quantity": 5, "price": 50})
    monkeypatch.setattr(cc.requests, "get", fake_get)
    assert cc.get_item(2)["quantity"] == 5


def test_decrement_uses_catalog_stock_api(monkeypatch):
    def fake_put(url, json, timeout):
        assert url == f"{cc.CATALOG_URL}/update/stock/decrease/2"
        assert json == {"amount": 1}
        assert timeout == cc.CATALOG_TIMEOUT
        return FakeResponse(data={"title": "RPCs for Noobs", "quantity": 4, "price": 50})
    monkeypatch.setattr(cc.requests, "put", fake_put)
    assert cc.decrement_stock(2)["quantity"] == 4


@pytest.mark.parametrize("status,exception", [(404, cc.ItemNotFound), (409, cc.CatalogUnavailable), (500, cc.CatalogUnavailable)])
def test_get_item_http_errors(monkeypatch, status, exception):
    monkeypatch.setattr(cc.requests, "get", lambda url, timeout: FakeResponse(status))
    with pytest.raises(exception):
        cc.get_item(2)


@pytest.mark.parametrize("status,exception", [(404, cc.ItemNotFound), (409, cc.OutOfStock), (500, cc.CatalogUnavailable)])
def test_decrement_http_errors(monkeypatch, status, exception):
    monkeypatch.setattr(cc.requests, "put", lambda url, json, timeout: FakeResponse(status))
    with pytest.raises(exception):
        cc.decrement_stock(2)


def test_get_item_timeout(monkeypatch):
    def timeout(url, timeout):
        raise requests.Timeout("timeout")
    monkeypatch.setattr(cc.requests, "get", timeout)
    with pytest.raises(cc.CatalogUnavailable):
        cc.get_item(2)


def test_decrement_connection_failure(monkeypatch):
    def disconnected(url, json, timeout):
        raise requests.ConnectionError("disconnected")
    monkeypatch.setattr(cc.requests, "put", disconnected)
    with pytest.raises(cc.CatalogUnavailable):
        cc.decrement_stock(2)


@pytest.mark.parametrize("method", ["get", "put"])
def test_invalid_json(monkeypatch, method):
    if method == "get":
        monkeypatch.setattr(cc.requests, "get", lambda url, timeout: FakeResponse(invalid_json=True))
        with pytest.raises(cc.CatalogUnavailable):
            cc.get_item(2)
    else:
        monkeypatch.setattr(cc.requests, "put", lambda url, json, timeout: FakeResponse(invalid_json=True))
        with pytest.raises(cc.CatalogUnavailable):
            cc.decrement_stock(2)


def test_get_item_missing_fields(monkeypatch):
    monkeypatch.setattr(cc.requests, "get", lambda url, timeout: FakeResponse(data={"price": 50}))
    with pytest.raises(cc.CatalogUnavailable):
        cc.get_item(2)
