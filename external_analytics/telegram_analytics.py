import logging
from aiogram import Bot
from config import BOT_TOKEN

logger = logging.getLogger(__name__)


class TelegramAnalytics:
    def __init__(self) -> None:
        self.bot = Bot(token=BOT_TOKEN)

    async def get_bot_info(self) -> dict:
        try:
            me = await self.bot.get_me()
            return {
                "bot_id": me.id,
                "username": me.username,
                "first_name": me.first_name,
                "can_join_groups": me.can_join_groups,
                "can_read_all_group_messages": me.can_read_all_group_messages,
                "supports_inline_queries": me.supports_inline_queries,
            }
        except Exception as exc:
            logger.error(f"Failed to get bot info: {exc}")
            return {}

