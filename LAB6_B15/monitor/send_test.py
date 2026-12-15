import asyncio
from getpass import getpass
from telegram import Bot
from telegram.error import TelegramError


async def main():
    token = getpass("Bot token (hidden): ")

    try:
        chat_id = int(getpass("Chat ID (hidden): "))
    except ValueError:
        print("Chat ID phai la so")
        return

    try:
        async with Bot(token=token) as bot:
            await bot.send_message(
                chat_id=chat_id,
                text="Lab 6 | Tin nhan thu nghiem"
            )
            print("Sent: Lab 6 | Tin nhan thu nghiem")
    except TelegramError as error:
        print("[LOI]", type(error).__name__)


if __name__ == "__main__":
    asyncio.run(main())