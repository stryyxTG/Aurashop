"""Admin upload flow; network work is delegated to the unchanged legacy engine."""
import asyncio
from html import escape
import json
import logging
from pathlib import Path

from .catalog import CatalogError
from .catalog_ui import paginate
from .ui import Screen, back, button


class InventoryUI:
    def __init__(self, inventory):
        self.inventory = inventory
        self.catalog = inventory.catalog

    async def job_screen(self, job, prefix=''):
        identity = job['id']
        payload = job['payload']
        department = await self.catalog.department(job['department_id'], False)
        text = prefix + f"<b>Загрузка · {escape(department['country_name'])} / {escape(department['name'])}</b>\n\n"
        from .legacy_accounts.proxy_store import load_global_proxy
        from .legacy_accounts.proxy_utils import format_proxy_summary
        country = await self.catalog.country(department['country_id'], False)
        proxy = json.loads(country['proxy_json']) if country['proxy_json'] else await asyncio.to_thread(load_global_proxy)
        text += 'Прокси: ' + escape(format_proxy_summary(proxy)) + '\n\n'
        rows = []
        if job['stage'] == 'upload':
            text += ('Отправляйте .session, .json или .zip. JSON можно прислать раньше сессии.\n'
                     'Пароль 2FA берётся из JSON. После загрузки нажмите «Готово».\n\n'
                     f"Принято сессий: <b>{len(payload.get('sessions', []))}</b>")
            rows = [[button('Готово · проверить и добавить', f'admin:import_run:{identity}', 'primary')]]
        elif job['stage'] in {'phone', 'code', 'password'}:
            text += {'phone': 'Отправьте номер телефона с кодом страны.',
                     'code': 'Отправьте код входа для своего аккаунта.',
                     'password': 'Отправьте пароль двухэтапной аутентификации.'}[job['stage']]
        else:
            result = payload.get('last_result', {})
            text += f"Добавлено за последнюю проверку: <b>{result.get('success', 0)}</b>\n"
            text += f"Всего добавлено из загрузки: <b>{sum(bool(item.get('created_id')) for item in payload.get('sessions', []))}</b>\n"
            text += f"Ошибок: <b>{len(result.get('errors', []))}</b>"
            if job['stage'] == 'result':
                text += '\n\nНе принятые файлы сохранены. Можно повторить проверку.'
                rows.append([button('Повторить проверку', f'admin:import_run:{identity}')])
                if result.get('duplicates'):
                    rows += [[button('Заменить имеющиеся в наличии', f'admin:import_run:{identity}:replace')],
                             [button('Да, залить повторы', f'admin:import_run:{identity}:duplicates')]]
                rows.append([button('Добавить JSON или другие файлы', f'admin:import_upload:{identity}')])
        if job['stage'] not in {'done', 'cancelled'}:
            rows.append([button('Завершить загрузку', f'admin:import_cancel:{identity}')])
        rows.append(back(f"admin:upload_department:{job['department_id']}"))
        return Screen(text, rows, document_text='\n'.join(payload.get('last_result', {}).get('errors', [])))

    async def handle(self, action, actor, admin):
        if not (action == 'manage:upload' or action.startswith(('admin:upload', 'admin:import', 'admin:phone_', 'admin:proxy'))):
            return None
        if not admin:
            return Screen('Нет доступа.', [back()])
        inventory = self.inventory
        parts = action.split(':')
        async with inventory.lock(actor):
            await self.catalog.clear_draft(actor)
            try:
                if action == 'manage:upload' or action == 'admin:upload' or action.startswith('admin:upload_page:'):
                    page = int(parts[2]) if len(parts) > 2 else 0
                    items, arrows = paginate(await self.catalog.countries(False), page, 'admin:upload_page')
                    rows = [[button(row['name'], f"admin:upload_country:{row['id']}")] for row in items]
                    return Screen('<b>Загрузка аккаунтов</b>\n\nВыберите страну. Страны и отделы создаются в разделе «Товары».',
                                  rows + arrows + [[button('Сохранённые загрузки', 'admin:imports')],
                                                   [button('Общий прокси', 'admin:proxy:global')], back('admin')])
                if parts[1] == 'upload_country':
                    country = int(parts[2])
                    page = int(parts[3]) if len(parts) > 3 else 0
                    items, arrows = paginate(await self.catalog.departments(country, False), page, f'admin:upload_country:{country}')
                    return Screen('<b>Выберите отдел</b>',
                                  [[button(row['name'], f"admin:upload_department:{row['id']}")] for row in items]
                                  + arrows + [[button('Прокси страны', f'admin:proxy:{country}')], back('admin:upload')])
                if parts[1] == 'upload_department':
                    identity = int(parts[2])
                    row = await self.catalog.department(identity, False)
                    if not row:
                        raise CatalogError('Отдел не найден.')
                    stock = await inventory.stock(identity)
                    text = f"<b>{escape(row['country_name'])} / {escape(row['name'])}</b>\n\nВ продаже: <b>{row['stock']}</b>\n"
                    text += '\n'.join(f"#{item['id']} · {escape(item['phone'] or 'без номера')} · {item['status']}" for item in stock)
                    return Screen(text, [[button('Загрузить session + JSON / ZIP', f'admin:import_new:{identity}', 'primary')],
                                         [button('Добавить по номеру и коду', f'admin:phone_new:{identity}')],
                                         back(f"admin:upload_country:{row['country_id']}")])
                if parts[1] == 'imports':
                    jobs, arrows = paginate(await inventory.jobs(actor), int(parts[2]) if len(parts) > 2 else 0, 'admin:imports')
                    return Screen('<b>Сохранённые загрузки</b>\n\nВыберите загрузку для продолжения.',
                                  [[button(f"Загрузка {row['id'][:6]} · {row['stage']}", f"admin:import:{row['id']}")] for row in jobs] + arrows + [back('admin:upload')])
                if parts[1] == 'proxy':
                    from .legacy_accounts.proxy_store import load_global_proxy
                    from .legacy_accounts.proxy_utils import format_proxy_summary
                    target = parts[2]
                    if target == 'global':
                        proxy = await asyncio.to_thread(load_global_proxy)
                    else:
                        country = await self.catalog.country(int(target), False)
                        if not country:
                            raise CatalogError('Страна не найдена.')
                        proxy = json.loads(country['proxy_json']) if country['proxy_json'] else None
                    await self.catalog.set_draft(actor, 'inventory_proxy', {'target': target})
                    return Screen('<b>Прокси</b>\n\n' + escape(format_proxy_summary(proxy)) +
                                  '\n\nОтправьте прокси в формате socks5://user:password@host:port или поддерживаемую MTProto-ссылку.\n«-» — убрать. У страны после удаления используется общий прокси.', [back('admin:upload')], input_hint='Прокси')
                if parts[1] in {'import_new', 'phone_new'}:
                    active = await inventory.active(actor)
                    if active:
                        return await self.job_screen(active, 'Сначала завершите текущую загрузку.\n\n')
                    identity = await inventory.new(actor, int(parts[2]))
                    job = await inventory.job(identity, actor)
                    if parts[1] == 'phone_new':
                        job['stage'] = 'phone'
                        await inventory.save(job)
                    return await self.job_screen(job)
                job = await inventory.job(parts[2], actor)
                if not job:
                    raise CatalogError('Загрузка не найдена или принадлежит другому администратору.')
                if parts[1] == 'import_cancel':
                    job['stage'] = 'cancelled'
                    await inventory.manager.cleanup(actor)
                    await inventory.save(job)
                    return Screen('Загрузка завершена. Уже добавленные аккаунты остаются в наличии.', [back('admin:upload')])
                if job['stage'] == 'cancelled':
                    raise CatalogError('Загрузка уже завершена.')
                if parts[1] == 'import_upload':
                    active = await inventory.active(actor)
                    if active and active['id'] != job['id']:
                        return await self.job_screen(active, 'Сначала завершите текущую загрузку.\n\n')
                    job['stage'] = 'upload'
                    await inventory.save(job)
                if parts[1] == 'import_run' and job['stage'] != 'done':
                    if len(parts) > 3:
                        if parts[3] not in {'replace', 'duplicates'}:
                            raise CatalogError('Неизвестный режим загрузки.')
                        job['mode'] = parts[3]
                    await inventory.run(job)
                return await self.job_screen(job)
            except (ValueError, IndexError) as exc:
                return Screen(escape(str(exc)) if isinstance(exc, CatalogError) else 'Не удалось выполнить действие. Проверьте настройки и откройте загрузку заново.', [back('admin:upload')])
            except Exception as exc:
                logging.getLogger(__name__).error('Import operation failed: %s', type(exc).__name__)
                return Screen('Операция не завершена. Файлы сохранены в загрузке; проверьте настройки и повторите попытку.', [back('admin:imports')])

    async def message(self, message, admin):
        if not admin:
            return None
        actor = message.from_user.id
        inventory = self.inventory
        async with inventory.lock(actor):
            draft = await self.catalog.draft(actor)
            if draft and draft[0] != 'inventory_proxy':
                return None
            if draft and draft[0] == 'inventory_proxy':
                from .legacy_accounts.proxy_store import save_global_proxy
                from .legacy_accounts.proxy_utils import parse_proxy_input
                text = (message.text or '').strip()
                if text == '/cancel':
                    await self.catalog.clear_draft(actor)
                    return Screen('Изменение прокси отменено.', [back('admin:upload')])
                try:
                    proxy = None if text == '-' else parse_proxy_input(text)
                    target = draft[1]['target']
                    if target == 'global':
                        await asyncio.to_thread(save_global_proxy, proxy)
                    else:
                        def save():
                            with self.catalog.connection() as db:
                                db.execute('UPDATE countries SET proxy_json=?,updated_by=? WHERE id=?', (json.dumps(proxy) if proxy else None, actor, int(target)))
                        await asyncio.to_thread(save)
                except (ValueError, RuntimeError):
                    return Screen('Некорректный прокси. Проверьте формат и отправьте ещё раз.', [back('admin:upload')])
                await self.catalog.clear_draft(actor)
                try:
                    await message.delete()
                except Exception:
                    pass
                return Screen('Прокси сохранён.', [back('admin:upload')])
            job = await inventory.active(actor)
            if not job:
                return None
            text = (message.text or '').strip()
            if text == '/cancel':
                job['stage'] = 'cancelled'
                await inventory.manager.cleanup(actor)
                await inventory.save(job)
                return Screen('Загрузка завершена.', [back('admin:upload')])
            try:
                if job['stage'] == 'upload':
                    if not message.document:
                        return await self.job_screen(job, 'Отправьте .session, .json или .zip.\n\n')
                    content = await message.bot.download(message.document)
                    summary = await inventory.add_file(job, message.document.file_name or 'upload', content.read())
                    return await self.job_screen(job, escape(summary) + '\n\n')
                if job['stage'] == 'phone':
                    import re
                    if not inventory.settings.api_id or not inventory.settings.api_hash:
                        raise CatalogError('Для входа по номеру заполните API_ID и API_HASH в .env и перезапустите бота.')
                    phone = '+' + re.sub(r'\D', '', text)
                    if not 7 <= len(phone) - 1 <= 15:
                        raise CatalogError('Нужен корректный номер с кодом страны.')
                    if await inventory.find_existing(phone=phone) or await inventory.find_existing(phone=phone[1:]):
                        raise CatalogError('Аккаунт уже есть в каталоге. Для замены загрузите отдельную пару session + JSON.')
                    await inventory.manager.send_code(actor, phone)
                    job['stage'] = 'code'
                    await inventory.save(job)
                    return await self.job_screen(job)
                if job['stage'] == 'code':
                    result = await inventory.manager.submit_code(actor, text.replace(' ', ''))
                    if not result['ok']:
                        raise CatalogError('Неверный код. Отправьте его ещё раз.')
                    if result['need_password']:
                        job['stage'] = 'password'
                        await inventory.save(job)
                        return await self.job_screen(job)
                    me = result['me']
                else:
                    me = await inventory.manager.submit_password(actor, text)
                return await self.finish_phone(job, me)
            except CatalogError as exc:
                return await self.job_screen(job, escape(str(exc)) + '\n\n')
            except Exception:
                # Do not return raw transport exceptions containing proxy credentials.
                return Screen('Операция не завершена. Проверьте прокси и API-настройки. Если бот перезапускался во время входа, завершите загрузку и начните заново.',
                              [[button('Вернуться к загрузке', f"admin:import:{job['id']}")], back('admin:upload')])

    async def finish_phone(self, job, me):
        from .legacy_accounts.db import get_db_conn, utcnow, update_product_session_path
        manager = self.inventory.manager
        flow = manager.get(job['actor_id'])
        if await self.inventory.find_existing(phone=me.phone or flow.phone, telegram_id=me.id):
            raise CatalogError('Этот аккаунт уже есть в каталоге. Для замены загрузите session + JSON.')
        async with get_db_conn() as db:
            cursor = await db.execute('''INSERT INTO accounts(department_id,status,session_path,phone,telegram_id,username,
                first_name,twofa_password,created_by,created_at) VALUES(?,'available','pending',?,?,?,?,?,?,?)''',
                (job['department_id'], flow.phone, me.id, me.username or '', me.first_name or '', flow.password_used, job['actor_id'], utcnow()))
            identity = cursor.lastrowid
            await db.commit()
        try:
            path = await manager.finalize_product_session(job['actor_id'], identity)
            await update_product_session_path(identity, str(path))
            result = await manager.verify_account_alive(identity)
            if not result.get('alive'):
                raise CatalogError(result.get('error') or 'Аккаунт не прошёл проверку.')
        except BaseException:
            async with get_db_conn() as db:
                await db.execute("UPDATE accounts SET status='removed' WHERE id=?", (identity,))
                await db.commit()
            raise
        job['stage'] = 'done'
        job['payload']['sessions'] = [{'created_id': identity}]
        job['payload']['last_result'] = dict(success=1, errors=[])
        await self.inventory.save(job)
        return await self.job_screen(job)
