# BEGIN TEST ENVIRONMENT ISOLATION
# Set deterministic defaults before importing application modules.
# Individual tests can still override these settings explicitly.
import os

os.environ["SYNCHRONOUS_REPLICATION"] = "false"
# END TEST ENVIRONMENT ISOLATION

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
