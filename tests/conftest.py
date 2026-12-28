import os

import pytest
from cryptography.fernet import Fernet

# Set before the app is imported, so tests never touch real data, keys or log files
os.environ.update(
    DATABASE_URL="sqlite://",
    ENCRYPTION_KEY=Fernet.generate_key().decode(),
    OPENAI_API_KEY="",
    LOG_FILE=os.devnull,
)

from bank_simulator import account, cli, currency, database  # noqa: E402


@pytest.fixture(autouse=True)
def clean_bank(monkeypatch):
    """Start every test with an empty database, no network, no waiting and no slow demo."""

    def no_network(*args, **kwargs):
        raise currency.requests.ConnectionError("tests run offline")

    database.Base.metadata.drop_all(database.engine)
    database.create_tables()
    monkeypatch.setattr(currency.requests, "get", no_network)
    monkeypatch.setattr(cli, "rate_limited_action", lambda: None)
    monkeypatch.setattr(cli.transfer_demo, "suggests_transfer", lambda: False)


@pytest.fixture
def sara():
    return account.BankAccount.create("Sara", 100, "USD", "1234")


@pytest.fixture
def omar():
    return account.BankAccount.create("Omar", 5, "AED", "5678")
