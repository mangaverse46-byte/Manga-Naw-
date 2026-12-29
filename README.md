# Manga Naw — Telegram Manga Bot

Python 3 + aiogram 3 Telegram bot connected to MangaCore Engine.

## Sources
AtheerToon, LavaScans, MangaLik, FareeqX, Azora, MangaDar.

## Setup
1. Copy `.env.example` to `.env`.
2. Set `BOT_TOKEN`, `OWNER_ID`, and `MANGA_API_BASE_URL`.
3. Install: `pip install -r requirements.txt`.
4. Run: `python bot.py`.

Use one polling process per bot token. Never commit `.env` or real credentials.

The bot expects a normalized engine API. Configure endpoint paths in `app/config.py` to match your engine deployment.