# Name: EmojiID
# Author: @GeassMod
# Version: 1.1.0
# Description: Достаёт emoji-id премиум-эмодзи: реплаем на сообщение или отправь эмодзи после команды .emid — кинет чистый document_id.
# requires: none
# meta developer: @GeassMod

__version__ = (1, 1, 0)

import logging

from .. import loader, utils
from herokutl.tl.custom import Message

logger = logging.getLogger(__name__)

strings_ru = {
    "no_emoji": "🟠 <b>Премиум-эмодзи не найдено. Реплаем или отправь эмодзи после команды:</b> <code>.emid \U0001F955</code>",
}


def _u16(s: str) -> int:
    # Telegram считает оффсеты в UTF-16 кодовых единицах
    return len(s.encode("utf-16-le")) // 2


def _u16_to_py(text: str, u16pos: int) -> int:
    acc = 0
    for i, ch in enumerate(text):
        if acc >= u16pos:
            return i
        acc += _u16(ch)
    return len(text)


def _attr(e, *names):
    for n in names:
        v = getattr(e, n, None)
        if v is not None:
            return v
    return 0


def _is_custom(e) -> bool:
    return type(e).__name__ in ("MessageEntityCustomEmoji", "CustomEmoji")


@loader.tds
class EmojiIDMod(loader.Module):
    """Достаёт emoji-id премиум-эмодзи (.emid)"""

    strings = {"name": "EmojiID", **strings_ru}

    async def _collect(self, message):
        """Собирает (doc_id, символ) премиум-эмодзи: из аргументов команды или из реплая"""
        found = []
        ents = []
        text = ""

        # 1) реплай
        if message.is_reply:
            try:
                reply = await message.get_reply_message()
                text = reply.raw_text or ""
                ents = list(reply.entities or [])
            except Exception:
                pass

        # 2) эмодзи после команды (если в реплае не нашлось)
        if not any(_is_custom(e) for e in ents):
            args = utils.get_args_raw(message) or ""
            if args:
                prefix_u16 = _u16(message.raw_text or "") - _u16(args)
                for e in message.entities or []:
                    if not _is_custom(e):
                        continue
                    off = int(_attr(e, "OFFSET", "offset"))
                    if off < prefix_u16:
                        continue  # часть команды, не аргумента
                    ln = int(_attr(e, "LENGTH", "length")) or 1
                    start = _u16_to_py(args, off - prefix_u16)
                    end = _u16_to_py(args, off - prefix_u16 + ln)
                    doc_id = _attr(e, "document_id")
                    if doc_id:
                        found.append((str(doc_id), args[start:end]))
                if found:
                    return found

        for e in ents:
            if not _is_custom(e):
                continue
            off = int(_attr(e, "OFFSET", "offset"))
            ln = int(_attr(e, "LENGTH", "length")) or 1
            start = _u16_to_py(text, off)
            end = _u16_to_py(text, off + ln)
            doc_id = _attr(e, "document_id")
            if doc_id:
                found.append((str(doc_id), text[start:end]))
        return found

    @loader.command(ru_doc="Достать emoji-id премиум-эмодзи (реплаем или эмодзи после команды)")
    async def emid(self, message: Message):
        """Показать emoji-id премиум-эмодзи"""
        try:
            found = await self._collect(message)
            if not found:
                await utils.answer(message, self.strings["no_emoji"])
                return
            # чистые айдишники без оформления, чтобы копировать
            ids = "\n".join(doc_id for doc_id, _ in found)
            try:
                await message.delete()
            except Exception:
                pass
            await message.client.send_message(message.chat_id, ids, parse_mode=None)
        except Exception:
            logger.exception("emid failed")
