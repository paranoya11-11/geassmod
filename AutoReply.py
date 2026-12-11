# Name: AutoReply
# Author: @GeassMod
# Version: 1.2.0
# Description: Customizable automatic replies for Heroku Userbot.

__version__ = (1, 2, 0)

# meta developer: @GeassMod

import asyncio
import time
import html

from .. import loader, utils
from herokutl.tl.custom import Message


@loader.tds
class AutoReplyMod(loader.Module):
    """Fully customizable automatic reply system."""

    strings = {
        "name": "AutoReply",
    }

    strings_ru = {
        "name": "AutoReply",
    }

    def __init__(self):
        self.config = loader.ModuleConfig(
            loader.ConfigValue(
                "enabled",
                False,
                "Enable AutoReply",
                validator=loader.validators.Boolean(),
            ),
            loader.ConfigValue(
                "reply_text",
                "Привет! Сейчас меня нет на месте. Отвечу позже!",
                "Automatic reply message (HTML supported)",
                validator=loader.validators.String(),
            ),
            loader.ConfigValue(
                "private_only",
                True,
                "Reply only in private messages",
                validator=loader.validators.Boolean(),
            ),
            loader.ConfigValue(
                "reply_groups",
                False,
                "Enable replies in groups",
                validator=loader.validators.Boolean(),
            ),
            loader.ConfigValue(
                "delete_on_reply",
                True,
                "Delete previous auto reply when user messages again",
                validator=loader.validators.Boolean(),
            ),
            loader.ConfigValue(
                "ignore_contacts",
                False,
                "Ignore contacts",
                validator=loader.validators.Boolean(),
            ),
            loader.ConfigValue(
                "ignore_bots",
                True,
                "Ignore bots",
                validator=loader.validators.Boolean(),
            ),
            loader.ConfigValue(
                "ignore_forwarded",
                False,
                "Ignore forwarded messages",
                validator=loader.validators.Boolean(),
            ),
            loader.ConfigValue(
                "delay",
                1,
                "Reply delay in seconds",
                validator=loader.validators.Integer(
                    minimum=0,
                    maximum=60,
                ),
            ),
            loader.ConfigValue(
                "cooldown",
                60,
                "Cooldown in minutes",
                validator=loader.validators.Integer(
                    minimum=0,
                    maximum=10080,
                ),
            ),
            loader.ConfigValue(
                "ignore_ids",
                [],
                "Blacklist: user IDs that never get replies",
                validator=loader.validators.Series(
                    loader.validators.Integer()
                ),
            ),
            loader.ConfigValue(
                "allow_ids",
                [],
                "Allowed user IDs (empty = everyone)",
                validator=loader.validators.Series(
                    loader.validators.Integer()
                ),
            ),
        )

    async def client_ready(self):
        self._cooldowns = self.get("cooldowns", {})
        self._auto_replies = self.get("auto_replies", {})

        if not isinstance(self._cooldowns, dict):
            self._cooldowns = {}

        if not isinstance(self._auto_replies, dict):
            self._auto_replies = {}

    def _save_data(self):
        self.set("cooldowns", self._cooldowns)
        self.set("auto_replies", self._auto_replies)

    def _make_key(self, chat_id, sender_id):
        return f"{chat_id}:{sender_id}"

    def _render(self, sender):
        """Render placeholders in the reply."""

        text = self.config["reply_text"]

        username = getattr(sender, "username", None)

        values = {
            "{name}": getattr(sender, "first_name", "") or "",
            "{first_name}": getattr(sender, "first_name", "") or "",
            "{last_name}": getattr(sender, "last_name", "") or "",
            "{username}": f"@{username}" if username else "",
            "{id}": str(sender.id),
        }

        for key, value in values.items():
            text = text.replace(key, html.escape(str(value)))

        return text

    async def _delete_previous(self, message):
        """Delete the previous automatic reply in this chat."""

        if not self.config["delete_on_reply"]:
            return

        key = self._make_key(
            message.chat_id,
            message.sender_id,
        )

        data = self._auto_replies.get(key)

        if not data:
            return

        try:
            await self.client.delete_messages(
                data["chat_id"],
                data["message_id"],
            )

            self._auto_replies.pop(key, None)
            self._save_data()

        except Exception:
            pass

    def _is_blacklisted(self, sender_id):
        """Blacklist always wins, no matter the settings."""

        return sender_id in self.config["ignore_ids"]

    async def _collect_ids(self, message, skip_first=False):
        """User IDs from args (space/comma separated) or from the reply."""

        raw = utils.get_args_raw(message) or ""
        tokens = raw.replace(",", " ").split()

        if skip_first and tokens:
            tokens = tokens[1:]

        ids = []

        for token in tokens:
            token = token.lstrip("@")

            if token.lstrip("-").isdigit():
                ids.append(int(token))

        if not ids and message.is_reply:
            reply = await message.get_reply_message()

            if reply and reply.sender_id:
                ids.append(reply.sender_id)

        return list(dict.fromkeys(ids))

    # -------------------------
    # COMMANDS
    # -------------------------

    @loader.command(ru_doc="Включить автоответчик")
    async def aron(self, message: Message):
        """Enable AutoReply."""

        self.config["enabled"] = True

        await utils.answer(
            message,
            "🟢 <b>AutoReply включён.</b>",
        )

    @loader.command(ru_doc="Выключить автоответчик")
    async def aroff(self, message: Message):
        """Disable AutoReply."""

        self.config["enabled"] = False

        await utils.answer(
            message,
            "🔴 <b>AutoReply выключен.</b>",
        )

    @loader.command(ru_doc="Изменить сообщение автоответчика")
    async def artext(self, message: Message):
        """Change automatic reply text."""

        text = utils.get_args_raw(message)

        if not text:
            await utils.answer(
                message,
                "❌ Укажи текст.\n\n"
                "<code>.artext Новый текст</code>",
            )
            return

        self.config["reply_text"] = text

        await utils.answer(
            message,
            "✅ <b>Текст автоответа обновлён.</b>",
        )

    @loader.command(ru_doc="Предпросмотр автоответа")
    async def arpreview(self, message: Message):
        """Preview automatic reply."""

        sender = await message.get_sender()

        if not sender:
            await utils.answer(
                message,
                "❌ Не удалось получить пользователя.",
            )
            return

        await utils.answer(
            message,
            "<b>AutoReply Preview:</b>\n\n"
            + self._render(sender),
        )

    @loader.command(ru_doc="Переключить ответы контактам")
    async def arcontacts(self, message: Message):
        """Toggle replies to contacts."""

        if self.config["ignore_contacts"]:
            self.config["ignore_contacts"] = False

            await utils.answer(
                message,
                "🟢 <b>AutoReply теперь отвечает контактам.</b>",
            )
        else:
            self.config["ignore_contacts"] = True

            await utils.answer(
                message,
                "🔴 <b>AutoReply больше не отвечает контактам.</b>",
            )

    @loader.command(ru_doc="Чёрный список: .arblack [add/del] [ID или реплай]")
    async def arblack(self, message: Message):
        """Manage the blacklist: .arblack [add/del] [ids|reply]."""

        raw = utils.get_args_raw(message) or ""
        parts = raw.split()
        action = parts[0].lower() if parts else ""

        # --- show the list ---
        if action not in ("add", "del"):
            blacklist = self.config["ignore_ids"]

            if not blacklist:
                await utils.answer(
                    message,
                    "🖤 <b>Чёрный список пуст.</b>\n\n"
                    "Добавить: <code>.arblack add</code> реплаем на юзера\n"
                    "или <code>.arblack add 123456789</code>",
                )
                return

            lines = ["🖤 <b>Чёрный список AutoReply</b>\n"]

            for uid in blacklist[:20]:
                try:
                    entity = await self.client.get_entity(uid)

                    name = getattr(entity, "first_name", "") or ""

                    if getattr(entity, "last_name", None):
                        name += " " + entity.last_name

                    username = getattr(entity, "username", None)

                    if username:
                        name += f" (@{username})"
                except Exception:
                    name = "?"

                lines.append(f"• <code>{uid}</code> — {html.escape(name or '?')}")

            if len(blacklist) > 20:
                lines.append(f"\n... и ещё {len(blacklist) - 20}")

            lines.append(
                "\nУбрать: <code>.arblack del &lt;ID&gt;</code> "
                "или реплаем: <code>.arblack del</code>"
            )

            await utils.answer(message, "\n".join(lines))
            return

        # --- add / del ---
        ids = await self._collect_ids(message, skip_first=True)

        if not ids:
            await utils.answer(
                message,
                "❌ Укажи ID или ответь на сообщение юзера.\n\n"
                "<code>.arblack add 123456789</code>\n"
                "<code>.arblack del 123456789</code>",
            )
            return

        blacklist = list(self.config["ignore_ids"])

        if action == "add":
            added = [uid for uid in ids if uid not in blacklist]

            if not added:
                await utils.answer(
                    message,
                    "⚠️ <b>Эти юзеры уже в чёрном списке.</b>",
                )
                return

            blacklist.extend(added)
            self.config["ignore_ids"] = blacklist

            shown = ", ".join(f"<code>{uid}</code>" for uid in added)

            await utils.answer(
                message,
                f"🖤 <b>В чёрном списке ({len(blacklist)}):</b> {shown}\n"
                "<i>AutoReply им больше не ответит — никогда.</i>",
            )
        else:
            removed = [uid for uid in ids if uid in blacklist]

            if not removed:
                await utils.answer(
                    message,
                    "⚠️ <b>Этих юзеров и так нет в чёрном списке.</b>",
                )
                return

            self.config["ignore_ids"] = [
                uid for uid in blacklist if uid not in removed
            ]

            shown = ", ".join(f"<code>{uid}</code>" for uid in removed)

            await utils.answer(
                message,
                f"✅ <b>Убрано из чёрного списка ({len(removed)}):</b> {shown}",
            )

    @loader.command(ru_doc="Показать настройки автоответчика")
    async def arstatus(self, message: Message):
        """Show AutoReply status."""

        enabled = self.config["enabled"]
        contacts_on = not self.config["ignore_contacts"]

        text = (
            "<b>GEASS MODULES | AutoReply</b>\n\n"
            f"<b>Status:</b> {'🟢 ON' if enabled else '🔴 OFF'}\n"
            f"<b>Private only:</b> {self.config['private_only']}\n"
            f"<b>Groups:</b> {self.config['reply_groups']}\n"
            f"<b>Reply to contacts:</b> "
            f"{'🟢 yes' if contacts_on else '🔴 no'}\n"
            f"<b>Delete previous reply:</b> "
            f"{self.config['delete_on_reply']}\n"
            f"<b>Ignore bots:</b> {self.config['ignore_bots']}\n"
            f"<b>Ignore forwarded:</b> {self.config['ignore_forwarded']}\n"
            f"<b>Blacklist:</b> {len(self.config['ignore_ids'])} юзеров\n"
            f"<b>Delay:</b> {self.config['delay']} sec.\n"
            f"<b>Cooldown:</b> {self.config['cooldown']} min."
        )

        await utils.answer(message, text)

    @loader.command(ru_doc="Очистить историю автоответчика")
    async def arclear(self, message: Message):
        """Clear cooldown and reply history."""

        self._cooldowns = {}
        self._auto_replies = {}

        self._save_data()

        await utils.answer(
            message,
            "✅ <b>История AutoReply очищена.</b>",
        )

    # -------------------------
    # MESSAGE WATCHER
    # -------------------------

    @loader.watcher(no_commands=True)
    async def autoreply_watcher(self, message: Message):
        """Handle incoming messages and automatic replies."""

        if getattr(message, "out", False):
            return

        sender = await message.get_sender()

        if not sender or not getattr(sender, "id", None):
            return

        sender_id = sender.id
        chat_id = message.chat_id

        # Delete the previous automatic reply first.
        # This works even if AutoReply has been disabled.
        await self._delete_previous(message)

        if not self.config["enabled"]:
            return

        # Blacklist always wins — before any other checks.
        if self._is_blacklisted(sender_id):
            return

        # Private / group restrictions.
        if message.is_private:
            pass
        else:
            if self.config["private_only"]:
                return

            if not self.config["reply_groups"]:
                return

        # Ignore forwarded messages.
        if (
            self.config["ignore_forwarded"]
            and getattr(message, "fwd_from", None)
        ):
            return

        # Whitelist.
        allowed = self.config["allow_ids"]

        if allowed and sender_id not in allowed:
            return

        # Ignore bots.
        if (
            self.config["ignore_bots"]
            and getattr(sender, "bot", False)
        ):
            return

        # Ignore contacts.
        if (
            self.config["ignore_contacts"]
            and getattr(sender, "contact", False)
        ):
            return

        key = self._make_key(chat_id, sender_id)

        # Cooldown.
        now = time.time()
        last_reply = self._cooldowns.get(key, 0)

        cooldown = self.config["cooldown"] * 60

        if cooldown and now - last_reply < cooldown:
            return

        # Delay.
        delay = self.config["delay"]

        if delay:
            await asyncio.sleep(delay)

        # Check settings again after delay.
        if not self.config["enabled"]:
            return

        # Build reply.
        reply = self._render(sender)

        if not reply.strip():
            return

        try:
            # Send reply.
            sent = await message.reply(reply)

            # Save message information.
            self._auto_replies[key] = {
                "chat_id": chat_id,
                "message_id": sent.id,
            }

            self._cooldowns[key] = time.time()

            self._save_data()

        except Exception:
            return
