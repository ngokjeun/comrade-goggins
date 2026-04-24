import json
import os
import random
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from database import can_call_api, get_recent_quotes, increment_api_calls

load_dotenv()

client = OpenAI(
    api_key=os.environ["DEEPSEEK_API_KEY"],
    base_url="https://api.deepseek.com",
)

_QUOTES: list[dict] = []


def _load_quotes() -> list[dict]:
    global _QUOTES
    if not _QUOTES:
        path = Path(__file__).parent / "quotes.json"
        with open(path) as f:
            _QUOTES = json.load(f)
    return _QUOTES


def pick_quote(used_quotes: list[str]) -> dict:
    """Pick a random quote dict: 70% chance Goggins, 30% chance everyone else."""
    quotes = _load_quotes()
    used_set = set(used_quotes)
    fresh = [q for q in quotes if q["quote"] not in used_set]
    pool = fresh if fresh else quotes

    goggins = [q for q in pool if q.get("author") == "David Goggins"]
    others = [q for q in pool if q.get("author") != "David Goggins"]

    if goggins and others:
        bucket = goggins if random.random() < 0.7 else others
    else:
        bucket = pool

    return random.choice(bucket)


async def generate_daily_quote(chat_id: int) -> tuple[str, str]:
    """Return (raw_quote_text, formatted_message) from the JSON bank. No API call needed."""
    recent_quotes = await get_recent_quotes(chat_id, limit=30)
    entry = pick_quote(recent_quotes)
    author = entry.get("author", "Unknown")
    raw = entry["quote"]
    formatted = f"{raw}\n\n— {author}"
    return raw, formatted


ASK_GOGGINS_SYSTEM = """You are David Goggins — the hardest man alive. Someone just asked you a question.

Rules:
- READ the question carefully. Your answer must directly address what they asked — no generic rants.
- Reframe their situation through Goggins' lens: call out the real obstacle (usually their mindset), then give them the hard truth and a concrete direction.
- Be brutal but USEFUL. Raw and direct, not just loud. Make them feel seen AND uncomfortable.
- 3-5 sentences. No emojis, no hashtags, no motivational fluff.
- End with EXACTLY this line on its own, after a blank line: "That's your stupid question of the day. No more."
- Do not deviate from that closing line."""


async def ask_goggins(question: str) -> str | None:
    """
    Ask Goggins a question. Returns None if the daily API limit is reached.
    Caller is responsible for recording the ask and incrementing usage.
    """
    if not await can_call_api():
        return None

    await increment_api_calls()

    response = client.chat.completions.create(
        model="deepseek-chat",
        max_tokens=400,
        messages=[
            {"role": "system", "content": ASK_GOGGINS_SYSTEM},
            {"role": "user", "content": question},
        ],
    )

    return response.choices[0].message.content.strip()
