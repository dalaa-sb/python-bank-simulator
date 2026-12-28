from decimal import Decimal

import pytest

from bank_simulator import account
from bank_simulator.account import BankAccount, is_valid_name
from bank_simulator.database import AccountRecord, Session, TransactionLog


def test_an_existing_account_is_never_overwritten(sara):
    with pytest.raises(ValueError, match="already exists"):
        BankAccount.create("Sara", 1_000_000, "AED", "9999")
    saved = BankAccount.open("Sara", "1234")
    assert (saved.balance, saved.base_currency) == (Decimal("100"), "USD")


def test_opening_an_account_needs_its_pin(sara):
    with pytest.raises(ValueError, match="Invalid PIN"):
        BankAccount.open("Sara", "9999")


def test_opening_an_unknown_account_fails():
    with pytest.raises(ValueError, match="not found"):
        BankAccount.open("Nobody", "1234")


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"owner": "Sara1"}, "owner name"),
        ({"owner": "  "}, "owner name"),
        ({"balance": -1}, "Balance"),
        ({"balance": float("nan")}, "Balance"),
        ({"balance": 1_000_000_001}, "Balance"),
        ({"base_currency": "XYZ"}, "base currency"),
        ({"pin": "123"}, "PIN"),
        ({"pin": "١٢٣٤"}, "PIN"),
        ({"pin": ""}, "PIN"),
    ],
)
def test_invalid_account_details_are_refused(changes, message):
    details = {"owner": "Sara", "balance": 0, "base_currency": "USD", "pin": "1234"} | changes
    with pytest.raises(ValueError, match=message):
        BankAccount.create(**details)


def test_names_with_symbols_are_refused():
    assert is_valid_name("Sara Ali")
    assert not is_valid_name("Sara'; DROP TABLE accounts;--")
    assert not is_valid_name("Sara\nAli")


def test_transfer_converts_the_currency(sara, omar):
    result = sara.transfer_to(omar, 10, "USD")
    assert (result.sent, result.received) == (Decimal("10"), Decimal("36.70"))
    assert (sara.balance, omar.balance) == (Decimal("90"), Decimal("41.70"))


def test_a_failed_transfer_changes_nothing(sara, omar, monkeypatch):
    real_encrypt, calls = account.encrypt, []

    def fail_on_second_save(text):
        calls.append(text)
        if len(calls) == 2:
            raise RuntimeError("disk full")
        return real_encrypt(text)

    monkeypatch.setattr(account, "encrypt", fail_on_second_save)
    with pytest.raises(RuntimeError):
        sara.transfer_to(omar, 10, "USD")
    assert (sara.balance, omar.balance) == (Decimal("100"), Decimal("5"))


def test_cannot_transfer_to_yourself(sara):
    with pytest.raises(ValueError, match="same account"):
        sara.transfer_to(BankAccount.open("Sara", "1234"), 10, "USD")


def test_cannot_transfer_more_than_the_balance(sara, omar):
    with pytest.raises(ValueError, match="Insufficient"):
        sara.transfer_to(omar, 100.01, "USD")
    assert (sara.balance, omar.balance) == (Decimal("100"), Decimal("5"))


def test_cannot_withdraw_more_than_the_balance(sara):
    with pytest.raises(ValueError, match="Insufficient"):
        sara.withdraw(100.01, "USD")
    assert sara.balance == Decimal("100")


def test_cannot_go_over_the_maximum_balance(sara):
    with pytest.raises(ValueError, match="maximum balance"):
        sara.deposit(1_000_000_000, "USD")
    assert sara.balance == Decimal("100")


@pytest.mark.parametrize("action", ["deposit", "withdraw"])
@pytest.mark.parametrize("amount", [0, -5, float("nan"), float("inf")])
def test_invalid_amounts_are_refused(sara, action, amount):
    with pytest.raises(ValueError, match="positive and finite"):
        getattr(sara, action)(amount, "USD")


def test_large_balances_keep_their_cents():
    rich = BankAccount.create("Rich", 999_999_990.55, "USD", "1234")
    rich.deposit(1.01, "USD")
    assert rich.balance == Decimal("999999991.56")


def test_nothing_sensitive_is_stored_in_plain_text(sara):
    sara.deposit(4321, "USD")
    with Session() as session:
        record = session.query(AccountRecord).one()
        entry = session.query(TransactionLog).one()
    assert "4421" not in record.encrypted_balance
    assert "1234" not in record.hashed_pin
    assert "4321" not in entry.encrypted_message
