"""Exchange rates, encryption and the optional AI features."""

from types import SimpleNamespace

import openai
import pytest

from bank_simulator import currency, insights, security


def test_stored_rate_is_used_offline():
    assert currency.get_exchange_rate("USD", "AED") == 3.67


def test_live_rate_is_used_when_available(monkeypatch):
    response = SimpleNamespace(
        raise_for_status=lambda: None, json=lambda: {"rates": {"AED": 3.6725}}
    )
    monkeypatch.setattr(currency.requests, "get", lambda *args, **kwargs: response)
    assert currency.get_exchange_rate("USD", "AED") == 3.6725


def test_a_missing_rate_is_an_error(monkeypatch):
    monkeypatch.setattr(currency, "load_config", lambda: {"exchange_rates": {}})
    with pytest.raises(ValueError, match="No exchange rate"):
        currency.get_exchange_rate("USD", "AED")


@pytest.mark.parametrize(("key", "message"), [("", "not set"), ("abc", "not a valid key")])
def test_a_bad_encryption_key_is_explained(monkeypatch, key, message):
    monkeypatch.setattr(security, "ENCRYPTION_KEY", key)
    with pytest.raises(security.EncryptionKeyError, match=message):
        security.encrypt("100")


def test_data_saved_with_another_key_is_explained(monkeypatch):
    saved = security.encrypt("100")
    monkeypatch.setattr(security, "ENCRYPTION_KEY", security.Fernet.generate_key().decode())
    with pytest.raises(security.EncryptionKeyError, match="has changed"):
        security.decrypt(saved)


def fake_openai(create):
    completions = SimpleNamespace(create=create)
    return SimpleNamespace(chat=SimpleNamespace(completions=completions))


def reply_with(text):
    message = SimpleNamespace(message=SimpleNamespace(content=text))
    return fake_openai(lambda **kwargs: SimpleNamespace(choices=[message]))


def test_ai_replies_are_cleaned_and_shortened(monkeypatch):
    monkeypatch.setattr(insights, "openai_client", reply_with("\x1b[2JSave more.\n" + "x" * 999))
    reply = insights.recommend_action(100, "USD")
    assert reply.isprintable() and len(reply) == insights.MAX_REPLY_LENGTH


def test_ai_errors_do_not_reach_the_user(monkeypatch):
    def fail(**kwargs):
        raise openai.OpenAIError("Incorrect API key provided: sk-secret")

    monkeypatch.setattr(insights, "openai_client", fake_openai(fail))
    assert insights.explain_unusual(20000, "USD") == ""


def test_large_amounts_are_flagged():
    assert insights.is_unusual(20_000, "USD")
    assert not insights.is_unusual(100, "USD")


def test_a_broken_fraud_config_does_not_stop_banking(monkeypatch):
    monkeypatch.setattr(insights, "load_config", dict)
    assert not insights.is_unusual(20_000, "USD")
