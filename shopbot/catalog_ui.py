"""Catalog screens and forms shared by the bot and local preview."""
from html import escape

from .catalog import CatalogError, price, title
from .rich_text import description_block
from .ui import Screen, back, button, money

PAGE_SIZE = 8


def paginate(items, page, prefix):
    pages = max(1, (len(items) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(0, min(page, pages - 1))
    arrows = []
    if page:
        arrows.append(button('‹', f'{prefix}:{page - 1}'))
    if pages > 1:
        arrows.append(button(f'{page + 1} / {pages}', 'notice:page'))
    if page + 1 < pages:
        arrows.append(button('›', f'{prefix}:{page + 1}'))
    return items[page * PAGE_SIZE:(page + 1) * PAGE_SIZE], [arrows] if arrows else []


class CatalogUI:
    def __init__(self, catalog):
        self.catalog = catalog

    async def public_countries(self, page=0):
        items, arrows = paginate(await self.catalog.countries(), page, 'buy')
        rows = [[button(f"{row['name']} · {row['stock']} шт.", f"country:{row['id']}:0")] for row in items]
        text = '<b>Купить аккаунты</b>\n\nВыберите страну.' if items else '<b>Купить аккаунты</b>\n\nКаталог пока пуст. Новые страны появятся здесь.'
        return Screen(text, rows + arrows + [back(text='‹ В главное меню')])

    async def public_country(self, identity, page=0):
        country = await self.catalog.country(identity)
        if not country:
            return Screen('Страна больше недоступна.', [back('buy')])
        items, arrows = paginate(await self.catalog.departments(identity), page, f'country:{identity}')
        rows = [[button(f"{row['name']} · {money(row['price'])} · {row['stock']} шт.", f"product:{row['id']}")] for row in items]
        text = f"<b>{escape(country['name'])}</b>\n\n" + ('Выберите отдел.' if items else 'В этой стране пока нет доступных отделов.')
        return Screen(text, rows + arrows + [back('buy', '‹ Все страны')])

    async def public_department(self, identity):
        row = await self.catalog.department(identity)
        if not row:
            return Screen('Отдел больше недоступен.', [back('buy')])
        text = f"<b>{escape(row['country_name'])} · {escape(row['name'])}</b>"
        text += description_block(row['description'])
        text += f"\n\nЦена за аккаунт: <b>{money(row['price'])}</b>\nВ наличии: <b>{row['stock']} шт.</b>"
        text += '\n\nСейчас нет аккаунтов в наличии.' if not row['stock'] else '\n\nОплата и выдача пока недоступны в тестовой версии.'
        return Screen(text, [back(f"country:{row['country_id']}:0")])

    async def admin_countries(self, page=0):
        items, arrows = paginate(await self.catalog.countries(False), page, 'admin:countries')
        rows = [[button(row['name'] + ('' if row['visible'] else ' · скрыта'), f"admin:country:{row['id']}")] for row in items]
        text = '<b>Страны и отделы</b>\n\n' + ('Выберите страну для управления.' if items else 'Стран пока нет. Добавьте первую.')
        return Screen(text, rows + arrows + [[button('＋ Добавить страну', 'admin:country_new', 'primary')], back('admin')])

    async def admin_country(self, identity, page=0):
        row = await self.catalog.country(identity, False)
        if not row:
            return Screen('Страна не найдена.', [back('admin:countries:0')])
        items, arrows = paginate(await self.catalog.departments(identity, False), page, f'admin:country:{identity}')
        text = (f"<b>{escape(row['name'])}</b>\n\n"
                f"Для покупателей: <b>{'видна' if row['visible'] else 'скрыта'}</b>\n\nВыберите отдел или создайте новый.")
        rows = [[button(f"{d['name']} · {money(d['price'])}" + ('' if d['visible'] else ' · скрыт'), f"admin:department:{d['id']}")] for d in items]
        rows += arrows + [[button('＋ Создать отдел', f'admin:department_new:{identity}', 'primary')],
                          [button('Изменить название', f'admin:edit:country:{identity}:name')],
                          [button('Скрыть от покупателей' if row['visible'] else 'Показать покупателям', f'admin:toggle:country:{identity}')],
                          back('admin:countries:0', '‹ Все страны')]
        return Screen(text, rows)

    async def admin_department(self, identity):
        row = await self.catalog.department(identity, False)
        if not row:
            return Screen('Отдел не найден.', [back('admin:countries:0')])
        text = (f"<b>{escape(row['country_name'])} · {escape(row['name'])}</b>\n\n"
                f"Цена: <b>{money(row['price'])}</b>\nВ наличии: <b>{row['stock']} шт.</b>\n"
                f"Видимость отдела: <b>{'показан' if row['visible'] else 'скрыт'}</b>\n\n<b>Описание</b>")
        text += description_block(row['description']) or '\nНе задано.'
        country = await self.catalog.country(row['country_id'], False)
        if not country['visible']:
            text += '\n\n<i>Страна скрыта — отдел недоступен покупателям.</i>'
        rows = [[button('Название', f'admin:edit:department:{identity}:name'), button('Цена', f'admin:edit:department:{identity}:price')],
                [button('Аккаунты и загрузка', f'admin:upload_department:{identity}', 'primary')],
                [button('Изменить описание', f'admin:edit:department:{identity}:description')],
                [button('Скрыть от покупателей' if row['visible'] else 'Показать покупателям', f'admin:toggle:department:{identity}')],
                back(f"admin:country:{row['country_id']}")]
        return Screen(text, rows)

    async def form(self, actor, kind, payload, text, hint):
        await self.catalog.set_draft(actor, kind, payload)
        return self.prompt(text, hint, payload.get('back', 'admin:countries:0'))

    @staticmethod
    def prompt(text, hint, target):
        return Screen(text, [[button('Отменить', target)]], input_hint=hint)

    async def handle(self, action, actor, admin):
        parts = action.split(':')
        if parts[0] == 'admin' or action == 'manage:products':
            if not admin:
                return Screen('Нет доступа к управлению каталогом.', [back()])
            await self.catalog.clear_draft(actor)
        try:
            if parts[0] == 'buy':
                return await self.public_countries(int(parts[1]) if len(parts) > 1 else 0)
            if parts[0] == 'country':
                return await self.public_country(int(parts[1]), int(parts[2]) if len(parts) > 2 else 0)
            if parts[0] == 'product':
                return await self.public_department(int(parts[1]))
            if action == 'manage:products' or action == 'admin:countries':
                return await self.admin_countries()
            if len(parts) > 1 and parts[0] == 'admin':
                if parts[1] == 'countries':
                    return await self.admin_countries(int(parts[2]))
                if parts[1] == 'country':
                    return await self.admin_country(int(parts[2]), int(parts[3]) if len(parts) > 3 else 0)
                if parts[1] == 'department':
                    return await self.admin_department(int(parts[2]))
                if parts[1] == 'country_new':
                    return await self.form(actor, 'country_new', {}, '<b>Новая страна</b>\n\nОтправьте название. Можно сразу с флагом: 🇺🇸 США.', 'Название страны')
                if parts[1] == 'department_new':
                    identity = int(parts[2])
                    if not await self.catalog.country(identity, False):
                        raise CatalogError('Страна не найдена.')
                    return await self.form(actor, 'department_name', {'country': identity, 'back': f'admin:country:{identity}'},
                                           '<b>Новый отдел · 1 из 3</b>\n\nОтправьте название отдела.', 'Например: Стандарт')
                if parts[1] in {'edit', 'toggle'}:
                    entity, identity = parts[2], int(parts[3])
                    if entity not in {'country', 'department'}:
                        raise CatalogError('Раздел не найден.')
                    row = await (self.catalog.country(identity, False) if entity == 'country' else self.catalog.department(identity, False))
                    if not row:
                        raise CatalogError('Раздел не найден.')
                    if parts[1] == 'toggle':
                        await self.catalog.update(entity, identity, 'visible', 1 - row['visible'], actor)
                        return await (self.admin_country(identity) if entity == 'country' else self.admin_department(identity))
                    field = parts[4]
                    prompts = {'name': ('Отправьте новое название.', 'Новое название'),
                               'price': ('Отправьте цену в долларах. Например: 1.5 или 0,014.', 'Цена в $'),
                               'description': ('Отправьте описание с форматированием и премиум-эмодзи.\n«-» — убрать описание.', 'Описание отдела')}
                    if field not in prompts or (entity == 'country' and field != 'name'):
                        raise CatalogError('Поле недоступно.')
                    target = f'admin:{entity}:{identity}'
                    payload = dict(entity=entity, identity=identity, field=field, back=target)
                    return await self.form(actor, 'edit', payload, '<b>Редактирование</b>\n\n' + prompts[field][0], prompts[field][1])
        except (ValueError, IndexError) as exc:
            message = str(exc) if isinstance(exc, CatalogError) else 'Эта кнопка больше недоступна. Откройте каталог заново.'
            return Screen(escape(message), [back('admin:countries:0' if admin and parts[0] == 'admin' else 'buy')])
        return None

    async def submit(self, actor, admin, text, description):
        if not admin:
            return Screen('Нет доступа к управлению каталогом.', [back()])
        draft = await self.catalog.draft(actor)
        if not draft:
            return None
        kind, payload = draft
        target = payload.get('back', 'admin:countries:0')
        try:
            if kind == 'country_new':
                identity = await self.catalog.create_country(text, actor)
                await self.catalog.clear_draft(actor)
                return await self.admin_country(identity)
            if kind == 'department_name':
                payload['name'] = title(text)
                return await self.form(actor, 'department_price', payload,
                                       '<b>Новый отдел · 2 из 3</b>\n\nОтправьте цену одного аккаунта в долларах. Например: 1.5 или 0,014.', 'Цена в $')
            if kind == 'department_price':
                payload['price'] = price(text)
                return await self.form(actor, 'department_description', payload,
                                       '<b>Новый отдел · 3 из 3</b>\n\nОтправьте описание. Жирный текст, цитаты, ссылки и премиум-эмодзи сохранятся.\nЕсли описание не нужно — отправьте «-».', 'Описание отдела')
            if kind == 'department_description':
                identity = await self.catalog.create_department(payload['country'], payload['name'], payload['price'], description, actor)
                await self.catalog.clear_draft(actor)
                return await self.admin_department(identity)
            if kind == 'edit':
                value = description if payload['field'] == 'description' else text
                await self.catalog.update(payload['entity'], payload['identity'], payload['field'], value, actor)
                await self.catalog.clear_draft(actor)
                return await (self.admin_country(payload['identity']) if payload['entity'] == 'country' else self.admin_department(payload['identity']))
            raise CatalogError('Форма устарела. Отмените её и откройте заново.')
        except CatalogError as exc:
            return self.prompt(escape(str(exc)), 'Попробуйте ещё раз', target)
