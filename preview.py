"""Local browser preview of the same screens used by the Telegram bot."""
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4

from aiohttp import web

from shopbot.config import load_settings
from shopbot.ui import PreviewState, notice, render


def create_app():
    settings = load_settings()
    sessions: dict[str, PreviewState] = {}

    async def index(request):
        return web.FileResponse(Path(__file__).parent / 'shopbot' / 'preview.html')

    async def screen(request):
        payload = await request.json()
        action = str(payload.get('action', 'home'))[:100]
        sid = request.cookies.get('preview_session')
        if sid not in sessions:
            sid = uuid4().hex
            sessions[sid] = PreviewState()
        if action.startswith('notice:'):
            response = web.json_response({'notice': notice(action)})
        else:
            page = render(action, sessions[sid], name=settings.name,
                          admin=payload.get('admin') is True, support_url=settings.support_url)
            response = web.json_response(asdict(page))
        response.set_cookie('preview_session', sid, httponly=True, samesite='Strict')
        response.headers['Cache-Control'] = 'no-store'
        return response

    app = web.Application(client_max_size=2048)
    app.router.add_get('/', index)
    app.router.add_post('/screen', screen)
    return app


if __name__ == '__main__':
    settings = load_settings()
    print('Локальный предпросмотр. Токен не требуется. Изменения данных не сохраняются.')
    web.run_app(create_app(), host='127.0.0.1', port=settings.preview_port)
