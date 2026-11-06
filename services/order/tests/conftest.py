import pytest

from app import repository


@pytest.fixture
def client(tmp_path, monkeypatch):
    # Use a temporary DB file so tests never touch the real orders.db.
    monkeypatch.setattr(repository, "DB_PATH", str(tmp_path / "test_orders.db"))

    from app import create_app
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()