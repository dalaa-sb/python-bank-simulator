"""Encryption of stored data, PIN hashing and rate limiting."""

import bcrypt
from cryptography.fernet import Fernet, InvalidToken
from ratelimit import limits, sleep_and_retry

from bank_simulator.config import ENCRYPTION_KEY

PIN_LENGTH = 4


class EncryptionKeyError(Exception):
    """The encryption key is missing, malformed, or not the one the data was saved with."""


def get_cipher() -> Fernet:
    if not ENCRYPTION_KEY:
        raise EncryptionKeyError("ENCRYPTION_KEY is not set. See the setup steps in the README.")
    try:
        return Fernet(ENCRYPTION_KEY.encode())
    except ValueError as error:
        raise EncryptionKeyError(
            "ENCRYPTION_KEY is not a valid key. See the setup steps in the README."
        ) from error


def encrypt(text: str) -> str:
    return get_cipher().encrypt(text.encode()).decode()


def decrypt(text: str) -> str:
    try:
        return get_cipher().decrypt(text.encode()).decode()
    except InvalidToken as error:
        raise EncryptionKeyError(
            "The saved data can't be read. ENCRYPTION_KEY has changed since it was saved."
        ) from error


def is_valid_pin(pin: str) -> bool:
    return len(pin) == PIN_LENGTH and pin.isascii() and pin.isdigit()


def hash_pin(pin: str) -> str:
    return bcrypt.hashpw(pin.encode(), bcrypt.gensalt()).decode()


def check_pin(pin: str, hashed_pin: str) -> bool:
    return bcrypt.checkpw(pin.encode(), hashed_pin.encode())


@sleep_and_retry
@limits(calls=5, period=60)
def rate_limited_action() -> None:
    """Allow 5 calls a minute, then wait. Slows down PIN guessing and repeated transactions."""
