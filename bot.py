import asyncio
import logging
import os

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from database import (
    can_call_api,
    get_all_subscribers,
    get_daily_api_calls,
    get_user_asks_today,
    has_asked_today,
    init_db,
    is_subscribed,
    record_ask,
    save_sent_quote,
    subscribe,
    unsubscribe,
)
from database import DAILY_USER_ASK_LIMIT
from quote_generator import ask_goggins, generate_daily_quote

load_dotenv()

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
DAILY_HOUR = int(os.getenv("DAILY_QUOTE_HOUR", "7"))
DAILY_MINUTE = int(os.getenv("DAILY_QUOTE_MINUTE", "0"))


# ── Command handlers ──────────────────────────────────────────────────────────


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    username = update.effective_user.username or update.effective_user.first_name

    if await is_subscribed(chat_id):
        await update.message.reply_text(
            "You're already subscribed. Daily quote drops every morning. Stay hard."
        )
        return

    await subscribe(chat_id, username)
    await update.message.reply_text(
        "Subscribed. Every morning I'll hit you with a quote. No excuses, no off days.\n\n"
        "Commands:\n"
        "/quote – get a quote right now\n"
        "/ask [question] – ask Goggins one question (once a day)\n"
        "/stop – unsubscribe"
    )


async def cmd_stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    await unsubscribe(chat_id)
    await update.message.reply_text(
        "Unsubscribed. That's quitting. You know what Goggins would say."
    )


async def cmd_quote(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    try:
        raw, formatted = await generate_daily_quote(chat_id)
        await save_sent_quote(chat_id, raw)
        await update.message.reply_text(formatted)
    except Exception as e:
        logger.error("Quote failed: %s", e)
        await update.message.reply_text("Something broke. Try again.")


async def cmd_ask(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    question = " ".join(context.args).strip() if context.args else ""

    if not question:
        used = await get_user_asks_today(chat_id)
        remaining = DAILY_USER_ASK_LIMIT - used
        await update.message.reply_text(
            f"Usage: /ask [your question]\n"
            f"You have {remaining}/{DAILY_USER_ASK_LIMIT} questions left today."
        )
        return

    if await has_asked_today(chat_id):
        await update.message.reply_text(
            f"You've used all {DAILY_USER_ASK_LIMIT} questions for today. Come back tomorrow."
        )
        return

    if not await can_call_api():
        await update.message.reply_text(
            "The bot has hit its daily limit. Ask again tomorrow."
        )
        return

    await update.message.reply_text("...")

    try:
        reply = await ask_goggins(question)
        await record_ask(chat_id)
        used_after = await get_user_asks_today(chat_id)
        remaining = DAILY_USER_ASK_LIMIT - used_after
        footer = f"\n\n({remaining} question{'s' if remaining != 1 else ''} left today)" if remaining > 0 else ""
        await update.message.reply_text(reply + footer)
    except Exception as e:
        logger.error("Ask Goggins failed: %s", e)
        await update.message.reply_text("Something went wrong. Try again.")


# ── Daily broadcast ───────────────────────────────────────────────────────────


async def send_daily_quotes(app: Application):
    subscribers = await get_all_subscribers()
    logger.info("Sending daily quotes to %d subscribers", len(subscribers))

    for chat_id in subscribers:
        try:
            raw, formatted = await generate_daily_quote(chat_id)
            await save_sent_quote(chat_id, raw)
            await app.bot.send_message(chat_id=chat_id, text=formatted)
        except Exception as e:
            logger.error("Failed to send to %d: %s", chat_id, e)


# ── Main ──────────────────────────────────────────────────────────────────────


def main():
    asyncio.run(run())


async def run():
    await init_db()

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("stop", cmd_stop))
    app.add_handler(CommandHandler("quote", cmd_quote))
    app.add_handler(CommandHandler("ask", cmd_ask))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_unknown))

    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        send_daily_quotes,
        trigger=CronTrigger(hour=DAILY_HOUR, minute=DAILY_MINUTE),
        args=[app],
        id="daily_quote",
    )
    scheduler.start()
    logger.info("Scheduler started — daily quotes at %02d:%02d UTC", DAILY_HOUR, DAILY_MINUTE)

    await app.initialize()
    await app.start()
    await app.updater.start_polling(drop_pending_updates=True)

    logger.info("Bot is running. Press Ctrl+C to stop.")

    try:
        await asyncio.Event().wait()
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        scheduler.shutdown()
        await app.updater.stop()
        await app.stop()
        await app.shutdown()


async def handle_unknown(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Use /quote for a quote or /ask [question] to ask Goggins something."
    )


if __name__ == "__main__":
    main()
