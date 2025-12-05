import logging
from datetime import datetime, timedelta

from telegram import (
    Update,
    ChatPermissions,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

# ----------------- CONFIG -----------------
TOKEN = "8489388555:AAHn_iQQ4gkJ27Y-4_PjEGJnG-pkAqlAPAE"   # ← put your token here
PROMO_CHANNEL = "https://t.me/featheredthoughts"
WARN_LIMIT = 3  # auto-action after this many warns (you can change)
# ------------------------------------------

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


# ---------- UTILS: ADMIN CHECKS ----------

async def is_user_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Return True if the user who sent the command is admin in this chat."""
    chat = update.effective_chat
    user = update.effective_user

    member = await context.bot.get_chat_member(chat.id, user.id)
    if member.status in ("administrator", "creator"):
        return True

    await update.message.reply_text("❌ Only group admins can use this command.")
    return False


async def ensure_bot_is_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Check if the bot itself is admin (needed for moderation actions)."""
    chat = update.effective_chat
    me = await context.bot.get_chat_member(chat.id, context.bot.id)

    if me.status not in ("administrator", "creator"):
        await update.message.reply_text(
            "⚠️ I need to be an *admin* with full permissions to do this.\n"
            "Please promote me to admin and try again.",
            parse_mode="Markdown",
        )
        return False
    return True


# ------------- BASIC COMMANDS -------------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Private chat /start or group /start."""
    keyboard = [
        [InlineKeyboardButton("✨ Join my channel", url=PROMO_CHANNEL)],
    ]
    text = (
        "Hey there! 👋\n\n"
        "I'm a **Group Management Bot**.\n"
        "Add me to your group as *Admin* and I can:\n"
        "• Ban / mute / warn users\n"
        "• Welcome new members\n"
        "• Promote / demote\n"
        "• Schedule messages\n\n"
        "Use /help in a group to see all commands.\n\n"
        f"Also, check out my channel: {PROMO_CHANNEL}"
    )

    await update.message.reply_text(
        text,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "🛠 **Group Management Commands**\n\n"
        "👮 Admin-only:\n"
        "/ban – Ban a user (reply to their message)\n"
        "/dban – Ban & delete your command message\n"
        "/mute – Mute a user (reply)\n"
        "/dmute – Mute & delete your command message\n"
        "/unmute – Unmute a user (reply)\n"
        "/warn – Warn a user (reply)\n"
        "/dwarn – Warn & delete your command message\n"
        f"(Warn limit: {WARN_LIMIT})\n"
        "/promote – Promote a user to admin (reply)\n"
        "/demote – Demote an admin (reply)\n"
        "/schedule HH:MM text… – Schedule message at given time (24h)\n\n"
        "ℹ General:\n"
        "/help – Show this help message\n\n"
        f"📢 Channel: {PROMO_CHANNEL}"
    )
    await update.message.reply_text(text, parse_mode="Markdown")


# ------------- GREETINGS / WELCOME -------------

async def welcome_new_members(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Welcome message when new members join."""
    chat = update.effective_chat
    for member in update.message.new_chat_members:
        if member.is_bot:
            continue
        text = (
            f"👋 Welcome, {member.mention_html()} to <b>{chat.title}</b>!\n"
            "Please read the group rules and enjoy your stay 😊\n\n"
            f"Also check our channel: <a href=\"{PROMO_CHANNEL}\">Feathered Thoughts</a> ✨"
        )
        await update.message.reply_html(text)


# ------------- MODERATION: BAN / MUTE / WARN -------------

async def _get_target_from_reply(update: Update) -> int | None:
    """Get target user id from replied message."""
    if not update.message.reply_to_message:
        await update.message.reply_text("⚠️ Reply to the user's message to use this command.")
        return None
    return update.message.reply_to_message.from_user.id


# ---- BAN ----

async def ban(update: Update, context: ContextTypes.DEFAULT_TYPE, delete_cmd: bool = False):
    if not await is_user_admin(update, context):
        return
    if not await ensure_bot_is_admin(update, context):
        return

    target_id = await _get_target_from_reply(update)
    if not target_id:
        return

    chat = update.effective_chat
    target_user = update.message.reply_to_message.from_user

    try:
        await context.bot.ban_chat_member(chat.id, target_id)
        await update.message.reply_html(f"🚫 Banned {target_user.mention_html()} from the group.")
        if delete_cmd:
            await update.message.delete()
    except Exception as e:
        logger.exception(e)
        await update.message.reply_text("❌ I couldn't ban that user. Maybe I lack permissions?")


async def ban_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await ban(update, context, delete_cmd=False)


async def dban_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await ban(update, context, delete_cmd=True)


# ---- MUTE / UNMUTE ----

async def mute(update: Update, context: ContextTypes.DEFAULT_TYPE, delete_cmd: bool = False):
    if not await is_user_admin(update, context):
        return
    if not await ensure_bot_is_admin(update, context):
        return

    target_id = await _get_target_from_reply(update)
    if not target_id:
        return

    chat = update.effective_chat
    target_user = update.message.reply_to_message.from_user

    perms = ChatPermissions(
        can_send_messages=False,
        can_send_audios=False,
        can_send_documents=False,
        can_send_photos=False,
        can_send_videos=False,
        can_send_video_notes=False,
        can_send_voice_notes=False,
        can_send_polls=False,
        can_send_other_messages=False,
        can_add_web_page_previews=False,
    )

    try:
        await context.bot.restrict_chat_member(chat.id, target_id, permissions=perms)
        await update.message.reply_html(f"🔇 Muted {target_user.mention_html()}.")
        if delete_cmd:
            await update.message.delete()
    except Exception as e:
        logger.exception(e)
        await update.message.reply_text("❌ I couldn't mute that user. Maybe I lack permissions?")


async def mute_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await mute(update, context, delete_cmd=False)


async def dmute_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await mute(update, context, delete_cmd=True)


async def unmute_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_user_admin(update, context):
        return
    if not await ensure_bot_is_admin(update, context):
        return

    target_id = await _get_target_from_reply(update)
    if not target_id:
        return

    chat = update.effective_chat
    target_user = update.message.reply_to_message.from_user

    perms = ChatPermissions(
        can_send_messages=True,
        can_send_audios=True,
        can_send_documents=True,
        can_send_photos=True,
        can_send_videos=True,
        can_send_video_notes=True,
        can_send_voice_notes=True,
        can_send_polls=True,
        can_send_other_messages=True,
        can_add_web_page_previews=True,
    )

    try:
        await context.bot.restrict_chat_member(chat.id, target_id, permissions=perms)
        await update.message.reply_html(f"🔊 Unmuted {target_user.mention_html()}.")
    except Exception as e:
        logger.exception(e)
        await update.message.reply_text("❌ I couldn't unmute that user.")


# ---- WARN ----

async def warn(update: Update, context: ContextTypes.DEFAULT_TYPE, delete_cmd: bool = False):
    if not await is_user_admin(update, context):
        return

    target_id = await _get_target_from_reply(update)
    if not target_id:
        return

    chat_id = update.effective_chat.id
    target_user = update.message.reply_to_message.from_user

    warns = context.chat_data.setdefault("warns", {})
    warns[target_id] = warns.get(target_id, 0) + 1
    count = warns[target_id]

    msg = (
        f"⚠️ {target_user.mention_html()} has been warned.\n"
        f"Total warns: <b>{count}</b> / {WARN_LIMIT}"
    )

    # Auto-action when warn limit reached
    if count >= WARN_LIMIT:
        msg += "\n\n🚫 Warn limit reached. User will be muted."
        perms = ChatPermissions(
            can_send_messages=False,
            can_send_audios=False,
            can_send_documents=False,
            can_send_photos=False,
            can_send_videos=False,
            can_send_video_notes=False,
            can_send_voice_notes=False,
            can_send_polls=False,
            can_send_other_messages=False,
            can_add_web_page_previews=False,
        )
        try:
            await context.bot.restrict_chat_member(chat_id, target_id, permissions=perms)
        except Exception as e:
            logger.exception(e)
            msg += "\n❌ Failed to auto-mute (missing permission)."

    await update.message.reply_html(msg)

    if delete_cmd:
        try:
            await update.message.delete()
        except Exception:
            pass


async def warn_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await warn(update, context, delete_cmd=False)


async def dwarn_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await warn(update, context, delete_cmd=True)


# ------------- PROMOTE / DEMOTE -------------

async def promote_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_user_admin(update, context):
        return
    if not await ensure_bot_is_admin(update, context):
        return

    target_id = await _get_target_from_reply(update)
    if not target_id:
        return

    chat = update.effective_chat
    target_user = update.message.reply_to_message.from_user

    try:
        await context.bot.promote_chat_member(
            chat_id=chat.id,
            user_id=target_id,
            can_manage_chat=True,
            can_delete_messages=True,
            can_restrict_members=True,
            can_promote_members=False,
            can_change_info=False,
            can_pin_messages=True,
        )
        await update.message.reply_html(f"✅ Promoted {target_user.mention_html()} to admin.")
    except Exception as e:
        logger.exception(e)
        await update.message.reply_text("❌ Couldn't promote user. Check my admin rights.")


async def demote_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_user_admin(update, context):
        return
    if not await ensure_bot_is_admin(update, context):
        return

    target_id = await _get_target_from_reply(update)
    if not target_id:
        return

    chat = update.effective_chat
    target_user = update.message.reply_to_message.from_user

    try:
        await context.bot.promote_chat_member(
            chat_id=chat.id,
            user_id=target_id,
            can_manage_chat=False,
            can_delete_messages=False,
            can_restrict_members=False,
            can_promote_members=False,
            can_change_info=False,
            can_pin_messages=False,
        )
        await update.message.reply_html(f"⏬ Demoted {target_user.mention_html()} from admin.")
    except Exception as e:
        logger.exception(e)
        await update.message.reply_text("❌ Couldn't demote user.")


# ------------- SCHEDULING MESSAGES -------------

async def schedule_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Usage: /schedule HH:MM message text...
    Example: /schedule 23:45 Good night guys!
    If time already passed, it will schedule for tomorrow.
    """
    if not await is_user_admin(update, context):
        return

    if len(context.args) < 2:
        await update.message.reply_text(
            "⏰ Usage:\n"
            "`/schedule HH:MM your message here`",
            parse_mode="Markdown",
        )
        return

    time_str = context.args[0]
    message_text = " ".join(context.args[1:])
    chat_id = update.effective_chat.id

    try:
        hour, minute = map(int, time_str.split(":"))
    except ValueError:
        await update.message.reply_text("❌ Time format invalid. Use HH:MM (24-hour).")
        return

    now = datetime.now()
    run_time = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if run_time <= now:
        run_time += timedelta(days=1)  # schedule for next day

    job_name = f"schedule-{chat_id}-{run_time.isoformat()}"

    def remove_old_job():
        # Optional: if you want only 1 job per name, cancel old with same name
        old_jobs = context.job_queue.get_jobs_by_name(job_name)
        for job in old_jobs:
            job.schedule_removal()

    async def send_scheduled_message(ctx: ContextTypes.DEFAULT_TYPE):
        await ctx.bot.send_message(chat_id=chat_id, text=f"⏰ Scheduled message:\n{message_text}")

    remove_old_job()
    context.job_queue.run_once(
        send_scheduled_message,
        when=run_time,
        name=job_name,
    )

    await update.message.reply_text(
        f"✅ Scheduled message at {run_time.strftime('%d-%m-%Y %H:%M')}."
    )


# ------------- MAIN / RUN BOT -------------

def main():
    app = ApplicationBuilder().token(TOKEN).build()

    # Commands
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))

    app.add_handler(CommandHandler("ban", ban_cmd))
    app.add_handler(CommandHandler("dban", dban_cmd))

    app.add_handler(CommandHandler("mute", mute_cmd))
    app.add_handler(CommandHandler("dmute", dmute_cmd))
    app.add_handler(CommandHandler("unmute", unmute_cmd))

    app.add_handler(CommandHandler("warn", warn_cmd))
    app.add_handler(CommandHandler("dwarn", dwarn_cmd))

    app.add_handler(CommandHandler("promote", promote_cmd))
    app.add_handler(CommandHandler("demote", demote_cmd))

    app.add_handler(CommandHandler("schedule", schedule_cmd))

    # Welcome new members
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome_new_members))

    # Start bot (long polling)
    print("Bot is running... Press Ctrl+C to stop.")
    app.run_polling()


if __name__ == "__main__":
    main()
