
import asyncio
import logging
import random
from collections import defaultdict
from html import escape

from pyrogram import Client, filters
from pyrogram.enums import ChatMemberStatus
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.errors import (
    UserAlreadyParticipant,
    InviteHashExpired,
    InviteHashInvalid,
    ChatAdminRequired,
)

from pytgcalls import PyTgCalls
from pytgcalls import filters as call_filters

from config import (
    API_ID,
    API_HASH,
    BOT_TOKEN,
    SESSION_STRING,
    MAX_GROUPS,
    MAX_QUEUE,
    BOT_NAME,
    SUPPORT_LINK,
    UPDATE_LINK,
)

import database
from music import music
from utils import format_duration, format_queue
from keyboards import welcome_keyboard


# =====================================================
# LOGGING
# =====================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | NEXORA | %(message)s",
)

log = logging.getLogger("NEXORA")


# =====================================================
# CLIENTS
# =====================================================

bot = Client(
    "NEXORA_BOT",
    api_id=API_ID,
    api_hash=API_HASH,
    bot_token=BOT_TOKEN,
)

assistant = Client(
    "NEXORA_ASSISTANT",
    api_id=API_ID,
    api_hash=API_HASH,
    session_string=SESSION_STRING,
)

calls = None

BOT_ID = None
BOT_USERNAME = ""

ASSISTANT_ID = None
ASSISTANT_USERNAME = ""

known_groups = set()
skip_in_progress = set()
playback_locks = {}


def get_lock(chat_id):
    if chat_id not in playback_locks:
        playback_locks[chat_id] = asyncio.Lock()
    return playback_locks[chat_id]


def get_calls():
    if calls is None:
        raise RuntimeError("Voice engine is not running.")
    return calls


# =====================================================
# BUTTONS
# =====================================================

def music_buttons(chat_id, paused=False):

    play_pause = (
        InlineKeyboardButton(
            "▶️ Resume",
            callback_data=f"resume:{chat_id}",
        )
        if paused
        else InlineKeyboardButton(
            "⏸ Pause",
            callback_data=f"pause:{chat_id}",
        )
    )

    return InlineKeyboardMarkup(
        [
            [
                play_pause,
                InlineKeyboardButton(
                    "⏭ Skip",
                    callback_data=f"skip:{chat_id}",
                ),
                InlineKeyboardButton(
                    "⏹ Stop",
                    callback_data=f"stop:{chat_id}",
                ),
            ],
            [
                InlineKeyboardButton(
                    "📜 Queue",
                    callback_data=f"queue:{chat_id}",
                ),
                InlineKeyboardButton(
                    "🔁 Repeat",
                    callback_data=f"repeat:{chat_id}",
                ),
                InlineKeyboardButton(
                    "🔊 Volume",
                    callback_data=f"volume:{chat_id}",
                ),
            ],
        ]
    )


async def send_now_playing(chat_id, track):

    try:
        await bot.send_message(
            chat_id,
            (
                "🎧 <b>NEXORA NOW PLAYING</b>\n\n"
                f"🎵 <b>{escape(track.get('title', 'Unknown'))}</b>\n"
                f"⏱ {format_duration(track.get('duration', 0))}\n"
                f"🔊 Volume: {database.get_volume(chat_id)}%\n"
                f"🔁 Repeat: {database.get_repeat(chat_id)}"
            ),
            reply_markup=music_buttons(chat_id),
        )

    except Exception:
        log.exception(
            "Now playing message failed in %s",
            chat_id,
        )


# =====================================================
# TEXTS
# =====================================================

WELCOME_TEXT = """
<b>🎧 WELCOME TO NEXORA MUSIC</b>

Your group's music experience starts here.

━━━━━━━━━━━━━━━━━━

🎵 Music streaming
📜 Independent group queues
⏯ Playback controls
🔀 Shuffle and repeat
🔊 Volume control

━━━━━━━━━━━━━━━━━━

<b>How to get started:</b>

1. Add NEXORA MUSIC to your group.
2. Assistant account will attempt to join.
3. Start a Telegram voice chat.
4. Send <code>/play song name</code>.

Enjoy the music! 🎶
"""

HELP_TEXT = """
<b>🎧 NEXORA MUSIC COMMANDS</b>

<b>Music:</b>

<code>/play song name</code> - Play a song
<code>/pause</code> - Pause music
<code>/resume</code> - Resume music
<code>/skip</code> - Skip current song
<code>/stop</code> - Stop music

<b>Queue:</b>

<code>/queue</code> - Show queue
<code>/shuffle</code> - Shuffle queue

<b>Settings:</b>

<code>/repeat off</code>
<code>/repeat one</code>
<code>/repeat all</code>
<code>/volume 100</code>
<code>/nowplaying</code>

You can also use the buttons below the playing message.
"""

GROUP_WELCOME = """
<b>🎧 NEXORA MUSIC ADDED!</b>

Assistant account is being invited automatically.

1. Wait for assistant to join.
2. Start a Telegram voice chat.
3. Send <code>/play song name</code>.

🎵 Enjoy NEXORA MUSIC!
"""


# =====================================================
# HELPERS
# =====================================================

def mention_user(user):

    if not user:
        return "Unknown"

    name = escape(user.first_name or "User")

    return (
        f'<a href="tg://user?id={user.id}">'
        f'{name}</a>'
    )


async def is_admin(chat_id, user_id):

    try:
        member = await bot.get_chat_member(
            chat_id,
            user_id,
        )

        return member.status in (
            ChatMemberStatus.OWNER,
            ChatMemberStatus.ADMINISTRATOR,
        )

    except Exception:
        return False


async def require_admin(message):

    if not message.from_user:
        return False

    if await is_admin(
        message.chat.id,
        message.from_user.id,
    ):
        return True

    await message.reply_text(
        "❌ This command is only for group admins."
    )

    return False


async def assistant_is_member(chat_id):

    try:

        member = await assistant.get_chat_member(
            chat_id,
            ASSISTANT_ID,
        )

        return member.status not in (
            ChatMemberStatus.BANNED,
            ChatMemberStatus.LEFT,
        )

    except Exception:
        return False


# =====================================================
# ASSISTANT AUTO JOIN
# =====================================================

async def invite_assistant(chat_id):

    try:

        if await assistant_is_member(chat_id):
            return True

        invite = await bot.create_chat_invite_link(
            chat_id,
            name="NEXORA Assistant",
            member_limit=1,
        )

        await assistant.join_chat(
            invite.invite_link
        )

        log.info(
            "Assistant joined group %s",
            chat_id,
        )

        return True

    except UserAlreadyParticipant:
        return True

    except (
        InviteHashExpired,
        InviteHashInvalid,
    ):
        log.warning(
            "Invite link invalid in %s",
            chat_id,
        )

    except ChatAdminRequired:
        log.error(
            "Bot needs admin permission in %s",
            chat_id,
        )

    except Exception:
        log.exception(
            "Assistant auto-join failed in %s",
            chat_id,
        )

    return False


# =====================================================
# PRIVATE START
# =====================================================

@bot.on_message(
    filters.command("start") & filters.private
)
async def start_handler(_, message):

    keyboard = welcome_keyboard(
        BOT_USERNAME,
        SUPPORT_LINK,
        UPDATE_LINK,
    )

    await message.reply_text(
        WELCOME_TEXT,
        reply_markup=keyboard,
        disable_web_page_preview=True,
    )


# =====================================================
# HELP
# =====================================================

@bot.on_message(filters.command("help"))
async def help_handler(_, message):

    await message.reply_text(
        HELP_TEXT
    )


# =====================================================
# BOT ADDED TO GROUP
# =====================================================

@bot.on_message(
    filters.new_chat_members & filters.group
)
async def welcome_handler(_, message):

    for member in message.new_chat_members:

        if member.id != BOT_ID:
            continue

        chat_id = message.chat.id

        if (
            chat_id not in known_groups
            and len(known_groups) >= MAX_GROUPS
        ):

            await message.reply_text(
                "❌ NEXORA has reached its group limit."
            )

            return

        known_groups.add(chat_id)

        sent = await message.reply_text(
            GROUP_WELCOME
        )

        joined = await invite_assistant(chat_id)

        if joined:

            await sent.edit_text(
                "<b>🎧 NEXORA MUSIC READY!</b>\n\n"
                "✅ Assistant account joined.\n\n"
                "1. Start a Telegram voice chat.\n"
                "2. Send <code>/play song name</code>.\n\n"
                "🎵 Enjoy NEXORA MUSIC!"
            )

        else:

            await sent.edit_text(
                "<b>🎧 NEXORA MUSIC ADDED!</b>\n\n"
                "⚠️ Assistant could not join automatically.\n"
                "Make NEXORA bot an admin with Invite Users "
                "permission.\n\n"
                f"Assistant: @{ASSISTANT_USERNAME}\n\n"
                "After assistant joins, start a voice chat."
            )


# =====================================================
# PLAYBACK ENGINE
# =====================================================

async def start_track(chat_id, track):

    stream_url = track.get("stream_url")

    if not stream_url:

        stream_url = await music.refresh_stream(
            track["url"]
        )

    await get_calls().play(
        chat_id,
        stream_url,
    )

    database.current_tracks[chat_id] = track

    database.active_groups.add(chat_id)

    database.paused_groups.discard(chat_id)

    log.info(
        "Playing in %s: %s",
        chat_id,
        track.get("title"),
    )


async def start_next_locked(chat_id):

    queue = database.get_queue(chat_id)

    current = database.current_tracks.get(
        chat_id
    )

    repeat_mode = database.get_repeat(chat_id)

    if current and repeat_mode == "one":

        next_track = current

    else:

        if current and repeat_mode == "all":
            queue.append(current)

        if not queue:

            database.current_tracks.pop(
                chat_id,
                None,
            )

            database.active_groups.discard(
                chat_id
            )

            database.paused_groups.discard(
                chat_id
            )

            return False

        next_track = queue.popleft()

    try:

        await start_track(
            chat_id,
            next_track,
        )

        await send_now_playing(
            chat_id,
            next_track,
        )

        return True

    except Exception:

        log.exception(
            "Track playback failed in %s",
            chat_id,
        )

        database.current_tracks.pop(
            chat_id,
            None,
        )

        database.active_groups.discard(
            chat_id
        )

        database.paused_groups.discard(
            chat_id
        )

        try:

            await bot.send_message(
                chat_id,
                "❌ Track failed. Trying next song...",
            )

        except Exception:
            pass

        if queue:

            return await start_next_locked(
                chat_id
            )

        return False


async def start_next(chat_id):

    async with get_lock(chat_id):

        return await start_next_locked(
            chat_id
        )


# =====================================================
# STREAM END
# =====================================================

async def stream_end_handler(_, update):

    chat_id = update.chat_id

    if chat_id in skip_in_progress:
        skip_in_progress.discard(chat_id)
        return

    async with get_lock(chat_id):

        if chat_id in skip_in_progress:
            skip_in_progress.discard(chat_id)
            return

        await start_next_locked(chat_id)


# =====================================================
# PLAY
# =====================================================

@bot.on_message(
    filters.command("play") & filters.group
)
async def play_handler(_, message):

    chat_id = message.chat.id

    if not message.from_user:
        return

    parts = (message.text or "").split(
        maxsplit=1
    )

    if len(parts) < 2:

        await message.reply_text(
            "🎵 Usage: <code>/play song name</code>"
        )

        return

    if chat_id not in known_groups:

        if len(known_groups) >= MAX_GROUPS:

            await message.reply_text(
                "❌ Group limit reached."
            )

            return

        known_groups.add(chat_id)

    if not await assistant_is_member(chat_id):

        joined = await invite_assistant(chat_id)

        if not joined:

            await message.reply_text(
                "❌ Assistant is not in this group.\n"
                "Check bot admin and Invite Users permission."
            )

            return

    if len(database.get_queue(chat_id)) >= MAX_QUEUE:

        await message.reply_text(
            "❌ Queue is full."
        )

        return

    status = await message.reply_text(
        "🔎 <b>Searching for your music...</b>"
    )

    try:

        track = await music.search(
            parts[1],
            message.from_user.first_name,
        )

        async with get_lock(chat_id):

            queue = database.get_queue(chat_id)

            if (
                chat_id in database.active_groups
                or chat_id in database.current_tracks
            ):

                if len(queue) >= MAX_QUEUE:

                    await status.edit_text(
                        "❌ Queue is full."
                    )

                    return

                queue.append(track)

                await status.edit_text(
                    "➕ <b>Added to queue:</b>\n"
                    f"{escape(track['title'])}\n"
                    f"⏱ {format_duration(track['duration'])}\n"
                    f"📜 Position: {len(queue)}"
                )

                return

            await status.edit_text(
                "🎧 <b>Starting playback...</b>"
            )

            try:

                await start_track(
                    chat_id,
                    track,
                )

                await status.edit_text(
                    "🎶 <b>NOW PLAYING</b>\n\n"
                    f"<b>{escape(track['title'])}</b>\n"
                    f"⏱ {format_duration(track['duration'])}\n"
                    f"👤 Requested by: "
                    f"{mention_user(message.from_user)}",
                    reply_markup=music_buttons(chat_id),
                )

            except Exception:

                log.exception(
                    "Initial playback failed in %s",
                    chat_id,
                )

                database.current_tracks.pop(
                    chat_id,
                    None,
                )

                database.active_groups.discard(
                    chat_id
                )

                database.paused_groups.discard(
                    chat_id
                )

                await status.edit_text(
                    "❌ Playback failed. Make sure a voice "
                    "chat is active and assistant has joined."
                )

    except Exception as error:

        log.exception(
            "Music search failed"
        )

        await status.edit_text(
            f"❌ Music search failed: "
            f"{escape(str(error)[:200])}"
        )


# =====================================================
# PAUSE
# =====================================================

async def pause_group(chat_id):

    async with get_lock(chat_id):

        if chat_id not in database.active_groups:
            return False

        await get_calls().pause(chat_id)

        database.paused_groups.add(chat_id)

        return True


# =====================================================
# RESUME
# =====================================================

async def resume_group(chat_id):

    async with get_lock(chat_id):

        if chat_id not in database.paused_groups:
            return False

        await get_calls().resume(chat_id)

        database.paused_groups.discard(chat_id)

        return True


# =====================================================
# SKIP
# =====================================================

async def skip_group(chat_id):

    async with get_lock(chat_id):

        if chat_id not in database.active_groups:
            return False

        skip_in_progress.add(chat_id)

        try:
            await get_calls().leave_call(chat_id)
        except Exception:
            log.exception("Leave call failed during skip")

        database.active_groups.discard(chat_id)

        database.paused_groups.discard(chat_id)

        database.current_tracks.pop(
            chat_id,
            None,
        )

        await start_next_locked(chat_id)

        asyncio.create_task(
            clear_skip_marker(chat_id)
        )

        return True


async def clear_skip_marker(chat_id):

    await asyncio.sleep(5)

    skip_in_progress.discard(chat_id)


# =====================================================
# STOP
# =====================================================

async def stop_group(chat_id):

    async with get_lock(chat_id):

        skip_in_progress.add(chat_id)

        try:
            await get_calls().leave_call(chat_id)
        except Exception:
            log.exception("Leave call failed during stop")

        database.clear_queue(chat_id)

        database.active_groups.discard(chat_id)

        database.paused_groups.discard(chat_id)

        asyncio.create_task(
            clear_skip_marker(chat_id)
        )

        return True


# =====================================================
# INLINE BUTTON CALLBACKS
# =====================================================

@bot.on_callback_query(
    filters.regex(r"^(pause|resume|skip|stop|queue|repeat|volume):")
)
async def music_callback(_, query):

    action, chat_id_text = query.data.split(":", 1)

    try:
        chat_id = int(chat_id_text)
    except ValueError:
        await query.answer(
            "Invalid group.",
            show_alert=True,
        )
        return

    if not query.from_user:
        await query.answer()
        return

    if not await is_admin(
        chat_id,
        query.from_user.id,
    ):

        await query.answer(
            "Only group admins can use these controls.",
            show_alert=True,
        )

        return

    try:

        if action == "pause":

            success = await pause_group(chat_id)

            if not success:

                await query.answer(
                    "Nothing is playing.",
                    show_alert=True,
                )

                return

            await query.message.edit_reply_markup(
                music_buttons(chat_id, paused=True)
            )

            await query.answer(
                "⏸ Music paused."
            )

        elif action == "resume":

            success = await resume_group(chat_id)

            if not success:

                await query.answer(
                    "Music is not paused.",
                    show_alert=True,
                )

                return

            await query.message.edit_reply_markup(
                music_buttons(chat_id, paused=False)
            )

            await query.answer(
                "▶️ Music resumed."
            )

        elif action == "skip":

            success = await skip_group(chat_id)

            if not success:

                await query.answer(
                    "Nothing is playing.",
                    show_alert=True,
                )

                return

            await query.answer(
                "⏭ Skipped."
            )

            try:
                await query.message.edit_reply_markup(None)
            except Exception:
                pass

        elif action == "stop":

            await stop_group(chat_id)

            await query.answer(
                "⏹ Playback stopped."
            )

            try:
                await query.message.edit_reply_markup(None)
            except Exception:
                pass

            await bot.send_message(
                chat_id,
                "⏹ <b>Playback stopped and queue cleared.</b>",
            )

        elif action == "queue":

            tracks = list(
                database.get_queue(chat_id)
            )

            current = database.current_tracks.get(
                chat_id
            )

            text = "<b>📜 NEXORA MUSIC QUEUE</b>\n\n"

            if current:

                text += (
                    "🎶 <b>Now playing:</b>\n"
                    f"{escape(current.get('title', 'Unknown'))}\n\n"
                )

            text += format_queue(tracks)

            await query.answer(
                "Queue sent in group."
            )

            await bot.send_message(
                chat_id,
                text,
            )

        elif action == "repeat":

            current_mode = database.get_repeat(
                chat_id
            )

            modes = {
                "off": "one",
                "one": "all",
                "all": "off",
            }

            new_mode = modes.get(
                current_mode,
                "off",
            )

            database.set_repeat(
                chat_id,
                new_mode,
            )

            await query.answer(
                f"🔁 Repeat: {new_mode.upper()}"
            )

            try:

                await query.message.edit_text(
                    query.message.text.html,
                    reply_markup=music_buttons(
                        chat_id,
                        paused=(
                            chat_id in database.paused_groups
                        ),
                    ),
                )

            except Exception:
                pass

        elif action == "volume":

            current_volume = database.get_volume(
                chat_id
            )

            options = InlineKeyboardMarkup(
                [
                    [
                        InlineKeyboardButton(
                            "🔉 50%",
                            callback_data=f"setvol:{chat_id}:50",
                        ),
                        InlineKeyboardButton(
                            "🔊 100%",
                            callback_data=f"setvol:{chat_id}:100",
                        ),
                        InlineKeyboardButton(
                            "🔊 150%",
                            callback_data=f"setvol:{chat_id}:150",
                        ),
                    ],
                    [
                        InlineKeyboardButton(
                            "↩️ Back",
                            callback_data=f"back:{chat_id}",
                        ),
                    ],
                ]
            )

            await query.message.edit_reply_markup(
                options
            )

            await query.answer(
                f"Current volume: {current_volume}%"
            )

    except Exception as error:

        log.exception(
            "Button callback failed: %s",
            action,
        )

        await query.answer(
            f"Error: {str(error)[:150]}",
            show_alert=True,
        )


# =====================================================
# VOLUME BUTTON
# =====================================================

@bot.on_callback_query(
    filters.regex(r"^setvol:-?\d+:\d+$")
)
async def volume_callback(_, query):

    try:

        _, chat_id_text, value_text = query.data.split(":")

        chat_id = int(chat_id_text)

        value = int(value_text)

        if not await is_admin(
            chat_id,
            query.from_user.id,
        ):

            await query.answer(
                "Only group admins can change volume.",
                show_alert=True,
            )

            return

        if chat_id not in database.active_groups:

            await query.answer(
                "Nothing is playing.",
                show_alert=True,
            )

            return

        async with get_lock(chat_id):

            await get_calls().change_volume_call(
                chat_id,
                value,
            )

            database.set_volume(
                chat_id,
                value,
            )

        await query.answer(
            f"🔊 Volume set to {value}%"
        )

        await query.message.edit_reply_markup(
            music_buttons(
                chat_id,
                paused=(
                    chat_id in database.paused_groups
                ),
            )
        )

    except Exception as error:

        log.exception("Volume button failed")

        await query.answer(
            f"Volume error: {str(error)[:120]}",
            show_alert=True,
        )


# =====================================================
# BACK BUTTON
# =====================================================

@bot.on_callback_query(
    filters.regex(r"^back:-?\d+$")
)
async def back_callback(_, query):

    chat_id = int(
        query.data.split(":")[1]
    )

    if not await is_admin(
        chat_id,
        query.from_user.id,
    ):

        await query.answer(
            "Only group admins can use controls.",
            show_alert=True,
        )

        return

    await query.message.edit_reply_markup(
        music_buttons(
            chat_id,
            paused=(
                chat_id in database.paused_groups
            ),
        )
    )

    await query.answer()


# =====================================================
# COMMAND: PAUSE
# =====================================================

@bot.on_message(
    filters.command("pause") & filters.group
)
async def pause_handler(_, message):

    if not await require_admin(message):
        return

    success = await pause_group(
        message.chat.id
    )

    await message.reply_text(
        "⏸ Music paused."
        if success
        else "❌ Nothing is playing."
    )


# =====================================================
# COMMAND: RESUME
# =====================================================

@bot.on_message(
    filters.command("resume") & filters.group
)
async def resume_handler(_, message):

    if not await require_admin(message):
        return

    success = await resume_group(
        message.chat.id
    )

    await message.reply_text(
        "▶️ Music resumed."
        if success
        else "❌ Music is not paused."
    )


# =====================================================
# COMMAND: SKIP
# =====================================================

@bot.on_message(
    filters.command("skip") & filters.group
)
async def skip_handler(_, message):

    if not await require_admin(message):
        return

    success = await skip_group(
        message.chat.id
    )

    await message.reply_text(
        "⏭ Skipped."
        if success
        else "❌ Nothing is playing."
    )


# =====================================================
# COMMAND: STOP / END
# =====================================================

@bot.on_message(
    filters.command(["stop", "end"]) & filters.group
)
async def stop_handler(_, message):

    if not await require_admin(message):
        return

    await stop_group(
        message.chat.id
    )

    await message.reply_text(
        "⏹ Playback stopped and queue cleared."
    )


# =====================================================
# COMMAND: QUEUE
# =====================================================

@bot.on_message(
    filters.command("queue") & filters.group
)
async def queue_handler(_, message):

    chat_id = message.chat.id

    queue = list(
        database.get_queue(chat_id)
    )

    current = database.current_tracks.get(
        chat_id
    )

    text = "<b>📜 NEXORA MUSIC QUEUE</b>\n\n"

    if current:

        text += (
            "🎶 <b>Now playing:</b>\n"
            f"{escape(current.get('title', 'Unknown'))}\n\n"
        )

    text += format_queue(queue)

    await message.reply_text(text)


# =====================================================
# COMMAND: SHUFFLE
# =====================================================

@bot.on_message(
    filters.command("shuffle") & filters.group
)
async def shuffle_handler(_, message):

    chat_id = message.chat.id

    if not await require_admin(message):
        return

    async with get_lock(chat_id):

        queue = database.get_queue(chat_id)

        if len(queue) < 2:

            await message.reply_text(
                "❌ At least two queued songs are needed."
            )

            return

        tracks = list(queue)

        random.shuffle(tracks)

        queue.clear()

        queue.extend(tracks)

    await message.reply_text(
        "🔀 Queue shuffled."
    )


# =====================================================
# COMMAND: REPEAT
# =====================================================

@bot.on_message(
    filters.command("repeat") & filters.group
)
async def repeat_handler(_, message):

    chat_id = message.chat.id

    if not await require_admin(message):
        return

    args = (message.text or "").split(
        maxsplit=1
    )

    if len(args) < 2:

        await message.reply_text(
            "Usage: /repeat off, /repeat one or /repeat all"
        )

        return

    mode = args[1].lower().strip()

    if mode not in ("off", "one", "all"):

        await message.reply_text(
            "❌ Invalid repeat mode."
        )

        return

    database.set_repeat(
        chat_id,
        mode,
    )

    await message.reply_text(
        f"🔁 Repeat mode: {mode.upper()}"
    )


# =====================================================
# COMMAND: VOLUME
# =====================================================

@bot.on_message(
    filters.command("volume") & filters.group
)
async def volume_handler(_, message):

    chat_id = message.chat.id

    if not await require_admin(message):
        return

    args = (message.text or "").split(
        maxsplit=1
    )

    if len(args) < 2:

        await message.reply_text(
            "Usage: /volume 100 (1-200)"
        )

        return

    try:

        value = int(args[1])

        if not 1 <= value <= 200:
            raise ValueError

    except ValueError:

        await message.reply_text(
            "❌ Volume must be between 1 and 200."
        )

        return

    async with get_lock(chat_id):

        if chat_id not in database.active_groups:

            await message.reply_text(
                "❌ Nothing is playing."
            )

            return

        try:

            await get_calls().change_volume_call(
                chat_id,
                value,
            )

            database.set_volume(
                chat_id,
                value,
            )

            await message.reply_text(
                f"🔊 Volume set to {value}%."
            )

        except Exception as error:

            log.exception("Volume change failed")

            await message.reply_text(
                f"❌ Volume change failed: "
                f"{escape(str(error)[:200])}"
            )


# =====================================================
# COMMAND: NOW PLAYING
# =====================================================

@bot.on_message(
    filters.command(["nowplaying", "np"]) & filters.group
)
async def nowplaying_handler(_, message):

    chat_id = message.chat.id

    track = database.current_tracks.get(
        chat_id
    )

    if not track:

        await message.reply_text(
            "❌ Nothing is playing."
        )

        return

    paused = (
        chat_id in database.paused_groups
    )

    await message.reply_text(
        "🎧 <b>NEXORA NOW PLAYING</b>\n\n"
        f"<b>{escape(track.get('title', 'Unknown'))}</b>\n"
        f"⏱ {format_duration(track.get('duration', 0))}\n"
        f"🔊 {database.get_volume(chat_id)}%\n"
        f"🔁 {database.get_repeat(chat_id)}\n"
        f"{'⏸ Paused' if paused else '▶️ Playing'}",
        reply_markup=music_buttons(
            chat_id,
            paused=paused,
        ),
    )


# =====================================================
# MAIN STARTUP
# =====================================================

async def main():

    global BOT_ID
    global BOT_USERNAME
    global ASSISTANT_ID
    global ASSISTANT_USERNAME
    global calls

    log.info("Starting NEXORA MUSIC...")

    try:

        await bot.start()

        await assistant.start()

        bot_me = await bot.get_me()

        assistant_me = await assistant.get_me()

        BOT_ID = bot_me.id

        BOT_USERNAME = bot_me.username or ""

        ASSISTANT_ID = assistant_me.id

        ASSISTANT_USERNAME = (
            assistant_me.username or ""
        )

        log.info(
            "Bot account: @%s",
            BOT_USERNAME,
        )

        log.info(
            "Assistant account: @%s",
            ASSISTANT_USERNAME,
        )

        calls = PyTgCalls(assistant)

        calls.add_handler(
            stream_end_handler,
            filters=call_filters.stream_end(),
        )

        await calls.start()

        log.info(
            "NEXORA MUSIC is online."
        )

        await asyncio.Event().wait()

    finally:

        log.info(
            "Stopping NEXORA MUSIC..."
        )

        if calls is not None:

            try:
                await calls.stop()
            except Exception:
                log.exception(
                    "PyTgCalls shutdown error"
                )

        if assistant.is_connected:

            try:
                await assistant.stop()
            except Exception:
                log.exception(
                    "Assistant shutdown error"
                )

        if bot.is_connected:

            try:
                await bot.stop()
            except Exception:
                log.exception(
                    "Bot shutdown error"
                )


# =====================================================
# RUN
# =====================================================

if __name__ == "__main__":

    try:

        asyncio.run(main())

    except KeyboardInterrupt:

        log.info(
            "NEXORA MUSIC stopped."
        )
