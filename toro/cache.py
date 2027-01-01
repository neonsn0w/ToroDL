import json
import uuid

import telebot
from strip_markdown import strip_markdown
from telebot.types import Message, InlineQuery, InlineQueryResult, InlineKeyboardMarkup, InlineKeyboardButton, \
    InlineQueryResultCachedPhoto, InlineQueryResultCachedDocument, InlineQueryResultCachedVideo, InputMediaPhoto, \
    InputMediaDocument, InputMediaVideo, ReactionTypeEmoji

from toro import Paw, downloads, file_tools, db_tools, captions, urls, bot_tools
from toro.config import MagicWords, PRIVATE_CHANNEL_ID, MAX_DESCRIPTION_LENGTH
from toro.downloads import instagram_download_from_embed


def write_to_cache(bot: telebot.TeleBot, paw: Paw.Paw) -> MagicWords:
    ig_embed = False
    caption = ""

    if paw.platform == "instagram":
        caption, ig_embed = instagram_download_from_embed(paw)

    if not ig_embed:
        downloads.download_media(paw.url)

    if not paw.download_path.exists():
        return MagicWords.ERROR

    files = [f for f in paw.download_path.iterdir() if f.name.startswith(paw.platform_id)]
    files = file_tools.naturally_sort_filenames(files)

    if not file_tools.is_arr_smaller_than_50mb(files):
        return MagicWords.TOO_BIG

    media_files = [f for f in files if f.suffix in ['.webp', '.jpg', '.png', '.mp4', '.gif']]

    for f in media_files:
        is_photo = f.suffix in ['.webp', '.jpg', '.png']
        with f.open('rb') as file_obj:
            if is_photo:
                msg = bot.send_photo(PRIVATE_CHANNEL_ID, file_obj)
                file_id = msg.photo[-1].file_id
                db_tools.add_photo(file_id, paw.platform_id, paw.platform)
            elif f.suffix == '.gif':
                msg = bot.send_document(PRIVATE_CHANNEL_ID, file_obj)
                file_id = msg.document.file_id
                db_tools.add_gif(file_id, paw.platform_id, paw.platform)
            else:
                msg = bot.send_video(PRIVATE_CHANNEL_ID, file_obj)
                file_id = msg.video.file_id
                db_tools.add_video(file_id, paw.platform_id, paw.platform)

    metadata_files = [f for f in files if f.suffix in ['.txt']]

    if len(metadata_files) != 0:
        try:
            with open(metadata_files[0], 'r') as file:
                description = json.load(file)[paw.description_tag]

                if paw.platform == "reddit":
                    description = strip_markdown(description)

                if len(description) > MAX_DESCRIPTION_LENGTH:
                    description = description[:MAX_DESCRIPTION_LENGTH] + "..."

            db_tools.add_description(description, paw.platform_id, paw.platform)
        except Exception:
            pass

    else:
        if ig_embed:
            if len(caption) > MAX_DESCRIPTION_LENGTH:
                caption = caption[:MAX_DESCRIPTION_LENGTH] + "..."
                caption = captions.fix_cut_caption_string(caption)

            db_tools.add_description(caption, paw.platform_id, paw.platform)

    paw.update_db_data()

    return MagicWords.SUCCESS


def send_audio_from_cache(bot, message: Message, url: str, platform_id: str) -> bool:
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


def inline_send_media_from_cache(paw: Paw.Paw, query: InlineQuery) -> list[InlineQueryResult]:
    results = []

    if db_tools.get_number_of_descriptions_by_platform_id(paw.platform_id) > 0:
        caption = "<blockquote>" + db_tools.get_first_description(paw.platform_id)[
            0] + "</blockquote>\n" + f'Here\'s your <a href="{paw.url}">media</a> &gt;w&lt;'
    else:
        caption = f'Here\'s your <a href="{paw.url}">media</a> &gt;w&lt;'

    all_media = db_tools.get_all_media(paw.platform_id)

    # You're probably wondering: what in the world is this thing doing here?
    # Why would anyone create an inline keyboard for it to be replaced in a split second?
    # The Telegram API is """funny""", and, for some unknown reason, if you include a custom emoji in a caption of an
    # inline query, the custom emoji gets replaced with its fallback. HOWEVER, if you replace the caption AFTER the
    # user selects the downloaded media, the emoji doesn't get replaced by its fallback. The problem is that the inline
    # message can be edited only if it has a message_id which is "Available only if there is an inline keyboard attached
    # to the message"... https://core.telegram.org/constructor/updateBotInlineSend
    if query.chat_type != "channel":  # Oh right, it doesn't work with channels because Telegram said so...
        temp_markup = InlineKeyboardMarkup()
        temp_markup.add(InlineKeyboardButton("⏳", callback_data="loading_emoji"))
    else:
        temp_markup = None

    for index, row in enumerate(all_media):
        file_id, _, _, media_type = row

        if media_type == "photo":
            results.append(InlineQueryResultCachedPhoto(
                id=str(uuid.uuid4()),
                photo_file_id=file_id,
                title="Send photo",
                caption=caption,
                parse_mode="HTML",
                reply_markup=temp_markup
            ))
        elif media_type == "gif":
            results.append(InlineQueryResultCachedDocument(
                id=str(uuid.uuid4()),
                document_file_id=file_id,
                title="Send GIF",
                caption=caption,
                parse_mode="HTML",
                reply_markup=temp_markup
            ))
        elif media_type == "video":
            results.append(InlineQueryResultCachedVideo(
                id=str(uuid.uuid4()),
                video_file_id=file_id,
                caption=caption,
                parse_mode="HTML",
                title="Send video",
                reply_markup=temp_markup
            ))

    return results


def send_media_from_cache(bot: telebot.TeleBot, message: Message, paw: Paw.Paw):
    if paw.has_description:
        caption = "<blockquote>" + db_tools.get_first_description(paw.platform_id)[
            0] + "</blockquote>\n" + f'<tg-emoji emoji-id=\"5868424437426037642\">✅</tg-emoji> Here\'s your {urls.get_platform_emoji(paw.url)}<a href="{paw.url}">media</a>'
    else:
        caption = f'<tg-emoji emoji-id=\"5868424437426037642\">✅</tg-emoji> Here\'s your {urls.get_platform_emoji(paw.url)}<a href="{paw.url}">media</a>'

    all_media = db_tools.get_all_media(paw.platform_id)

    reply_markup: InlineKeyboardMarkup = None
    if paw.platform == "youtube":
        reply_markup: InlineKeyboardMarkup = bot_tools.gen_spoiler_markup_with_audio(paw.platform_id)
    elif len(all_media) == 1 and all_media[0][3] != "gif":
        reply_markup: InlineKeyboardMarkup = bot_tools.gen_spoiler_markup()

    if len(all_media) == 1:
        file_id, _, _, media_type = all_media[0]
        if media_type == "photo":
            bot.send_photo(
                message.chat.id, file_id, caption=caption, parse_mode="HTML",
                reply_to_message_id=message.message_id, reply_markup=reply_markup
            )
        elif media_type == "gif":
            bot.send_document(
                message.chat.id, file_id, caption=caption, parse_mode="HTML",
                reply_to_message_id=message.message_id
            )
        elif media_type == "video":
            bot.send_video(
                message.chat.id, file_id, caption=caption, parse_mode="HTML",
                supports_streaming=True, reply_to_message_id=message.message_id,
                reply_markup=reply_markup
            )
    else:
        input_media_list = []

        for index, row in enumerate(all_media):
            file_id, _, _, media_type = row
            # Only the first item gets the caption
            current_caption = caption if index == 0 else None

            if media_type == "photo":
                input_media_list.append(
                    InputMediaPhoto(file_id, caption=current_caption, parse_mode="HTML"))
            elif media_type == "gif":
                input_media_list.append(InputMediaDocument(file_id, caption=current_caption, parse_mode="HTML"))
            elif media_type == "video":
                input_media_list.append(
                    InputMediaVideo(file_id, caption=current_caption, parse_mode="HTML", supports_streaming=True))

        # Send in groups of 10, since it's the maximum that Telegram allows.
        for chunk in file_tools.chunk_list(input_media_list, 10):
            bot.send_media_group(message.chat.id, media=chunk, reply_to_message_id=message.message_id)

    # Send Audio if exists
    audio_data = db_tools.get_first_sound(paw.platform_id)
    if audio_data:
        bot.send_audio(message.chat.id, audio=audio_data[0], reply_to_message_id=message.message_id)

    bot.set_message_reaction(message.chat.id, message.id, [ReactionTypeEmoji('👌')])
