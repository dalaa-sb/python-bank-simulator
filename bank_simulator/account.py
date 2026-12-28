"""Bank accounts: opening them, and moving money in, out and between them."""

import math
import re
from dataclasses import dataclass
from decimal import Decimal

from bank_simulator.currency import get_exchange_rate, is_supported
from bank_simulator.database import AccountRecord, Session, TransactionLog
from bank_simulator.security import check_pin, decrypt, encrypt, hash_pin, is_valid_pin

MAX_BALANCE = Decimal("1000000000")


@dataclass(frozen=True)
class TransferResult:
    """What left the sender and what reached the receiver, each in their own currency."""

    sent: Decimal
    received: Decimal


def is_valid_name(name: str) -> bool:
    return bool(name.strip()) and re.fullmatch(r"[A-Za-z ]+", name.strip()) is not None


def validate_amount(action: str, amount: float, currency: str) -> None:
    if amount <= 0 or not math.isfinite(amount):
        raise ValueError(f"{action} amount must be positive and finite.")
    if not is_supported(currency):
        raise ValueError("Invalid currency.")


class BankAccount:
    """A saved account. Use create() for a new one and open() for an existing one."""

    def __init__(self, owner: str, base_currency: str):
        self.owner = owner
        self.base_currency = base_currency

    @classmethod
    def create(cls, owner: str, balance: float, base_currency: str, pin: str) -> "BankAccount":
        owner, base_currency = owner.strip(), base_currency.upper()
        if not is_valid_name(owner):
            raise ValueError("Invalid owner name.")
        if not math.isfinite(balance) or not 0 <= balance <= MAX_BALANCE:
            raise ValueError("Balance must be non-negative, finite, and within limits.")
        if not is_supported(base_currency):
            raise ValueError("Invalid base currency.")
        if not is_valid_pin(pin):
            raise ValueError("PIN must be exactly 4 digits.")
        if cls.exists(owner):
            raise ValueError("An account with this name already exists.")
        with Session.begin() as session:
            session.add(
                AccountRecord(
                    owner=owner,
                    base_currency=base_currency,
                    hashed_pin=hash_pin(pin),
                    encrypted_balance=encrypt(str(balance)),
                )
            )
        return cls(owner, base_currency)

    @classmethod
    def open(cls, owner: str, pin: str) -> "BankAccount":
        """Open a saved account. The balance, currency and PIN stay as they were."""
        with Session() as session:
            record = session.query(AccountRecord).filter_by(owner=owner.strip()).first()
        if record is None:
            raise ValueError("Account not found.")
        account = cls(record.owner, record.base_currency)
        if not account.authenticate_pin(pin):
            raise ValueError("Invalid PIN.")
        return account

    @staticmethod
    def exists(owner: str) -> bool:
        with Session() as session:
            return session.query(AccountRecord).filter_by(owner=owner.strip()).first() is not None

    @property
    def balance(self) -> Decimal:
        with Session() as session:
            record = session.query(AccountRecord).filter_by(owner=self.owner).one()
            return Decimal(decrypt(record.encrypted_balance))

    def authenticate_pin(self, pin: str) -> bool:
        with Session() as session:
            record = session.query(AccountRecord).filter_by(owner=self.owner).one()
            return check_pin(pin, record.hashed_pin)

    def deposit(self, amount: float, currency: str) -> Decimal:
        """Add money and return the amount added, in the account's currency."""
        validate_amount("Deposit", amount, currency)
        converted = self._to_base_currency(amount, currency)
        new_balance = self.balance + converted
        if new_balance > MAX_BALANCE:
            raise ValueError("Deposit would exceed maximum balance.")
        _save_balances({self: new_balance}, f"Deposit: {amount:.2f} {currency} by {self.owner}")
        return converted

    def withdraw(self, amount: float, currency: str) -> Decimal:
        """Take money out and return the amount taken, in the account's currency."""
        validate_amount("Withdrawal", amount, currency)
        converted = self._to_base_currency(amount, currency)
        balance = self.balance
        if converted > balance:
            raise ValueError(
                f"Insufficient balance. Current balance: {balance:.2f} {self.base_currency}"
            )
        _save_balances(
            {self: balance - converted}, f"Withdrawal: {amount:.2f} {currency} by {self.owner}"
        )
        return converted

    def transfer_to(self, other: "BankAccount", amount: float, currency: str) -> TransferResult:
        if self.owner == other.owner:
            raise ValueError("Cannot transfer to the same account.")
        validate_amount("Transfer", amount, currency)
        sent = self._to_base_currency(amount, currency)
        balance = self.balance
        if sent > balance:
            raise ValueError(
                "Insufficient balance for transfer. "
                f"Current balance: {balance:.2f} {self.base_currency}"
            )
        received = _convert(sent, self.base_currency, other.base_currency)
        other_balance = other.balance + received
        if other_balance > MAX_BALANCE:
            raise ValueError("Transfer would exceed recipient's maximum balance.")
        _save_balances(
            {self: balance - sent, other: other_balance},
            f"Transfer: {amount:.2f} {currency} from {self.owner} to {other.owner}",
        )
        return TransferResult(sent, received)

    def _to_base_currency(self, amount: float, currency: str) -> Decimal:
        return _convert(Decimal(str(amount)), currency.upper(), self.base_currency)


def _convert(amount: Decimal, from_currency: str, to_currency: str) -> Decimal:
    if from_currency == to_currency:
        return amount
    return amount * Decimal(str(get_exchange_rate(from_currency, to_currency)))


def _save_balances(balances: dict[BankAccount, Decimal], log_message: str) -> None:
    """Save every new balance and the log entry together, so either all of it is saved or none."""
    with Session.begin() as session:
        for account, balance in balances.items():
            record = session.query(AccountRecord).filter_by(owner=account.owner).one()
            record.encrypted_balance = encrypt(str(balance))
        session.add(TransactionLog(encrypted_message=encrypt(log_message)))
