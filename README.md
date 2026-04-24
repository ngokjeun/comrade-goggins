# Goggins Quote Bot

A Telegram bot that sends daily Goggins-inspired quotes. Free to use, free to host.

## Features

- Daily quotes every morning (configurable time, UTC)
- `/quote` to get a quote on demand
- Talks back — send any message and it replies Goggins-style
- Occasionally references things you've talked about in previous chats (40% of the time)
- Never repeats the same quote twice

## Setup

### 1. Get a Telegram bot token

Message [@BotFather](https://t.me/BotFather) on Telegram:
```
/newbot
```
Copy the token it gives you.

### 2. Get an Anthropic API key

Sign up at [console.anthropic.com](https://console.anthropic.com) and create an API key.  
New accounts get free credits — enough for months of daily quotes.

### 3. Configure environment

```bash
cp .env.example .env
```

Edit `.env`:
```
TELEGRAM_BOT_TOKEN=your_token_here
ANTHROPIC_API_KEY=your_key_here
DAILY_QUOTE_HOUR=7     # UTC hour to send daily quote
DAILY_QUOTE_MINUTE=0
```

### 4. Install and run

```bash
pip install -r requirements.txt
python bot.py
```

## Free hosting options

### Railway (recommended — easiest)
1. Push this folder to a GitHub repo
2. Go to [railway.app](https://railway.app) → New Project → Deploy from GitHub
3. Add your env vars in the Railway dashboard
4. Done. Free tier runs 24/7.

### Render
1. Push to GitHub
2. [render.com](https://render.com) → New → Web Service → connect repo
3. Build command: `pip install -r requirements.txt`
4. Start command: `python bot.py`
5. Add env vars → Deploy

### Run locally (simplest)
Just keep the terminal open or use `screen`/`tmux`:
```bash
screen -S goggins-bot
python bot.py
# Ctrl+A, D to detach
```

## Commands

| Command | Description |
|---------|-------------|
| `/start` | Subscribe to daily quotes |
| `/stop` | Unsubscribe |
| `/quote` | Get a quote right now |
| (any text) | Chat with the bot — it replies Goggins-style |
