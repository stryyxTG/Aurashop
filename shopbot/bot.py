import asyncio
import logging

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.types import BufferedInputFile, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from .config import load_settings
from .catalog import Catalog
from .catalog_ui import CatalogUI
from .rich_text import description_from_message
from .inventory import Inventory
from .inventory_ui import InventoryUI
from .ui import PreviewState, notice, render


def create_router(settings, catalog, inventory=None):
    router = Router()
    states: dict[int, PreviewState] = {}
    catalog_ui = CatalogUI(catalog)
    inventory = inventory or Inventory(catalog, settings)
    inventory_ui = InventoryUI(inventory)

    async def page(user_id, action):
        is_admin = user_id in settings.admins
        if is_admin:
            await catalog.clear_draft(user_id)
        result = await catalog_ui.handle(action, user_id, is_admin)
        if result:
            return result
        stock = sum(row['stock'] for row in await catalog.countries())
        return render(action, states.setdefault(user_id, PreviewState()), name=settings.name,
                      admin=is_admin, support_url=settings.support_url, stock=stock)

    def keyboard(screen):
        return InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text=b.text, url=b.url or None,
                                 callback_data=None if b.url else 'ui:' + b.action, style=b.style or None)
            for b in row] for row in screen.rows])

    @router.message(CommandStart())
    async def start(message: Message):
        if message.chat.type != 'private':
            return
        screen = await page(message.from_user.id, 'home')
        await message.answer(screen.text, reply_markup=keyboard(screen))

    @router.message(Command('admin'))
    async def admin_menu(message: Message):
        if message.chat.type != 'private' or message.from_user.id not in settings.admins:
            await message.answer('Нет доступа.')
            return
        screen = await page(message.from_user.id, 'admin')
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
        if action.startswith(('admin:import', 'admin:upload', 'admin:phone', 'admin:proxy')) and inventory.lock(query.from_user.id).locked():
            await query.answer('Текущая операция ещё выполняется.', show_alert=True)
            return
        await query.answer()
        is_admin = query.from_user.id in settings.admins
        if action.startswith('admin:import_run:'):
            await query.message.answer('Проверяю аккаунты. Подключения выполняются небольшими параллельными пачками.')
        screen = await inventory_ui.handle(action, query.from_user.id, is_admin)
        if screen is None:
            screen = await page(query.from_user.id, action)
        if screen.document_text:
            await query.message.answer_document(BufferedInputFile(screen.document_text.encode('utf-8-sig'), filename='errors.txt'))
        try:
            await query.message.edit_text(screen.text, reply_markup=keyboard(screen))
        except TelegramBadRequest as exc:
            if 'message is not modified' not in str(exc).lower():
                raise

    @router.message()
    async def other(message: Message):
        if message.chat.type != 'private':
            return
        actor = message.from_user.id
        screen = await inventory_ui.message(message, actor in settings.admins)
        if screen:
            await message.answer(screen.text, reply_markup=keyboard(screen))
            return
        draft = await catalog.draft(actor) if actor in settings.admins else None
        if draft:
            if (message.text or '').strip() == '/cancel':
                screen = await page(actor, draft[1].get('back', 'admin:countries:0'))
            else:
                try:
                    description = description_from_message(message)
                    screen = await catalog_ui.submit(actor, True, message.text or message.caption or '', description)
                except ValueError as exc:
                    screen = catalog_ui.prompt(str(exc), 'Отправьте текст ещё раз', draft[1].get('back', 'admin:countries:0'))
            await message.answer(screen.text, reply_markup=keyboard(screen))
            return
        await message.answer('Нажмите /start, чтобы открыть меню магазина.')

    return router


async def main():
    settings = load_settings()
    if not settings.token:
        raise SystemExit('Укажите BOT_TOKEN в .env. Для просмотра без токена: python preview.py')
    catalog = Catalog(settings.database_path)
    await catalog.initialize()
    inventory = Inventory(catalog, settings)
    await inventory.recover()

    dispatcher = Dispatcher()
    dispatcher.include_router(create_router(settings, catalog, inventory))
    bot = Bot(settings.token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    try:
        await dispatcher.start_polling(bot, allowed_updates=dispatcher.resolve_used_update_types())
    finally:
        await inventory.close()
        await bot.session.close()


def run():
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
