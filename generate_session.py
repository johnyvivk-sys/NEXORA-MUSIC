
from pyrogram import Client
from dotenv import load_dotenv
import os
import asyncio

load_dotenv()

api_id = int(os.getenv("API_ID") or input("Enter API_ID: "))
api_hash = os.getenv("API_HASH") or input("Enter API_HASH: ")

app = Client(
    "nexora_session",
    api_id=api_id,
    api_hash=api_hash,
    in_memory=True
)

async def main():
    await app.start()

    try:
        session = await app.export_session_string()

        print("\n" + "=" * 45)
        print("       NEXORA MUSIC SESSION")
        print("=" * 45)
        print("\nSESSION STRING:\n")
        print(session)
        print("\nKEEP THIS STRING PRIVATE!")
        print("=" * 45)

    finally:
        await app.stop()

if __name__ == "__main__":
    asyncio.run(main())
