import os
import sys
from decimal import Decimal
from pathlib import Path

import pytest
from cryptography.fernet import Fernet

os.environ.update(DATABASE_URL="sqlite://", ENCRYPTION_KEY=Fernet.generate_key().decode(), OPENAI_API_KEY="")
sys.path.insert(0, str(Path(__file__).parent.parent))
import bankSimulator as bank


@pytest.fixture(autouse=True)
def clean_bank(monkeypatch):
    bank.Base.metadata.drop_all(bank.engine)
    bank.Base.metadata.create_all(bank.engine)
    monkeypatch.setattr(bank, "rate_limited_action", lambda: None)
    monkeypatch.setattr(bank, "get_exchange_rate", lambda a, b: {"USD_AED": 3.67}[f"{a}_{b}"])
    monkeypatch.setattr(bank.BankAccount, "_auto_suggest_transfer", lambda self, other: "")


def test_an_existing_account_is_never_overwritten():
    bank.BankAccount("Sara", 500, "USD", "1234")
    with pytest.raises(ValueError, match="already exists"):
        bank.BankAccount("Sara", 1_000_000, "AED", "9999")
    saved = bank.BankAccount.open("Sara", "1234")
    assert (saved.balance, saved.base_currency) == (Decimal("500"), "USD")


def test_opening_an_account_needs_its_pin():
    bank.BankAccount("Sara", 500, "USD", "1234")
    with pytest.raises(ValueError, match="Invalid PIN"):
        bank.BankAccount.open("Sara", "9999")


def test_transfer_converts_the_currency():
    sender, receiver = bank.BankAccount("Sara", 100, "USD", "1234"), bank.BankAccount("Omar", 0, "AED", "5678")
    sender.transfer_to(receiver, 10, "USD")
    assert (sender.balance, receiver.balance) == (Decimal("90"), Decimal("36.7"))


def test_a_failed_transfer_changes_nothing(monkeypatch):
    sender, receiver = bank.BankAccount("Sara", 100, "USD", "1234"), bank.BankAccount("Omar", 5, "USD", "5678")
    real_encrypt, calls = bank.encrypt, []

    def fail_on_second_save(text):
        calls.append(text)
        if len(calls) == 2:
            raise RuntimeError("disk full")
        return real_encrypt(text)

    monkeypatch.setattr(bank, "encrypt", fail_on_second_save)
    with pytest.raises(RuntimeError):
        sender.transfer_to(receiver, 10, "USD")
    assert (sender.balance, receiver.balance) == (Decimal("100"), Decimal("5"))


def test_cannot_withdraw_more_than_the_balance():
    account = bank.BankAccount("Sara", 100, "USD", "1234")
    with pytest.raises(ValueError, match="Insufficient"):
        account.withdraw(100.01, "USD")
    assert account.balance == Decimal("100")


@pytest.mark.parametrize("amount", [0, -5, float("nan"), float("inf")])
def test_invalid_amounts_are_refused(amount):
    with pytest.raises(ValueError):
        bank.BankAccount("Sara", 100, "USD", "1234").deposit(amount, "USD")


def test_large_balances_keep_their_cents():
    account = bank.BankAccount("Sara", 999_999_990.55, "USD", "1234")
    account.deposit(1.01, "USD")
    assert account.balance == Decimal("999999991.56")


def test_balance_and_pin_are_not_stored_in_plain_text():
    bank.BankAccount("Sara", 4321, "USD", "1234")
    with bank.Session() as session:
        record = session.query(bank.AccountRecord).one()
    assert "4321" not in record.encrypted_balance and "1234" not in record.hashed_pin


class TestExchangeRates:
    @pytest.fixture(autouse=True)
    def offline(self, monkeypatch):
        def no_network(*args, **kwargs):
            raise bank.requests.ConnectionError
        monkeypatch.undo()
        monkeypatch.setattr(bank.requests, "get", no_network)

    def test_stored_rate_is_used_offline(self):
        assert bank.get_exchange_rate("USD", "AED") == bank.load_config()["exchange_rates"]["USD_to_AED"]

    def test_a_missing_rate_is_an_error(self, monkeypatch):
        monkeypatch.setattr(bank, "load_config", lambda: {"exchange_rates": {}})
        with pytest.raises(ValueError, match="No exchange rate"):
            bank.get_exchange_rate("USD", "AED")


def test_running_the_app_twice_reopens_the_saved_accounts(monkeypatch, capsys):
    def run(typed, pins):
        typed, pins = iter(typed), iter(pins)
        monkeypatch.setattr("builtins.input", lambda prompt="": next(typed))
        monkeypatch.setattr(bank.getpass, "getpass", lambda prompt="": next(pins))
        bank.main()

    run(["Sara", "USD", "100", "Omar", "AED", "0", "1", "4", "USD", "10", "5", "3"], ["1234", "5678", "1234"])
    capsys.readouterr()
    run(["Sara", "Omar", "3"], ["0000", "1234", "5678"])
    output = capsys.readouterr().out
    assert "Invalid PIN" in output
    assert "Balance: 90.00 USD" in output and "Balance: 36.70 AED" in output


def test_three_wrong_pins_end_the_attempt(monkeypatch):
    bank.BankAccount("Sara", 100, "USD", "1234")
    monkeypatch.setattr("builtins.input", lambda prompt="": "Sara")
    monkeypatch.setattr(bank.getpass, "getpass", lambda prompt="": "0000")
    assert bank.open_or_create_account("Name: ") is None
