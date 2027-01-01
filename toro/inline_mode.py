import threading
import uuid

from telebot.types import InlineQueryResultArticle, InputTextMessageContent, InlineQuery

from toro.cache import write_to_cache, inline_send_media_from_cache
from toro.urls import check_text, get_paw_from_text
from toro.config import ADMIN_USER_ID, MAX_VIDEO_MINUTES, MagicWords
from toro import urls, db_tools, Paw, bot_tools, downloads


def get_too_big_inline_query_result() -> InlineQueryResultArticle:
    return InlineQueryResultArticle(
        id=str(uuid.uuid4()),
        title="🤯 Video too long",
        description="Videos longer than 10 minutes are not supported.",
        input_message_content=InputTextMessageContent(
            "The video you tried to download is longer than 10 minutes.")
    )


def get_error_inline_query_result() -> InlineQueryResultArticle:
    return InlineQueryResultArticle(
        id=str(uuid.uuid4()),
        title="😢 Error",
        description="An error occurred.",
        input_message_content=InputTextMessageContent(
            "An error occurred.")
    )


def register_inline_handlers(bot):
    @bot.chosen_inline_handler(func=lambda chosen_result: True)
    def chosen_inline_handler(chosen_result):
        if not chosen_result.inline_message_id:
            return

        url = urls.extract_https_url(chosen_result.query)
        if not url:
            return

        url = urls.unfix_url(url)
        platform_id = urls.get_platform_video_id(url)

        # Yes, reconstructing the caption from scratch is necessary, I know...
        if db_tools.get_number_of_descriptions_by_platform_id(platform_id) > 0:
            caption = (
                    "<blockquote>"
                    + db_tools.get_first_description(platform_id)[0]
                    + "</blockquote>\n"
                    + '<tg-emoji emoji-id="5868424437426037642">✅</tg-emoji> '
                    + f'Here\'s your {urls.get_platform_emoji(url)}<a href="{url}">media</a>'
            )
        else:
            caption = (
                    '<tg-emoji emoji-id="5868424437426037642">✅</tg-emoji> '
                    + f'Here\'s your {urls.get_platform_emoji(url)}<a href="{url}">media</a>'
            )

        bot.edit_message_caption(
            caption=caption,
            inline_message_id=chosen_result.inline_message_id,
            parse_mode="HTML"
        )


    @bot.inline_handler(lambda query: True)
    def inline_handler(query: InlineQuery):
        results = []

        if not check_text(query.query):
            return

        paw: Paw.Paw = get_paw_from_text(query.query)

        if paw.num_of_media_in_db == 0:
            download_event = None
            is_primary_downloader = False

            with download_lock:
                if paw.platform_id in active_downloads:
                    # A download of the same post is in progress
                    download_event = active_downloads[paw.platform_id]
                else:
                    download_event = threading.Event()
                    active_downloads[paw.platform_id] = download_event
                    is_primary_downloader = True

            if not is_primary_downloader:
                download_event.wait(timeout=60)
            else:
                if paw.needs_video_length_check:
                    if downloads.is_video_longer_than(paw.url, MAX_VIDEO_MINUTES):
                        results.append(get_too_big_inline_query_result())
                        bot.answer_inline_query(query.id, results)
                        return
                try:
                    result: MagicWords = write_to_cache(bot, paw)
                except Exception as e:
                    bot_tools.send_message_to_admin(bot, ADMIN_USER_ID,
                                                    "i messed up\n\n" + e.__str__() + "\n\nURL: " + paw.url)
                    result: MagicWords = MagicWords.ERROR

                with download_lock:
                    download_event.set()
                    if paw.platform_id in active_downloads:
                        del active_downloads[paw.platform_id]

                if result == MagicWords.TOO_BIG:
                    results.append(get_too_big_inline_query_result())
                    bot.answer_inline_query(query.id, results)
                    return

                elif result == MagicWords.ERROR:
                    bot_tools.send_message_to_admin(bot, ADMIN_USER_ID, "i messed up\n\nURL: " + paw.url)
                    results.append(get_error_inline_query_result())
                    bot.answer_inline_query(query.id, results)
                    return

        results += inline_send_media_from_cache(paw, query)

        if len(results) > 0:
            bot.answer_inline_query(query.id, results)


active_downloads = {}
download_lock = threading.Lock()
