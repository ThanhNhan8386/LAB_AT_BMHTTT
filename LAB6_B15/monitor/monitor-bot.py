import asyncio
import psutil
from getpass import getpass
from telegram import Bot
from telegram.error import TelegramError


async def main():
    token = getpass("Bot token (hidden): ").strip()

    try:
        chat_id = int(getpass("Chat ID (hidden): "))
    except ValueError:
        print("Chat ID phai la so")
        return

    try:
        async with Bot(token=token) as bot:
            for sample in range(1, 4):
                cpu = psutil.cpu_percent(interval=1)
                ram = psutil.virtual_memory().percent

                text = (
                    f"Lab 6 | Sample {sample}\n"
                    f"CPU: {cpu}%\n"
                    f"RAM: {ram}%"
                )

                await bot.send_message(chat_id=chat_id, text=text)
                print("Sent:", text)

                if sample < 3:
                    await asyncio.sleep(60)

    except TelegramError as error:
        print("[LOI]", type(error).__name__)


if __name__ == "__main__":
    asyncio.run(main())