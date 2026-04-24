import os
import aiosqlite
from datetime import datetime, date

DB_PATH = os.getenv("DB_PATH", "goggins_bot.db")

DAILY_API_LIMIT = 5000
DAILY_USER_ASK_LIMIT = 10


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS subscribers (
                chat_id INTEGER PRIMARY KEY,
                username TEXT,
                subscribed_at TEXT
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS chat_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS sent_quotes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                quote TEXT NOT NULL,
                sent_at TEXT NOT NULL
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS api_usage (
                date TEXT PRIMARY KEY,
                call_count INTEGER NOT NULL DEFAULT 0
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS ask_goggins_log (
                chat_id INTEGER NOT NULL,
                asked_date TEXT NOT NULL,
                ask_count INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (chat_id, asked_date)
            )
        """)
        await db.commit()


async def subscribe(chat_id: int, username: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO subscribers (chat_id, username, subscribed_at) VALUES (?, ?, ?)",
            (chat_id, username, datetime.utcnow().isoformat()),
        )
        await db.commit()


async def unsubscribe(chat_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM subscribers WHERE chat_id = ?", (chat_id,))
        await db.commit()


async def get_all_subscribers() -> list[int]:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT chat_id FROM subscribers") as cursor:
            rows = await cursor.fetchall()
    return [r[0] for r in rows]


async def is_subscribed(chat_id: int) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT 1 FROM subscribers WHERE chat_id = ?", (chat_id,)
        ) as cursor:
            return await cursor.fetchone() is not None


async def save_message(chat_id: int, role: str, content: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO chat_history (chat_id, role, content, created_at) VALUES (?, ?, ?, ?)",
            (chat_id, role, content, datetime.utcnow().isoformat()),
        )
        await db.commit()


async def get_recent_history(chat_id: int, limit: int = 20) -> list[dict]:
    """Returns the last `limit` messages for a chat, oldest first."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            """
            SELECT role, content FROM (
                SELECT role, content, created_at
                FROM chat_history
                WHERE chat_id = ?
                ORDER BY created_at DESC
                LIMIT ?
            ) ORDER BY created_at ASC
            """,
            (chat_id, limit),
        ) as cursor:
            rows = await cursor.fetchall()
    return [{"role": r[0], "content": r[1]} for r in rows]


async def save_sent_quote(chat_id: int, quote: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO sent_quotes (chat_id, quote, sent_at) VALUES (?, ?, ?)",
            (chat_id, quote, datetime.utcnow().isoformat()),
        )
        await db.commit()


async def get_recent_quotes(chat_id: int, limit: int = 5) -> list[str]:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT quote FROM sent_quotes WHERE chat_id = ? ORDER BY sent_at DESC LIMIT ?",
            (chat_id, limit),
        ) as cursor:
            rows = await cursor.fetchall()
    return [r[0] for r in rows]


async def get_daily_api_calls() -> int:
    today = date.today().isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT call_count FROM api_usage WHERE date = ?", (today,)
        ) as cursor:
            row = await cursor.fetchone()
    return row[0] if row else 0


async def increment_api_calls() -> int:
    """Increment today's API call count and return the new total."""
    today = date.today().isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO api_usage (date, call_count) VALUES (?, 1) "
            "ON CONFLICT(date) DO UPDATE SET call_count = call_count + 1",
            (today,),
        )
        await db.commit()
        async with db.execute(
            "SELECT call_count FROM api_usage WHERE date = ?", (today,)
        ) as cursor:
            row = await cursor.fetchone()
    return row[0]


async def can_call_api() -> bool:
    return await get_daily_api_calls() < DAILY_API_LIMIT


async def get_user_asks_today(chat_id: int) -> int:
    today = date.today().isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT ask_count FROM ask_goggins_log WHERE chat_id = ? AND asked_date = ?",
            (chat_id, today),
        ) as cursor:
            row = await cursor.fetchone()
    return row[0] if row else 0


async def has_asked_today(chat_id: int) -> bool:
    return await get_user_asks_today(chat_id) >= DAILY_USER_ASK_LIMIT


async def record_ask(chat_id: int):
    today = date.today().isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO ask_goggins_log (chat_id, asked_date, ask_count) VALUES (?, ?, 1) "
            "ON CONFLICT(chat_id, asked_date) DO UPDATE SET ask_count = ask_count + 1",
            (chat_id, today),
        )
        await db.commit()
