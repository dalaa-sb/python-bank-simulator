"""Supported currencies and exchange rates."""

import logging

import requests

from bank_simulator.config import EXCHANGE_RATE_URL, load_config

logger = logging.getLogger(__name__)

CURRENCY_NAMES = {
    "USD": "US Dollar",
    "EUR": "Euro",
    "GBP": "British Pound",
    "AED": "UAE Dirham",
}


def is_supported(currency: str) -> bool:
    return currency.upper() in CURRENCY_NAMES


def currency_name(currency: str) -> str:
    return CURRENCY_NAMES[currency.upper()]


def _stored_rate(from_currency: str, to_currency: str) -> float | None:
    return load_config().get("exchange_rates", {}).get(f"{from_currency}_to_{to_currency}")


def _checked(rate: float | None, from_currency: str, to_currency: str) -> float:
    if not rate or rate <= 0:
        raise ValueError(f"No exchange rate available from {from_currency} to {to_currency}.")
    return rate


def stored_usd_rate(currency: str) -> float:
    """Approximate value of one unit in USD, for display only."""
    currency = currency.upper()
    if currency == "USD":
        return 1.0
    return _checked(_stored_rate(currency, "USD"), currency, "USD")


def get_exchange_rate(from_currency: str, to_currency: str) -> float:
    """Live rate, or the stored one when offline. Never guesses: a missing rate is an error."""
    try:
        response = requests.get(f"{EXCHANGE_RATE_URL}/{from_currency}", timeout=5)
        response.raise_for_status()
        rate = response.json()["rates"][to_currency]
    except (requests.RequestException, KeyError) as error:
        logger.warning("Live exchange rate unavailable, using the stored one: %s", error)
        rate = _stored_rate(from_currency, to_currency)
    return _checked(rate, from_currency, to_currency)
