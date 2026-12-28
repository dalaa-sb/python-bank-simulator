"""Optional AI features. If one fails, the reason is logged and banking carries on without it."""

import logging

import numpy as np
from openai import OpenAI, OpenAIError
from sklearn.ensemble import IsolationForest

from bank_simulator.config import OPENAI_API_KEY, OPENAI_MODEL, load_config
from bank_simulator.currency import CURRENCY_NAMES

logger = logging.getLogger(__name__)

MAX_REPLY_LENGTH = 300

openai_client = OpenAI(api_key=OPENAI_API_KEY, timeout=15) if OPENAI_API_KEY else None


def ask_openai(prompt: str) -> str:
    """Return a short reply, or an empty string if there is no key or the request fails."""
    if openai_client is None:
        return ""
    try:
        response = openai_client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=60,
        )
    except OpenAIError:
        logger.exception("OpenAI request failed")
        return ""
    reply = response.choices[0].message.content or ""
    # The reply is only ever shown as text. Control characters could rewrite the terminal.
    printable = "".join(char for char in reply if char.isprintable())
    return printable.strip()[:MAX_REPLY_LENGTH]


def is_unusual(amount: float, currency: str) -> bool:
    """Compare an amount with the few sample rows in the config file."""
    try:
        samples = np.array(load_config()["anomaly_model_data"])
        model = IsolationForest(contamination=0.1, random_state=42).fit(samples)
        currency_index = list(CURRENCY_NAMES).index(currency.upper())
        return model.predict([[amount, currency_index]])[0] == -1
    except (KeyError, ValueError):
        logger.exception("Could not check the transaction for unusual amounts")
        return False


def explain_unusual(amount: float, currency: str) -> str:
    return ask_openai(
        f"In one short sentence, explain why a {amount} {currency} "
        f"transaction might be flagged as unusual by a bank."
    )


def recommend_action(balance: float, currency: str) -> str:
    return ask_openai(
        f"In one short sentence, suggest a sensible banking action for someone "
        f"with a balance of {balance:.2f} {currency}."
    )
