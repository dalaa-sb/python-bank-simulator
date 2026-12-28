import pytest

from bank_simulator import cli, security


@pytest.fixture
def run(monkeypatch, capsys):
    """Run the app with typed answers and PINs, and return what it showed."""

    def run_app(typed, pins):
        typed, pins = iter(typed), iter(pins)
        monkeypatch.setattr("builtins.input", lambda prompt="": next(typed))
        monkeypatch.setattr(cli.getpass, "getpass", lambda prompt="": next(pins))
        cli.main()
        return capsys.readouterr().out

    return run_app


NEW_ACCOUNTS = ["Sara", "USD", "100", "Omar", "AED", "0"]


def test_running_the_app_twice_reopens_the_saved_accounts(run):
    run([*NEW_ACCOUNTS, "1", "4", "USD", "10", "5", "3"], ["1234", "5678", "1234"])
    output = run(["Sara", "Omar", "3"], ["0000", "1234", "5678"])
    assert "Invalid PIN" in output
    assert "Balance: 90.00 USD" in output and "Balance: 36.70 AED" in output


def test_three_wrong_pins_end_the_attempt(sara, run):
    assert "Too many wrong PINs" in run(["Sara"], ["0000"] * 3)


def test_wrong_pin_does_not_open_the_account_menu(run):
    output = run([*NEW_ACCOUNTS, "1", "3"], ["1234", "5678", "9999"])
    assert "Access denied" in output and "ACCOUNT MENU" not in output


def test_a_mistyped_amount_gets_a_clear_message(run):
    output = run([*NEW_ACCOUNTS, "1", "2", "USD", "ten", "5", "3"], ["1234", "5678", "1234"])
    assert "Please enter a valid number." in output


def test_unexpected_errors_hide_the_details(run, monkeypatch):
    def fail(*args):
        raise RuntimeError("secret path /srv/bank.db")

    monkeypatch.setattr(cli.BankAccount, "deposit", fail)
    output = run([*NEW_ACCOUNTS, "1", "2", "USD", "10", "5", "3"], ["1234", "5678", "1234"])
    assert "Something went wrong" in output and "secret path" not in output


def test_a_missing_key_stops_the_app_before_any_question(monkeypatch):
    monkeypatch.setattr(security, "ENCRYPTION_KEY", "")
    with pytest.raises(SystemExit, match="ENCRYPTION_KEY is not set"):
        cli.main()


def test_ctrl_c_closes_the_app_cleanly(monkeypatch):
    def interrupt(prompt=""):
        raise KeyboardInterrupt

    monkeypatch.setattr("builtins.input", interrupt)
    with pytest.raises(SystemExit, match="Operation cancelled"):
        cli.main()
