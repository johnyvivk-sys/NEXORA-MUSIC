import asyncio
import yt_dlp

YDL_OPTIONS = {
    "format": "bestaudio/best",
    "quiet": True,
    "no_warnings": True,
    "noplaylist": True,
    "default_search": "ytsearch",
    "socket_timeout": 25,
    "retries": 3,
    "extractor_retries": 2,
}

class MusicEngine:

    def __init__(self):
        self.semaphore = asyncio.Semaphore(5)

    async def search(self, query, requested_by):

        async with self.semaphore:
            loop = asyncio.get_running_loop()

            def extract():
                with yt_dlp.YoutubeDL(YDL_OPTIONS) as ydl:
                    target = (
                        query if query.startswith(("http://", "https://"))
                        else f"ytsearch1:{query}"
                    )
                    return ydl.extract_info(target, download=False)

            info = await loop.run_in_executor(None, extract)

        if info and "entries" in info:
            info = next(
                (entry for entry in info["entries"] if entry),
                None
            )

        if not info:
            raise ValueError("No music found.")

        stream_url = info.get("url")

        if not stream_url:
            raise ValueError("Audio stream unavailable.")

        return {
            "title": info.get("title", "Unknown Track"),
            "url": info.get("webpage_url", query),
            "stream_url": stream_url,
            "duration": int(info.get("duration") or 0),
            "requested_by": requested_by,
            "thumbnail": info.get("thumbnail"),
        }

    async def refresh_stream(self, webpage_url):
        track = await self.search(webpage_url, "NEXORA")
        return track["stream_url"]


music = MusicEngine()