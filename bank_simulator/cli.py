"""The menus: asks for input, calls the account code and prints the result."""

import getpass
import logging
import math
import sys
from decimal import Decimal

from bank_simulator import insights, transfer_demo
from bank_simulator.account import MAX_BALANCE, BankAccount, is_valid_name, validate_amount
from bank_simulator.config import LOG_FILE
from bank_simulator.currency import (
    CURRENCY_NAMES,
    currency_name,
    is_supported,
    stored_usd_rate,
)
from bank_simulator.database import create_tables
from bank_simulator.security import (
    EncryptionKeyError,
    get_cipher,
    is_valid_pin,
    rate_limited_action,
)

logger = logging.getLogger(__name__)

MAX_PIN_ATTEMPTS = 3
WIDE_LINE = "=" * 50
NARROW_LINE = "-" * 40


def ask_name(prompt: str) -> str:
    while True:
        name = input(prompt).strip()
        if is_valid_name(name):
            return name
        print("\nPlease do not use numbers or symbols for names. Name must not be empty.")


def ask_starting_balance(owner: str) -> float:
    while True:
        try:
            balance = float(input(f"Enter starting balance for {owner}: ").strip() or "0")
        except ValueError:
            print("\nInvalid input. Please enter a valid number.")
            continue
        if math.isfinite(balance) and 0 <= balance <= MAX_BALANCE:
            return balance
        print("\nStarting balance must be non-negative, finite, and within limits.")


def ask_currency(prompt: str) -> str:
    while True:
        print("\nAvailable currencies:")
        for code, name in CURRENCY_NAMES.items():
            print(f"  {code} - {name} (1 {code} = ${stored_usd_rate(code):.2f} USD)")
        currency = input(prompt).strip().upper()
        if is_supported(currency):
            return currency
        print(f"\nInvalid currency. Supported: {', '.join(CURRENCY_NAMES)}")


def ask_amount(prompt: str) -> float:
    try:
        return float(input(prompt).strip())
    except ValueError:
        raise ValueError("Please enter a valid number.") from None


def ask_pin(owner: str) -> str:
    while True:
        pin = getpass.getpass(f"Enter PIN for {owner} (4 digits, hidden input): ")
        if is_valid_pin(pin):
            return pin
        print("\nPIN must be exactly 4 digits.")


def open_or_create_account(prompt: str, taken: str = "") -> BankAccount | None:
    """Open the saved account with this name after a PIN check, or create a new one."""
    name = ask_name(prompt)
    while name == taken:
        print("\nThe second account needs a different name.")
        name = ask_name(prompt)
    return open_account(name) if BankAccount.exists(name) else create_account(name)


def open_account(name: str) -> BankAccount | None:
    print(f"\n{name} already has an account. Enter its PIN to open it.")
    for _ in range(MAX_PIN_ATTEMPTS):
        try:
            return BankAccount.open(name, ask_pin(name))
        except ValueError as error:
            print(f"\n{error}")
    print("\nToo many wrong PINs.")
    return None


def create_account(name: str) -> BankAccount | None:
    base_currency = ask_currency(f"Choose base currency for {name}: ")
    balance = ask_starting_balance(name)
    try:
        account = BankAccount.create(name, balance, base_currency, ask_pin(name))
    except ValueError as error:
        print(f" Error creating account for {name}: {error}❌")
        return None
    print(f" Account for {name} created successfully!✅")
    return account


def in_usd(amount: Decimal, currency: str) -> str:
    return f"${float(amount) * stored_usd_rate(currency):.2f}"


def show_recommendation(account: BankAccount) -> None:
    tip = insights.recommend_action(account.balance, account.base_currency)
    if tip:
        print(f"    AI Recommendation: {tip}🤖")


def show_balance(account: BankAccount) -> None:
    balance, currency = account.balance, account.base_currency
    print(f"\n👤 Owner: {account.owner}")
    print(f"💰 Balance: {balance:.2f} {currency} ({currency_name(currency)})")
    print(f"💵 USD Equivalent: {in_usd(balance, currency)}")
    show_recommendation(account)


def show_alert(amount: float, currency: str) -> None:
    if not insights.is_unusual(amount, currency):
        return
    alert = " ⚠️ Suspicious transaction detected.⚠️"
    explanation = insights.explain_unusual(amount, currency)
    if explanation:
        alert += f" AI Insight: {explanation}"
    print(f"\n{alert}")


def show_new_balance(account: BankAccount, converted: Decimal) -> None:
    currency = account.base_currency
    print(f"   Converted to: {converted:.2f} {currency} ({currency_name(currency)})")
    print(f"   USD Equivalent: {in_usd(converted, currency)}")
    print(f"   New balance: {account.balance:.2f} {currency}")
    show_recommendation(account)


def ask_transaction(action: str) -> tuple[float, str]:
    """Ask for a currency and an amount, and warn if the amount looks unusual."""
    currency = ask_currency(f"Enter {action.lower()} currency: ")
    amount = ask_amount(f"Enter {action.lower()} amount: ")
    rate_limited_action()
    validate_amount(action, amount, currency)
    show_alert(amount, currency)
    return amount, currency


def deposit(account: BankAccount) -> None:
    amount, currency = ask_transaction("Deposit")
    converted = account.deposit(amount, currency)
    print(f"\n Deposited {amount:.2f} {currency} ({currency_name(currency)})✅")
    show_new_balance(account, converted)


def withdraw(account: BankAccount) -> None:
    amount, currency = ask_transaction("Withdrawal")
    converted = account.withdraw(amount, currency)
    print(f"\nWithdrew {amount:.2f} {currency} ({currency_name(currency)})✅ ")
    show_new_balance(account, converted)


def transfer(sender: BankAccount, receiver: BankAccount) -> None:
    print(f"\n Transfer to: {receiver.owner} ({receiver.base_currency})📤")
    amount, currency = ask_transaction("Transfer")
    result = sender.transfer_to(receiver, amount, currency)

    print(f"\n {sender.owner} transferred {amount:.2f} {currency} ({currency_name(currency)})✅")
    for label, account, moved in (
        ("From", sender, result.sent),
        ("To", receiver, result.received),
    ):
        code = account.base_currency
        print(f"   {label}: {moved:.2f} {code} ({in_usd(moved, code)} USD)")
    print()
    for account in (sender, receiver):
        balance, code = account.balance, account.base_currency
        print(
            f"   New balance for {account.owner}: {balance:.2f} {code} "
            f"({in_usd(balance, code)} USD)"
        )
    if transfer_demo.suggests_transfer():
        print(f"\n    AI Suggests: Transfer 10% of balance to {receiver.owner}.🤖")


def account_menu(account: BankAccount, other: BankAccount) -> None:
    actions = {
        "1": lambda: show_balance(account),
        "2": lambda: deposit(account),
        "3": lambda: withdraw(account),
        "4": lambda: transfer(account, other),
    }
    while True:
        print(f"\n{NARROW_LINE}\n           ACCOUNT MENU\n{NARROW_LINE}")
        print("\nWhat do you want to do?")
        print("1) Check balance")
        print("2) Deposit money")
        print("3) Withdraw money")
        print("4) Transfer money")
        print("5) Go back to account selection")
        choice = input("\nChoose 1-5: ").strip()

        if choice == "5":
            print("\nReturning to main menu...🔙 ")
            return
        if choice not in actions:
            print("\nInvalid choice. Try again.❌ ")
            continue
        try:
            actions[choice]()
        except ValueError as error:
            print(f"\n Error: {error}❌")
        except EncryptionKeyError:
            raise
        except Exception:
            logger.exception("Unexpected error in the account menu")
            print(f"\n Something went wrong. The details are in {LOG_FILE}.❌")


def main_menu(first: BankAccount, second: BankAccount) -> None:
    accounts = {"1": (first, second), "2": (second, first)}
    while True:
        print(f"\n{WIDE_LINE}\n           MAIN MENU\n{WIDE_LINE}")
        print("\nChoose the account you want to use:")
        print(f"1) {first.owner} ({first.base_currency})")
        print(f"2) {second.owner} ({second.base_currency})")
        print("3) Exit")
        choice = input("\nChoose 1, 2, or 3: ").strip()

        if choice == "3":
            print(f"\n{WIDE_LINE}\n  Thank you for choosing Central D Bank!")
            print(f"               Until next time. 👋\n{WIDE_LINE}")
            return
        if choice not in accounts:
            print("\n Invalid choice. Try again.❌")
            continue

        account, other = accounts[choice]
        rate_limited_action()
        if not account.authenticate_pin(
            getpass.getpass(f"Enter PIN for account of {account.owner}: ")
        ):
            print(" Invalid PIN. Access denied.❌")
            continue
        print("\n Access granted!✅")
        print(f'You are currently using account of "{account.owner}" ({account.base_currency}).')
        account_menu(account, other)


def run() -> None:
    get_cipher()  # stop here if the key is missing, not after all the questions
    print("Initializing database...")
    create_tables()
    print("Database ready!")

    print(f"\n{WIDE_LINE}\n      WELCOME TO CENTRAL D BANK\n{WIDE_LINE}")
    print("\n💱 Available Currencies with USD Exchange Rates:")
    for code, name in CURRENCY_NAMES.items():
        print(f"   {code}: {name} | 1 {code} = ${stored_usd_rate(code):.2f} USD")
    print()

    first = open_or_create_account("Enter name for first account: ")
    if first is None:
        return
    second = open_or_create_account("\nEnter name for second account: ", taken=first.owner)
    if second is None:
        return

    print(f"\n{WIDE_LINE}\n            ACCOUNTS READY\n{WIDE_LINE}")
    print("\nAccount 1:")
    show_balance(first)
    print("\nAccount 2:")
    show_balance(second)
    main_menu(first, second)


def main() -> None:
    logging.basicConfig(
        filename=LOG_FILE,
        level=logging.WARNING,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    try:
        run()
    except (KeyboardInterrupt, EOFError):
        sys.exit("\n\nOperation cancelled.")
    except EncryptionKeyError as error:
        sys.exit(f"\n{error}")
    except Exception:
        logger.exception("Unexpected error")
        sys.exit(f"\nSomething went wrong. The details are in {LOG_FILE}.")
