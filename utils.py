from html import escape

def format_duration(seconds):
    seconds = int(seconds or 0)
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60

    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"

    return f"{minutes}:{secs:02d}"


def safe_text(value):
    return escape(str(value or ""))


def format_queue(tracks):
    if not tracks:
        return "🎵 <b>Queue is empty.</b>"

    result = ["<b>📜 NEXORA MUSIC QUEUE</b>\n"]

    for index, track in enumerate(tracks, 1):
        title = safe_text(track.get("title", "Unknown Track"))
        duration = format_duration(track.get("duration", 0))
        result.append(f"<b>{index}.</b> {title} <code>[{duration}]</code>")

    return "\n".join(result)


def progress_bar(current, total, size=12):
    if not total:
        return "▬▬▬▬▬▬▬▬▬▬▬▬"

    filled = min(size, int(size * current / total))
    return "━" * filled + "─" * (size - filled)