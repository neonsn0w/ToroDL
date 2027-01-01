from pathlib import Path

from telebot.types import InputMediaPhoto, InputMediaVideo, CallbackQuery, ReactionTypeEmoji
from toro import db_tools, urls, bot_tools, downloads, file_tools
from toro.cache import send_audio_from_cache
from toro.config import logger, ADMIN_USER_ID


def handle_spoiler_button(bot, call):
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


def handle_audio_button(bot, call: CallbackQuery):
    shortcode = call.data.split("$")[1]
    url = urls.get_yt_video_url(shortcode)
    bot.answer_callback_query(call.id, "Getting audio...")

    if send_audio_from_cache(bot, call.message, url, shortcode):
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

def register_inline_keyboards(bot):
    @bot.callback_query_handler(func=lambda call: True)
    def callback_query(call):
        if call.data.startswith("spoiler"):
            handle_spoiler_button(bot, call)
        elif call.data.startswith("a"):
            handle_audio_button(bot, call)
