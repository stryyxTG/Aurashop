import asyncio
import logging

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from .config import load_settings
from .ui import PreviewState, notice, render


async def main():
    settings = load_settings()
    if not settings.token:
        raise SystemExit('Укажите BOT_TOKEN в .env. Для просмотра без токена: python preview.py')
    router = Router()
    states: dict[int, PreviewState] = {}

    def page(user_id, action):
        return render(action, states.setdefault(user_id, PreviewState()), name=settings.name,
                      admin=user_id in settings.admins, support_url=settings.support_url)

    def keyboard(screen):
        return InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text=b.text, url=b.url or None,
                                 callback_data=None if b.url else 'ui:' + b.action, style=b.style or None)
            for b in row] for row in screen.rows])

    @router.message(CommandStart())
    async def start(message: Message):
        if message.chat.type != 'private':
            return
        screen = page(message.from_user.id, 'home')
        await message.answer(screen.text, reply_markup=keyboard(screen))

    @router.callback_query(F.data.startswith('ui:'))
    async def navigate(query: CallbackQuery):
        if not query.message or query.message.chat.type != 'private':
            await query.answer()
            return
        action = query.data[3:]
        if action.startswith('notice:'):
            await query.answer(notice(action), show_alert=True)
            return
        if action.split(':')[0] in {'admin', 'manage'} and query.from_user.id not in settings.admins:
            await query.answer('Нет доступа.', show_alert=True)
            return
        await query.answer()
        screen = page(query.from_user.id, action)
        try:
            await query.message.edit_text(screen.text, reply_markup=keyboard(screen))
        except TelegramBadRequest as exc:
            if 'message is not modified' not in str(exc).lower():
                raise

    @router.message()
    async def other(message: Message):
        if message.chat.type == 'private':
            await message.answer('Пока доступен просмотр интерфейса. Нажмите /start, чтобы открыть меню.')

    dispatcher = Dispatcher()
    dispatcher.include_router(router)
    bot = Bot(settings.token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    try:
        await dispatcher.start_polling(bot, allowed_updates=dispatcher.resolve_used_update_types())
    finally:
        await bot.session.close()


def run():
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
