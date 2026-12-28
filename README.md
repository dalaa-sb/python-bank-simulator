# Central D Bank: Python banking simulator

A command-line banking simulator with encrypted storage, PIN login and transfers between accounts in different currencies.

It tackles three problems every banking app has: keeping saved data unreadable, storing PINs safely, and making sure a transfer never half-happens.

> Educational project. Don't use it with real money or real personal data. See [DISCLAIMER.md](DISCLAIMER.md).

```text
Enter transfer currency: USD
Enter transfer amount: 10

 Sara transferred 10.00 USD (US Dollar)✅
   From: 10.00 USD ($10.00 USD)
   To: 36.70 AED ($9.91 USD)

   New balance for Sara: 90.00 USD ($90.00 USD)
   New balance for Omar: 36.70 AED ($9.91 USD)
```

## Features

- **PIN login**, with accounts saved between runs
- **Deposits, withdrawals and transfers** in USD, EUR, GBP and AED
- **All-or-nothing transfers**: both balances and the log entry are saved together
- **Live exchange rates**, with stored rates as a fallback when offline
- **Unusual amount alerts** from an Isolation Forest model. It learns from only six sample rows, so it demonstrates the technique and is not real fraud detection
- **AI insights (optional)**: with an OpenAI API key, short explanations of flagged amounts and balance tips
- **Transfer suggestions (experimental, optional)**: a small reinforcement learning demo. Its training only rewards suggesting a transfer, so it shows the training loop and is not useful advice

**Built with** Python, SQLAlchemy, SQLite, cryptography (Fernet), bcrypt, scikit-learn, the OpenAI API and Stable-Baselines3.

## Run it

You need Python 3.12 or newer.

```bash
git clone https://github.com/dalaa-sb/python-bank-simulator.git
cd python-bank-simulator
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env
```

Generate an encryption key and paste it into `.env` as `ENCRYPTION_KEY`:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Start the app:

```bash
python -m bank_simulator
```

Create two accounts, log in to one with its PIN, then follow the menu. Next time, enter the same names and PINs to continue.

For the experimental transfer suggestions, also run `pip install -r requirements-rl.txt`. It installs PyTorch, which is large.

## Settings

All settings are environment variables, read from `.env`. [`.env.example`](.env.example) lists them.

| Variable | Meaning |
|---|---|
| `ENCRYPTION_KEY` | Required. Encrypts the saved data. If you lose it, saved accounts can't be opened |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | Optional. Turn on the AI insights |
| `DATABASE_URL`, `LOG_FILE`, `EXCHANGE_RATE_URL` | Optional. Where data, logs and rates come from |

To change the stored exchange rates or the sample data for alerts, copy `config_sample.json` to `config.json` and edit the copy.

## Security

- **Stored data:** balances and the transaction log are encrypted with Fernet. Names and currencies are not.
- **PINs:** hashed with bcrypt, never stored or shown. Attempts are rate limited.
- **Input:** names, PINs, currencies and amounts are checked in the account code, not only in the menus. Database queries are parameterized through SQLAlchemy.
- **Errors:** the screen shows a plain message. Details go to a local log file, with database values left out.
- **AI:** the model has no tools and can't change anything. Its reply is cleaned, shortened and only shown as text. With an API key set, balances and flagged amounts are sent to OpenAI.
- **Packages:** versions are pinned and scanned with pip-audit on every push.

A 4-digit PIN is easy to guess for someone who has both the database file and enough time, so this is not suitable for real accounts.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
ruff check .
```

GitHub Actions runs the tests, linter, format check and package scan on every push.

## Project structure

```text
bank_simulator/
  cli.py              menus, input and output
  account.py          accounts, deposits, withdrawals and transfers
  currency.py         currencies and exchange rates
  security.py         encryption, PIN hashing and rate limiting
  database.py         tables and connection
  insights.py         unusual amount alerts and OpenAI
  transfer_demo.py    reinforcement learning demo
  config.py           settings
tests/                pytest suite
config_sample.json    stored exchange rates and sample data for alerts
```

## Next steps

- Train the alert model on a larger, realistic dataset
- Support more than two accounts at a time
- Add a simple web interface

## License

MIT. See [LICENSE](LICENSE).
