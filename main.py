import platform

import telebot
import yt_dlp
from telebot.types import ReactionTypeEmoji, Message

from toro import Paw, downloads, bot_tools, commands, inline_mode, inline_keyboards
from toro.cache import write_to_cache, send_media_from_cache
from toro.config import BOT_TOKEN, ADMIN_USER_ID, MAX_VIDEO_MINUTES, MagicWords, logger
from toro.instagram_cookies import delete_dead_ig_cookies
from toro.urls import check_text, get_paw_from_text

bot = telebot.TeleBot(BOT_TOKEN)

commands.register_commands(bot)
inline_mode.register_inline_handlers(bot)
inline_keyboards.register_inline_keyboards(bot)


@bot.message_handler(func=lambda msg: True)
def echo_all(message: Message):
    if not check_text(message.text):
        return

    paw: Paw.Paw = get_paw_from_text(message.text)

    if paw.num_of_media_in_db == 0:
        bot.set_message_reaction(message.chat.id, message.id, [ReactionTypeEmoji('👀')])

        if paw.needs_video_length_check:
            if downloads.is_video_longer_than(paw.url, MAX_VIDEO_MINUTES):
                bot.set_message_reaction(message.chat.id, message.id, [ReactionTypeEmoji('🤯')])
                return

        try:
            result: MagicWords = write_to_cache(bot, paw)
        except Exception as e:
            bot_tools.send_message_to_admin(bot, ADMIN_USER_ID,
                                            "i messed up\n\n" + e.__str__() + "\n\nURL: " + paw.url)
            result: MagicWords = MagicWords.ERROR

        if result == MagicWords.TOO_BIG:
            bot.set_message_reaction(message.chat.id, message.id, [ReactionTypeEmoji('🤯')])
            return

        elif result == MagicWords.ERROR:
            bot_tools.send_message_to_admin(bot, ADMIN_USER_ID, "i messed up\n\nURL: " + paw.url)
            delete_dead_ig_cookies(bot, ADMIN_USER_ID)
            bot.set_message_reaction(message.chat.id, message.id, [ReactionTypeEmoji('😢')])
            return

    send_media_from_cache(bot, message, paw)


if __name__ == '__main__':
    try:
        logger.info("RUNNING EXPERIMENTAL REFACTORED CODE")
        logger.info("Bot running on " + platform.platform())
        logger.info("Using yt-dlp: " + yt_dlp.version.__version__)
        logger.info("Bot started...")
        bot_tools.send_message_to_admin(bot, ADMIN_USER_ID,
                                        "I\'m alive! <tg-emoji emoji-id=\"5868424437426037642\">✅</tg-emoji>",
                                        parse_mode="HTML")
        bot.infinity_polling()
    except KeyboardInterrupt:
        logger.info("Bot stopped by user.")
    except Exception as e:
        logger.critical(f"Critical error: {e}")
