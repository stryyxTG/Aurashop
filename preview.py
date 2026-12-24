"""Local browser preview of the same screens used by the Telegram bot."""
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4
import re

from aiohttp import web

from shopbot.config import load_settings
from shopbot.catalog import Catalog
from shopbot.catalog_ui import CatalogUI
from shopbot.rich_text import plain_description
from shopbot.ui import PreviewState, Screen, back, notice, render


def create_app(database_path=None):
    settings = load_settings()
    sessions: dict[str, PreviewState] = {}
    catalog = Catalog(database_path or settings.database_path)
    catalog_ui = CatalogUI(catalog)

    async def index(request):
        return web.FileResponse(Path(__file__).parent / 'shopbot' / 'preview.html')

    async def screen(request):
        payload = await request.json()
        action = str(payload.get('action', 'home'))[:100]
        sid = request.cookies.get('preview_session')
        if not sid or not re.fullmatch(r'[a-f0-9]{32}', sid):
            sid = uuid4().hex
        sessions.setdefault(sid, PreviewState())
        actor = -int(sid[:12], 16)
        admin = payload.get('admin') is True
        if 'text' in payload:
            if not admin:
                return web.json_response({'error': 'Нет доступа.'}, status=403)
            raw = str(payload['text'])
            try:
                page = await catalog_ui.submit(actor, admin, raw, plain_description(raw))
            except ValueError as exc:
                from html import escape
                page = catalog_ui.prompt(escape(str(exc)), 'Попробуйте ещё раз', 'admin:countries:0')
            response = web.json_response(asdict(page) if page else {'notice': 'Откройте форму заново.'})
        elif action.startswith('notice:'):
            response = web.json_response({'notice': notice(action)})
        else:
            await catalog.clear_draft(actor)
            page = await catalog_ui.handle(action, actor, admin)
            if action == 'manage:upload' or action.startswith(('admin:upload', 'admin:import', 'admin:phone_', 'admin:proxy')):
                page = Screen('Загрузка аккаунтов и настройка прокси доступны администратору через Telegram-бота.', [back('admin' if admin else 'home')])
            if page is None:
                stock = sum(row['stock'] for row in await catalog.countries())
                page = render(action, sessions[sid], name=settings.name,
                              admin=admin, support_url=settings.support_url, stock=stock)
            response = web.json_response(asdict(page))
        response.set_cookie('preview_session', sid, httponly=True, samesite='Strict')
        response.headers['Cache-Control'] = 'no-store'
        return response

    async def startup(app):
        await catalog.initialize()

    app = web.Application(client_max_size=16384)
    app.on_startup.append(startup)
    app.router.add_get('/', index)
    app.router.add_post('/screen', screen)
    return app


if __name__ == '__main__':
    settings = load_settings()
    print('Локальный предпросмотр. Токен не требуется. Каталог сохраняется в базе.')
    web.run_app(create_app(), host='127.0.0.1', port=settings.preview_port)
