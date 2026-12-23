"""Run this script to retrieve information about a sticker / emoji pack given the unique pack name."""

import telebot
import os

from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN is missing, add it to .env!")

if __name__ == '__main__':

    bot = telebot.TeleBot(BOT_TOKEN)

    pack_name = input("Enter sticker/emoji pack name: ")

    sticker_set = bot.get_sticker_set(pack_name)

    for counter, item in enumerate(sticker_set.stickers, start=1):
        print(f"{counter}. Fallback: {item.emoji} | file_id: {item.file_id} | custom_emoji_id: {item.custom_emoji_id}")
