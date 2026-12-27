
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def welcome_keyboard(bot_username, support_link="", update_link=""):
    buttons = [
        [
            InlineKeyboardButton(
                "➕ ADD ME TO YOUR GROUP",
                url=f"https://t.me/{bot_username}?startgroup=true"
            )
        ],
        [
            InlineKeyboardButton("📖 HELP & COMMANDS", callback_data="help"),
            InlineKeyboardButton("⚙️ SETTINGS", callback_data="settings")
        ]
    ]

    if update_link or support_link:
        row = []

        if update_link:
            row.append(
                InlineKeyboardButton("📢 UPDATES", url=update_link)
            )

        if support_link:
            row.append(
                InlineKeyboardButton("💬 SUPPORT", url=support_link)
            )

        buttons.append(row)

    return InlineKeyboardMarkup(buttons)


def help_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🎵 MUSIC COMMANDS", callback_data="music_help"),
            InlineKeyboardButton("👑 ADMIN COMMANDS", callback_data="admin_help")
        ],
        [
            InlineKeyboardButton("🏠 HOME", callback_data="home")
        ]
    ])


def music_keyboard(bot_username, support_link=""):
    buttons = [
        [
            InlineKeyboardButton("⏸ PAUSE", callback_data="pause"),
            InlineKeyboardButton("▶️ RESUME", callback_data="resume")
        ],
        [
            InlineKeyboardButton("⏭ SKIP", callback_data="skip"),
            InlineKeyboardButton("⏹ STOP", callback_data="stop")
        ],
        [
            InlineKeyboardButton("📜 QUEUE", callback_data="queue"),
            InlineKeyboardButton("🔀 SHUFFLE", callback_data="shuffle")
        ],
        [
            InlineKeyboardButton(
                "➕ ADD TO GROUP",
                url=f"https://t.me/{bot_username}?startgroup=true"
            )
        ]
    ]

    if support_link:
        buttons.append([
            InlineKeyboardButton("💬 SUPPORT", url=support_link)
        ])

    return InlineKeyboardMarkup(buttons)


def back_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🔙 BACK TO HOME", callback_data="home")
        ]
    ])


def queue_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🔄 REFRESH", callback_data="queue"),
            InlineKeyboardButton("⏭ SKIP", callback_data="skip")
        ],
        [
            InlineKeyboardButton("🗑 CLEAR QUEUE", callback_data="clear_queue")
        ],
        [
            InlineKeyboardButton("🔙 BACK", callback_data="home")
        ]
    ])


def settings_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🔊 VOLUME", callback_data="volume")
        ],
        [
            InlineKeyboardButton("🔁 REPEAT", callback_data="repeat")
        ],
        [
            InlineKeyboardButton("🔙 BACK", callback_data="home")
        ]
    ])
