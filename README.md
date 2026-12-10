# Gram Card Activator

Automated Telegram **Money (Gram)** wallet activator MVP combining a Telegram Bot (`python-telegram-bot`), a Telethon Userbot (`wallet.getUserAddresses#5275dfdd`), TON blockchain verification via Toncenter v2, and non-bounceable `0.01 TON` payouts signed from a 12- or 24-word seed phrase.

## Features

- **Dual Payment Methods**:
  - **TON (`0.1 TON`)**: Unique memo per order (`act_<user_id>_<hex>`), Tonkeeper deep link, and automatic Toncenter v2 polling.
  - **Telegram Stars (`15 ⭐ XTR`)**: Native Telegram invoice (`PreCheckoutQuery` + `SUCCESSFUL_PAYMENT`).
- **Automated Wallet Lookup & Activation**:
  - Resolves target `@username` or user ID's `WalletTg` address via Telethon (`wallet.getUserAddresses#5275dfdd`).
  - Converts destination to non-bounceable (`UQ...`) format and sends `0.01 TON` with `bounce=False` so uninitialized wallets accept funds cleanly.
- **Seed Phrase Auto-Detection**:
  - Supports **12- or 24-word** mnemonics across `WalletV5R1`, `WalletV4R2`, and `WalletTg` (`WALLET_VERSION=auto`).
- **Multi-Language Bot UI (`EN` / `RU` / `UZ`)**:
  - Defaults to **English** (`en`), with persistent per-user switching via `/lang` or the menu button.
- **Replay-Safe SQLite Storage (`orders.db`)**:
  - Atomic order claiming prevents duplicate payouts for the same TON transaction hash or Stars charge ID.
- **Standalone Userbot Lookup (`bot.py`)**:
  - Run `.gram @username` or `.gram <user_id>` in any chat to save a user's Gram wallet address to **Saved Messages**.

## Project Structure

| File | Purpose |
| --- | --- |
| `activator_bot.py` | Main entrypoint running Telegram Bot, Telethon Userbot, and Toncenter payment poller |
| `wallet_service.py` | TON 12/24-word wallet loader (`v5r1`/`v4r2`/`tg`), Toncenter polling, and `send_ton` |
| `gram_lookup.py` | Custom Telethon TL schema (`wallet.getUserAddresses#5275dfdd`) and user resolver |
| `storage.py` | SQLite persistence for user languages and activation orders |
| `locales.py` | Translations for English (`en`), Russian (`ru`), and Uzbek (`uz`) |
| `bot.py` | Standalone `.gram` Saved Messages lookup userbot |
| `test_activator.py` / `test_bot.py` | Unit and coordinator integration tests |

## Setup

1. **Install dependencies** (Python 3.11+):
   ```bash
   pip install -r requirements.txt
   ```

2. **Create `.env` from `.env.example`**:
   ```bash
   cp .env.example .env
   ```
   Fill in:
   - `BOT_TOKEN` — from `@BotFather`
   - `WALLET_MNEMONIC` — 12- or 24-word seed phrase (keep funded with enough TON for payouts + gas)
   - `API_ID` and `API_HASH` — from `https://my.telegram.org` (for a Telethon account with Telegram Money active)
   - `TONCENTER_API_KEY` — from `https://toncenter.com`
   - `ADMIN_CHAT_ID` *(optional)* — Telegram ID for completion/error notifications

3. **Run the Activator Bot**:
   ```bash
   python activator_bot.py
   ```
   On first run, Telethon will prompt for your userbot phone number, login code, and (if enabled) 2FA password to create the local `.session` file.

4. **Run tests**:
   ```bash
   pytest -v
   ```

## Security Notes

- Never commit `.env`, `*.session`, or `*.db` files (all excluded via `.gitignore`).
- User-facing bot messages intentionally hide resolved `UQ...` destination addresses.
