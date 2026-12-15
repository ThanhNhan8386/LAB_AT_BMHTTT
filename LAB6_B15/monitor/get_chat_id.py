import asyncio
from getpass import getpass
from telegram import Bot
from telegram.error import TelegramError


async def main():
    print("Bat dau lay Chat ID...")
    token = getpass("Bot token (hidden): ").strip()

    try:
        print("Dang ket noi Telegram...")

        async with Bot(token=token) as bot:
            info = await bot.get_me()
            print("Bot:", info.username)

            updates = await bot.get_updates(timeout=10)

            found = False

            for update in updates:
                message = update.message

                if message and message.chat.type == "private":
                    print("Type:", message.chat.type)
                    print("Chat ID:", message.chat.id)
                    found = True

            if not found:
                print("Chua thay tin nhan. Hay gui lai /start")

    except TelegramError as error:
        print("[LOI]", type(error).__name__)


if __name__ == "__main__":
    asyncio.run(main())