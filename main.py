from pathlib import Path

import html
import json
import logging
import os
import platform
import random
import shutil
import string
import telebot
import threading
import urllib
import urllib.request
import uuid
import yt_dlp
from dotenv import load_dotenv
from strip_markdown import strip_markdown
from telebot.types import InputMediaPhoto, InputMediaVideo, Message, InputMediaDocument, ReactionTypeEmoji, \
    CallbackQuery, InlineQueryResultPhoto, InlineQueryResultDocument, InlineQueryResultVideo, InlineQueryResultArticle, \
    InputTextMessageContent, InlineKeyboardMarkup, InlineKeyboardButton

from toro import urls, downloads, instagram_cookies, file_tools, captions, bot_tools, db_tools, ig_extractor, \
    exceptions, commands

# --- Setup ---

logger = logging.getLogger(__name__)
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

load_dotenv()

file_tools.cleanup()

BOT_TOKEN = os.getenv("BOT_TOKEN")
PRIVATE_CHANNEL_ID = os.getenv("PRIVATE_CHANNEL_ID")
ADMIN_USER_ID = os.getenv("ADMIN_USER_ID")
TEMP_DIR = Path("media-downloads")
IMG_DIR = Path("img")

if not BOT_TOKEN or not PRIVATE_CHANNEL_ID or not ADMIN_USER_ID or not TEMP_DIR or not IMG_DIR:
    raise RuntimeError("Unable to get vars from .env")

bot = telebot.TeleBot(BOT_TOKEN)

db_tools.prepare_db()  # Creates the DB if not present

BIGRAT_FILE_ID = bot_tools.get_photo_file_id(bot, "img/bigrat.jpg", PRIVATE_CHANNEL_ID)
SAD_TORO_FILE_ID = bot_tools.get_photo_file_id(bot, "img/toro-sad-256.png", PRIVATE_CHANNEL_ID)

MAX_DESCRIPTION_LENGTH = 900

commands.register_commands(bot)

active_downloads = {}
download_lock = threading.Lock()


@bot.inline_handler(lambda query: True)
def inline_handler(query):
    results = []

    if "https://" not in query.query:
        return

    url = urls.extract_https_url(query.query)
    if not url:
        return

    url = urls.unfix_url(url)

    if not urls.validate_url(url):
        return

    platform_id = urls.get_platform_video_id(url)
    media_count = db_tools.get_number_of_media_by_platform_id(platform_id)

    filename = urls.get_filename(url, "mp4")
    if filename == "-1":
        return

    if media_count == 0:
        download_event = None
        is_primary_downloader = False

        with download_lock:
            if platform_id in active_downloads:
                # A download of the same post is in progress
                download_event = active_downloads[platform_id]
            else:
                download_event = threading.Event()
                active_downloads[platform_id] = download_event
                is_primary_downloader = True

        if not is_primary_downloader:
            download_event.wait(timeout=60)
        else:
            try:
                if "youtube.com" in url or "youtu.be" in url or "bilibili.com" in url or "b23.tv" in url or "twitch.tv" in url:
                    if "youtube.com" in url or "youtu.be" in url:
                        try:
                            yt_url = urls.get_yt_video_url(urls.get_yt_video_id(url))
                            if downloads.is_video_longer_than(yt_url, 600):  # 10 mins
                                results.append(InlineQueryResultArticle(
                                    id=str(uuid.uuid4()),
                                    title="🤯 Video too long",
                                    description="Videos longer than 10 minutes are not supported.",
                                    input_message_content=InputTextMessageContent(
                                        "The video you tried to download is longer than 10 minutes.")
                                ))
                                bot.answer_inline_query(query.id, results)
                                return
                        except Exception:
                            return
                    elif "bilibili.com" in url or "b23.tv" in url:
                        try:
                            if downloads.is_video_longer_than(url, 600):  # 10 mins
                                results.append(InlineQueryResultArticle(
                                    id=str(uuid.uuid4()),
                                    title="🤯 Video too long",
                                    description="Videos longer than 10 minutes are not supported.",
                                    input_message_content=InputTextMessageContent(
                                        "The video you tried to download is longer than 10 minutes.")
                                ))
                                bot.answer_inline_query(query.id, results)
                                return
                        except Exception:
                            return

                    file_path = Path("yt-dlp-downloads/" + filename)

                    try:
                        if "youtu" in url:
                            if downloads.is_video_longer_than(url, 150):
                                downloads.download_video_720(urls.get_yt_video_url(urls.get_yt_video_id(url)), filename)
                            else:
                                downloads.download_video(urls.get_yt_video_url(urls.get_yt_video_id(url)), filename)
                        elif "twitch.tv" in url:
                            if downloads.is_video_longer_than(url, 45):
                                downloads.download_video_720(url, filename)
                            else:
                                downloads.download_video_1080(url, filename)
                        else:
                            downloads.download_video_720(url, filename)
                    except Exception as e:
                        logger.error(f"Single video error: {e}")
                        bot_tools.send_message_to_admin(bot, ADMIN_USER_ID,
                                                        "i messed up\n\n" + e.__str__() + "\n\nURL: " + url)
                        results.append(InlineQueryResultArticle(
                            id=str(uuid.uuid4()),
                            title="😢 Error",
                            description="An error occurred.",
                            input_message_content=InputTextMessageContent(
                                "An error occurred.")
                        ))
                        bot.answer_inline_query(query.id, results)
                        return

                    if file_path.exists():
                        if file_tools.is_file_smaller_than_50mb(str(file_path)):
                            with file_path.open("rb") as f:
                                db_tools.add_video(bot.send_video(PRIVATE_CHANNEL_ID, f).video.file_id,
                                                   urls.get_platform_video_id(url), urls.get_platform(url))
                        else:
                            results.append(InlineQueryResultArticle(
                                id=str(uuid.uuid4()),
                                title="🤯 File too large",
                                description="The video exceeds Telegram's 50MB bot upload limit.",
                                input_message_content=InputTextMessageContent(
                                    "The video exceeds Telegram's 50MB bot upload limit.")
                            ))
                            bot.answer_inline_query(query.id, results)
                            return
                    else:
                        bot_tools.send_message_to_admin(bot, ADMIN_USER_ID, "i messed up (yt-dlp)\n\nURL: " + url)
                        results.append(InlineQueryResultArticle(
                            id=str(uuid.uuid4()),
                            title="😢 Error",
                            description="An error occurred.",
                            input_message_content=InputTextMessageContent(
                                "An error occurred.")
                        ))
                        bot.answer_inline_query(query.id, results)
                        return
                else:
                    if "instagram.com" in url:
                        try:
                            caption = ig_extractor.download_media_embed(urls.get_ig_video_id(url))
                            already_have_caption = True
                        except Exception as e:
                            shutil.rmtree(f"media-downloads/instagram/{urls.get_ig_video_id(url)}")
                            already_have_caption = False
                            downloads.download_media(url)
                    else:
                        already_have_caption = False
                        downloads.download_media(url)

                    platform_name = urls.get_platform(url)
                    video_id = urls.get_platform_video_id(url)
                    download_path = TEMP_DIR / platform_name / video_id
                    description_tag = urls.get_description_tag(platform_name)

                    if not download_path.exists():
                        bot_tools.send_message_to_admin(bot, ADMIN_USER_ID, "i messed up (gallery-dl)\n\nURL: " + url)
                        instagram_cookies.delete_dead_ig_cookies(bot, ADMIN_USER_ID)
                        results.append(InlineQueryResultArticle(
                            id=str(uuid.uuid4()),
                            title="😢 Error",
                            description="An error occurred.",
                            input_message_content=InputTextMessageContent(
                                "An error occurred.")
                        ))
                        bot.answer_inline_query(query.id, results)
                        return

                    files = [f for f in download_path.iterdir() if f.name.startswith(video_id)]
                    files = file_tools.naturally_sort_filenames(files)

                    if not file_tools.is_arr_smaller_than_50mb(files):
                        logger.warning(f"Files are bigger than 50mb")
                        shutil.rmtree(download_path)
                        results.append(InlineQueryResultArticle(
                            id=str(uuid.uuid4()),
                            title="🤯 File too large",
                            description="The media exceeds Telegram's 50MB bot upload limit.",
                            input_message_content=InputTextMessageContent(
                                "The media exceeds Telegram's 50MB bot upload limit.")
                        ))
                        pass

                    media_files = [f for f in files if f.suffix in ['.webp', '.jpg', '.png', '.mp4', '.gif']]

                    for f in media_files:
                        is_photo = f.suffix in ['.webp', '.jpg', '.png']
                        with f.open('rb') as file_obj:
                            if is_photo:
                                msg = bot.send_photo(PRIVATE_CHANNEL_ID, file_obj)
                                file_id = msg.photo[-1].file_id
                                db_tools.add_photo(file_id, video_id, platform_name)
                            elif f.suffix == '.gif':
                                msg = bot.send_document(PRIVATE_CHANNEL_ID, file_obj)
                                file_id = msg.document.file_id
                                db_tools.add_gif(file_id, video_id, platform_name)
                            else:
                                msg = bot.send_video(PRIVATE_CHANNEL_ID, file_obj)
                                file_id = msg.video.file_id
                                db_tools.add_video(file_id, video_id, platform_name)

                    metadata_files = [f for f in files if f.suffix in ['.txt']]

                    if len(metadata_files) != 0:
                        try:
                            with open(metadata_files[0], 'r') as file:
                                description = json.load(file)[description_tag]

                                if platform_name == "reddit":
                                    description = strip_markdown(description)

                                if len(description) > MAX_DESCRIPTION_LENGTH:
                                    description = description[:MAX_DESCRIPTION_LENGTH] + "..."

                            db_tools.add_description(description, video_id, platform_name)
                        except Exception as e:
                            pass
                    else:
                        if already_have_caption:
                            if len(caption) > MAX_DESCRIPTION_LENGTH:
                                caption = caption[:MAX_DESCRIPTION_LENGTH] + "..."
                                caption = captions.fix_cut_caption_string(caption)

                            db_tools.add_description(caption, video_id, platform_name)
            finally:
                with download_lock:
                    download_event.set()
                    if platform_id in active_downloads:
                        del active_downloads[platform_id]

    if db_tools.get_number_of_descriptions_by_platform_id(platform_id) > 0:
        caption = "<blockquote>" + db_tools.get_first_description(platform_id)[
            0] + "</blockquote>\n" + f'Here\'s your <a href="{url}">media</a> &gt;w&lt;'
    else:
        caption = f'Here\'s your <a href="{url}">media</a> &gt;w&lt;'

    all_media = db_tools.get_all_media(platform_id)

    # You're probably wondering: what in the world is this thing doing here?
    # Why would anyone create an inline keyboard for it to be replaced in a split second?
    # The Telegram API is """funny""", and, for some unknown reason, if you include a custom emoji in a caption of an
    # inline query, the custom emoji gets replaced with its fallback. HOWEVER, if you replace the caption AFTER the
    # user selects the downloaded media, the emoji doesn't get replaced by its fallback. The problem is that the inline
    # message can be edited only if it has a message_id which is "Available only if there is an inline keyboard attached
    # to the message"... https://core.telegram.org/constructor/updateBotInlineSend
    if query.chat_type != "channel": # Oh right, it doesn't work with channels because Telegram said so...
        temp_markup = InlineKeyboardMarkup()
        temp_markup.add(InlineKeyboardButton("⏳", callback_data="loading_emoji"))
    else:
        temp_markup = None

    for index, row in enumerate(all_media):
        file_id, _, _, media_type = row

        if media_type == "photo":
            results.append(InlineQueryResultPhoto(
                id=str(uuid.uuid4()),
                photo_url=file_id,
                thumbnail_url=file_id,
                title="Send photo",
                caption=caption,
                parse_mode="HTML",
                reply_markup=temp_markup
            ))
        elif media_type == "gif":
            results.append(InlineQueryResultDocument(
                id=str(uuid.uuid4()),
                document_url=file_id,
                title="Send GIF",
                mime_type="application/pdf",
                caption=caption,
                parse_mode="HTML",
                reply_markup=temp_markup
            ))
        elif media_type == "video":
            results.append(InlineQueryResultVideo(
                id=str(uuid.uuid4()),
                video_url=file_id,
                caption=caption,
                parse_mode="HTML",
                thumbnail_url=file_id,
                title="Send video",
                mime_type="video/mp4",
                reply_markup=temp_markup
            ))

    if len(results) > 0:
        bot.answer_inline_query(query.id, results)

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

def handle_spoiler_button(call):
    new_state = bool(int(call.data.split("_")[1]))
    current_state = not new_state

    if len(call.message.reply_markup.keyboard[0]) == 1:
        markup = bot_tools.gen_spoiler_markup(current_state)
    else:
        markup = bot_tools.gen_spoiler_markup_with_audio(  # Yes, this is awful, I'm aware.
            call.message.reply_markup.keyboard[0][1].callback_data.split("$")[1], current_state)

    if call.message.photo:
        file_id = call.message.photo[-1].file_id
        media = InputMediaPhoto(media=file_id, has_spoiler=new_state, caption=call.message.caption,
                                caption_entities=call.message.caption_entities)
    else:
        file_id = call.message.video.file_id
        media = InputMediaVideo(media=file_id, has_spoiler=new_state, caption=call.message.caption,
                                caption_entities=call.message.caption_entities)

    bot.edit_message_media(media, call.message.chat.id, call.message.id, reply_markup=markup)
    if new_state:
        bot.answer_callback_query(call.id, "Spoiler enabled!")
    else:
        bot.answer_callback_query(call.id, "Spoiler Disabled!")


def handle_audio_button(call: CallbackQuery):
    shortcode = call.data.split("$")[1]
    url = urls.get_yt_video_url(shortcode)
    bot.answer_callback_query(call.id, "Getting audio...")

    if send_audio_from_cache(call.message, url, shortcode):
        bot.set_message_reaction(call.message.chat.id, call.message.id, [ReactionTypeEmoji('👌')])
        return

    bot.set_message_reaction(call.message.chat.id, call.message.id, [ReactionTypeEmoji('👀')])

    filename = urls.get_filename(url, "m4a")
    file_path = Path("yt-dlp-downloads/" + filename)
    base_name = Path(filename).stem

    try:
        info = downloads.download_audio(url, filename)

        # Upload
        if file_path.exists():
            if file_tools.is_file_smaller_than_50mb(str(file_path)):
                thumb_path = next(
                    (p for p in Path("yt-dlp-downloads").glob(f"{base_name}.*") if p != file_path),
                    None
                )
                with file_path.open('rb') as audio_file, thumb_path.open('rb') as thumb_file:
                    resp = bot.send_audio(
                        chat_id=call.message.chat.id,
                        audio=audio_file,
                        title=info.get("track") or info.get("title"),
                        performer=info.get("artist") or info.get("uploader"),
                        thumbnail=thumb_file,
                        caption=f'<tg-emoji emoji-id=\"5868424437426037642\">✅</tg-emoji> Here\'s your {urls.get_platform_emoji(url)}<a href="{url}">audio</a>',
                        parse_mode="HTML",
                        reply_to_message_id=call.message.id
                    )
                # Save to DB
                db_tools.add_sound(resp.audio.file_id, urls.get_platform_video_id(url), urls.get_platform(url))
                bot.set_message_reaction(call.message.chat.id, call.message.id, [ReactionTypeEmoji('👌')])
            else:
                bot.set_message_reaction(call.message.chat.id, call.message.id, [ReactionTypeEmoji('🤯')])
        else:
            raise FileNotFoundError("Download failed, file not found.")
    except Exception as e:
        logger.error(f"Single video error: {e}")
        bot_tools.send_message_to_admin(bot, ADMIN_USER_ID, "i messed up\n\n" + e.__str__() + "\n\nURL: " + url)

    finally:
        if file_path.exists():
            file_path.unlink()
        if thumb_path.exists():
            thumb_path.unlink()


@bot.callback_query_handler(func=lambda call: True)
def callback_query(call):
    if call.data.startswith("spoiler"):
        handle_spoiler_button(call)
    elif call.data.startswith("a"):
        handle_audio_button(call)


@bot.message_handler(func=lambda msg: True)
def echo_all(message):
    text = message.text or ""

    # That absolutely huge rat
    if "bigrat.monster" in text.lower():
        if BIGRAT_FILE_ID:
            bot.send_photo(message.chat.id, BIGRAT_FILE_ID, reply_to_message_id=message.message_id)
        return

    if "https://" not in text:
        return

    url = urls.extract_https_url(text)
    if not url:
        return

    # Separate handling for direct mp4 file URLs
    if urls.check_if_mp4_url(url):
        process_direct_mp4(message, url)
        return

    url = urls.unfix_url(url)

    if not urls.validate_url(url):
        return

    platform_id = urls.get_platform_video_id(url)
    media_count = db_tools.get_number_of_media_by_platform_id(platform_id)

    if media_count > 0:
        send_media_from_cache(message, url, platform_id, media_count)
        return

    if "youtube.com" in url or "youtu.be" in url:
        try:
            yt_url = urls.get_yt_video_url(urls.get_yt_video_id(url))
            if downloads.is_video_longer_than(yt_url, 600):  # 10 mins
                bot.set_message_reaction(message.chat.id, message.id, [ReactionTypeEmoji('🤯')])
                return
        except Exception:
            return

    if "bilibili.com" in url or "b23.tv" in url:
        try:
            if downloads.is_video_longer_than(url, 600):  # 10 mins
                bot.set_message_reaction(message.chat.id, message.id, [ReactionTypeEmoji('🤯')])
                return
        except Exception:
            return

    process_new_download(message, url)


# --- CORE LOGIC ---

def process_new_download(message: Message, url: str):
    """Orchestrates the download of content from supported platforms."""

    is_single_video_platform = any(x in url for x in ["youtube.com", "youtu.be", "twitch.tv", "bilibili.com", "b23.tv"])
    bot.set_message_reaction(message.chat.id, message.id, [ReactionTypeEmoji('👀')])

    if is_single_video_platform:
        filename = urls.get_filename(url, "mp4")
        if filename == "-1":
            return

        file_path = Path("yt-dlp-downloads/" + filename)

        try:
            # YouTube specific logic to avoid issues with additional data in the url (like playlist info)
            if "youtu" in url:
                if downloads.is_video_longer_than(url, 150):
                    downloads.download_video_720(urls.get_yt_video_url(urls.get_yt_video_id(url)), filename)
                else:
                    downloads.download_video(urls.get_yt_video_url(urls.get_yt_video_id(url)), filename)
            elif "twitch.tv" in url:
                if downloads.is_video_longer_than(url, 45):
                    downloads.download_video_720(url, filename)
                else:
                    downloads.download_video_1080(url, filename)
            else:
                downloads.download_video_720(url, filename)

            # Upload
            if file_path.exists():
                if file_tools.is_file_smaller_than_50mb(str(file_path)):
                    with file_path.open('rb') as video_file:
                        if any(x in url for x in ["youtube.com", "youtu.be"]):
                            resp = bot.send_video(
                                chat_id=message.chat.id,
                                video=video_file,
                                supports_streaming=True,
                                caption=f'<tg-emoji emoji-id=\"5868424437426037642\">✅</tg-emoji> Here\'s your {urls.get_platform_emoji(url)}<a href="{url}">video</a>',
                                parse_mode="HTML",
                                reply_to_message_id=message.message_id,
                                reply_markup=bot_tools.gen_spoiler_markup_with_audio(urls.get_platform_video_id(url)),
                                timeout=100
                            )
                        else:
                            resp = bot.send_video(
                                chat_id=message.chat.id,
                                video=video_file,
                                supports_streaming=True,
                                caption=f'<tg-emoji emoji-id=\"5868424437426037642\">✅</tg-emoji> Here\'s your {urls.get_platform_emoji(url)}<a href="{url}">video</a>',
                                parse_mode="HTML",
                                reply_to_message_id=message.message_id,
                                reply_markup=bot_tools.gen_spoiler_markup(),
                                timeout=100
                            )
                    # Save to DB
                    db_tools.add_video(resp.video.file_id, urls.get_platform_video_id(url), urls.get_platform(url))
                    bot.set_message_reaction(message.chat.id, message.id, [ReactionTypeEmoji('👌')])
                else:
                    error_msg = bot_tools.send_too_big_msg(bot, message, SAD_TORO_FILE_ID)
                    bot.set_message_reaction(message.chat.id, message.id, [ReactionTypeEmoji('🤯')])
                    bot_tools.safe_delete(bot, error_msg, 3)
            else:
                raise FileNotFoundError("Download failed, file not found.")

        except Exception as e:
            logger.error(f"Single video error: {e}")
            error_msg = bot_tools.send_error_msg(bot, message, SAD_TORO_FILE_ID)
            bot.set_message_reaction(message.chat.id, message.id, [ReactionTypeEmoji('😢')])

            bot_tools.safe_delete(bot, error_msg, 3)
            bot_tools.send_message_to_admin(bot, ADMIN_USER_ID, "i messed up\n\n" + e.__str__() + "\n\nURL: " + url)

        finally:
            if file_path.exists():
                file_path.unlink()

    else:
        try:
            process_gallery_download(message, url)
        except exceptions.FileTooBigException:
            error_msg = bot_tools.send_too_big_msg(bot, message, SAD_TORO_FILE_ID)
            bot.set_message_reaction(message.chat.id, message.id, [ReactionTypeEmoji('🤯')])
            bot_tools.safe_delete(bot, error_msg, 3)
        except Exception as e:
            logger.error(f"Gallery routine error: {e}")
            bot_tools.send_message_to_admin(bot, ADMIN_USER_ID, "i messed up\n\n" + e.__str__() + "\n\nURL: " + url)


def send_audio_from_cache(message: Message, url: str, platform_id: str) -> bool:
    row = db_tools.get_first_sound(platform_id)

    if not row:
        return False

    audio_file_id = row[0]

    bot.send_audio(message.chat.id,
                   audio=audio_file_id,
                   reply_to_message_id=message.message_id,
                   caption=f'<tg-emoji emoji-id=\"5868424437426037642\">✅</tg-emoji> Here\'s your {urls.get_platform_emoji(url)}<a href="{url}">audio</a>',
                   parse_mode="HTML")

    return True


def send_media_from_cache(message: Message, url: str, platform_id: str, count: int):
    """Handles sending media that already exists in the database."""
    if db_tools.get_number_of_descriptions_by_platform_id(platform_id) > 0:
        caption = "<blockquote>" + db_tools.get_first_description(platform_id)[
            0] + "</blockquote>\n" + f'<tg-emoji emoji-id=\"5868424437426037642\">✅</tg-emoji> Here\'s your {urls.get_platform_emoji(url)}<a href="{url}">media</a>'
    else:
        caption = f'<tg-emoji emoji-id=\"5868424437426037642\">✅</tg-emoji> Here\'s your {urls.get_platform_emoji(url)}<a href="{url}">media</a>'

    _, _, platform_name, _ = db_tools.get_first_media(platform_id)

    if count == 1 or platform_name == "youtube":
        media_data = db_tools.get_first_media(platform_id)
        file_id, _, _, media_type = media_data

        if media_type == "photo":
            bot.send_photo(message.chat.id, file_id, caption=caption,
                           parse_mode="HTML", reply_to_message_id=message.message_id,
                           reply_markup=bot_tools.gen_spoiler_markup())
        elif media_type == "gif":
            bot.send_document(message.chat.id, file_id, caption=caption,
                              parse_mode="HTML", reply_to_message_id=message.message_id)
        else:
            if platform_name == "youtube":
                bot.send_video(message.chat.id, file_id, caption=caption,
                               supports_streaming=True, parse_mode="HTML",
                               reply_to_message_id=message.message_id,
                               reply_markup=bot_tools.gen_spoiler_markup_with_audio(urls.get_platform_video_id(url)))
            else:
                bot.send_video(message.chat.id, file_id, caption=caption,
                               supports_streaming=True, parse_mode="HTML",
                               reply_to_message_id=message.message_id,
                               reply_markup=bot_tools.gen_spoiler_markup())
    else:
        # Multi-media handling (Albums)
        all_media = db_tools.get_all_media(platform_id)
        input_media_list = []

        for index, row in enumerate(all_media):
            file_id, _, _, media_type = row
            # Only the first item gets the caption
            current_caption = caption if index == 0 else None

            if media_type == "photo":
                input_media_list.append(InputMediaPhoto(file_id, caption=current_caption, parse_mode="HTML"))
            elif media_type == "gif":
                input_media_list.append(InputMediaDocument(file_id, caption=current_caption, parse_mode="HTML"))
            elif media_type == "video":
                input_media_list.append(
                    InputMediaVideo(file_id, caption=current_caption, parse_mode="HTML", supports_streaming=True))

        # Send in groups of 10, since it's the maximum that Telegram allows.
        for chunk in file_tools.chunk_list(input_media_list, 10):
            bot.send_media_group(message.chat.id, media=chunk, reply_to_message_id=message.message_id)

        # Send Audio if exists
        audio_data = db_tools.get_first_sound(platform_id)
        if audio_data:
            bot.send_audio(message.chat.id, audio=audio_data[0], reply_to_message_id=message.message_id)

    bot.set_message_reaction(message.chat.id, message.id, [ReactionTypeEmoji('👌')])


def process_direct_mp4(message: Message, url: str):
    """Downloads and sends a direct MP4 link."""
    filename = ''.join(random.choices(string.ascii_letters + string.digits, k=8)) + '.mp4'
    file_path = Path(filename)

    if urls.check_if_mp4_url_is_larger_than_50mb(url):
        error_msg = bot_tools.send_too_big_msg(bot, message, SAD_TORO_FILE_ID)
        bot.set_message_reaction(message.chat.id, message.id, [ReactionTypeEmoji('🤯')])

        bot_tools.safe_delete(bot, error_msg, 3)
        return

    bot.set_message_reaction(message.chat.id, message.id, [ReactionTypeEmoji('👀')])

    try:
        urllib.request.urlretrieve(url, filename)

        with file_path.open('rb') as video_file:
            bot.send_video(
                chat_id=message.chat.id,
                video=video_file,
                supports_streaming=True,
                caption=f'<tg-emoji emoji-id=\"5868424437426037642\">✅</tg-emoji> Here\'s your <a href="{url}">video</a>',
                parse_mode="HTML",
                reply_to_message_id=message.message_id
            )


    except Exception as e:
        logger.error(f"Direct download error: {e}")
        error_msg = bot_tools.send_error_msg(bot, message, SAD_TORO_FILE_ID)
        bot.set_message_reaction(message.chat.id, message.id, [ReactionTypeEmoji('😢')])
        bot_tools.safe_delete(bot, error_msg, 3)
        bot_tools.send_message_to_admin(bot, ADMIN_USER_ID,
                                        "i messed up (yt-dlp)\n\n" + e.__str__() + "\n\nURL: " + url)
    finally:
        if file_path.exists():
            file_path.unlink()


def process_gallery_download(message: Message, url: str):
    """Handles URLs with multiple photos and videos, uses gallery-dl."""
    if "instagram.com" in url:
        try:
            caption = ig_extractor.download_media_embed(urls.get_ig_video_id(url))
            already_have_caption = True
        except Exception as e:
            shutil.rmtree(f"media-downloads/instagram/{urls.get_ig_video_id(url)}")
            already_have_caption = False
            downloads.download_media(url)
    else:
        already_have_caption = False
        downloads.download_media(url)

    platform_name = urls.get_platform(url)
    video_id = urls.get_platform_video_id(url)
    download_path = TEMP_DIR / platform_name / video_id
    description_tag = urls.get_description_tag(platform_name)

    if not download_path.exists():
        bot_tools.send_message_to_admin(bot, ADMIN_USER_ID, "i messed up (gallery-dl)\n\nURL: " + url)
        bot.set_message_reaction(message.chat.id, message.id, [ReactionTypeEmoji('😢')])
        instagram_cookies.delete_dead_ig_cookies(bot, ADMIN_USER_ID)
        return

    files = [f for f in download_path.iterdir() if f.name.startswith(video_id)]
    files = file_tools.naturally_sort_filenames(files)

    if not file_tools.is_arr_smaller_than_50mb(files):
        logger.warning(f"Files are bigger than 50mb")
        shutil.rmtree(download_path)
        raise exceptions.FileTooBigException()

    media_items = []

    media_files = [f for f in files if f.suffix in ['.webp', '.jpg', '.png', '.mp4', '.gif']]

    for f in media_files:
        is_photo = f.suffix in ['.webp', '.jpg', '.png']
        with f.open('rb') as file_obj:
            if is_photo:
                msg = bot.send_photo(PRIVATE_CHANNEL_ID, file_obj)
                file_id = msg.photo[-1].file_id
                db_tools.add_photo(file_id, video_id, platform_name)
                media_items.append(InputMediaPhoto(file_id))
            elif f.suffix == '.gif':
                msg = bot.send_document(PRIVATE_CHANNEL_ID, file_obj)
                file_id = msg.document.file_id
                db_tools.add_gif(file_id, video_id, platform_name)
                media_items.append(InputMediaDocument(file_id))
            else:
                msg = bot.send_video(PRIVATE_CHANNEL_ID, file_obj)
                file_id = msg.video.file_id
                db_tools.add_video(file_id, video_id, platform_name)
                media_items.append(InputMediaVideo(file_id, supports_streaming=True))

    # Add caption to first item
    if media_items:
        metadata_files = [f for f in files if f.suffix in ['.txt']]

        if len(metadata_files) != 0:
            try:
                with open(metadata_files[0], 'r') as file:
                    description = json.load(file)[description_tag]

                    if platform_name == "reddit":
                        description = strip_markdown(description)

                    if len(description) > MAX_DESCRIPTION_LENGTH:
                        description = description[:MAX_DESCRIPTION_LENGTH] + "..."

                    media_items[0].caption = "<blockquote>" + html.escape(
                        description) + "</blockquote>\n" + f'<tg-emoji emoji-id=\"5868424437426037642\">✅</tg-emoji> Here\'s your {urls.get_platform_emoji(url)}<a href="{url}">media</a>'

                db_tools.add_description(description, video_id, platform_name)
            except Exception as e:
                print("DIOCANEPORCO\n" + e.__str__())
                media_items[
                    0].caption = f'<tg-emoji emoji-id=\"5868424437426037642\">✅</tg-emoji> Here\'s your {urls.get_platform_emoji(url)}<a href="{url}">media</a>'
        else:
            if already_have_caption:
                if len(caption) > MAX_DESCRIPTION_LENGTH:
                    caption = caption[:MAX_DESCRIPTION_LENGTH] + "..."
                    caption = captions.fix_cut_caption_string(caption)

                media_items[
                    0].caption = "<blockquote>" + caption + "</blockquote>\n" + f'<tg-emoji emoji-id=\"5868424437426037642\">✅</tg-emoji> Here\'s your {urls.get_platform_emoji(url)}<a href="{url}">media</a>'
                db_tools.add_description(caption, video_id, platform_name)
            else:
                media_items[
                    0].caption = f'<tg-emoji emoji-id=\"5868424437426037642\">✅</tg-emoji> Here\'s your {urls.get_platform_emoji(url)}<a href="{url}">media</a>'

        media_items[0].parse_mode = "HTML"

        if len(media_files) == 1 and (
                isinstance(media_items[0], InputMediaPhoto) or isinstance(media_items[0], InputMediaVideo)):
            if isinstance(media_items[0], InputMediaPhoto):
                bot.send_photo(message.chat.id, media_items[0].media, media_items[0].caption, parse_mode="HTML",
                               reply_markup=bot_tools.gen_spoiler_markup(), reply_to_message_id=message.message_id)
            else:
                bot.send_video(message.chat.id, media_items[0].media, caption=media_items[0].caption, parse_mode="HTML",
                               reply_markup=bot_tools.gen_spoiler_markup(), reply_to_message_id=message.message_id)
        else:
            # Send in groups of 10, since it's the maximum that Telegram allows.
            for chunk in file_tools.chunk_list(media_items, 10):
                bot.send_media_group(message.chat.id, media=chunk, reply_to_message_id=message.message_id)

    audio_files = [f for f in files if f.suffix == '.mp3']
    if audio_files:
        with audio_files[0].open('rb') as f:
            msg = bot.send_audio(PRIVATE_CHANNEL_ID, f)
            file_id = msg.audio.file_id
            db_tools.add_sound(file_id, video_id, platform_name)
            bot.send_audio(message.chat.id, file_id, reply_to_message_id=message.message_id)

    # Delete files
    shutil.rmtree(download_path)

    bot.set_message_reaction(message.chat.id, message.id, [ReactionTypeEmoji('👌')])


# --- Entry Point ---

if __name__ == '__main__':
    try:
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

bot.infinity_polling()
