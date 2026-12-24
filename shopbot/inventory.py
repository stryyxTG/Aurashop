"""Persistence adapter around the original account upload engine."""
import asyncio
import json
from pathlib import Path
from uuid import uuid4

from .catalog import CatalogError


class Inventory:
    def __init__(self, catalog, settings):
        from .legacy_accounts import db, paths, proxy_store, upload_helpers
        from .legacy_accounts.session_flow import ShopSessionManager
        from .legacy_accounts.runtime_versions import validate_telegram_runtime
        validate_telegram_runtime()
        self.catalog = catalog
        self.settings = settings
        db.DB_PATH = catalog.path
        paths.DATA_DIR = catalog.path.parent
        paths.RUNTIME_DIR = paths.DATA_DIR / 'runtime'
        paths.SESSIONS_DIR = paths.DATA_DIR / 'sessions'
        proxy_store.PROXY_PATH = paths.DATA_DIR / 'global_proxy.json'
        upload_helpers.SESSIONS_DIR = paths.SESSIONS_DIR
        upload_helpers.settings = settings
        self.manager = ShopSessionManager(settings)
        self.locks = {}

    def lock(self, actor):
        return self.locks.setdefault(actor, asyncio.Lock())

    async def new(self, actor, department):
        if not await self.catalog.department(department, False):
            raise CatalogError('Отдел не найден.')
        identity = uuid4().hex[:16]
        def save():
            with self.catalog.connection() as db:
                db.execute('INSERT INTO account_imports(id,actor_id,department_id) VALUES(?,?,?)',
                           (identity, actor, department))
        await asyncio.to_thread(save)
        return identity

    async def job(self, identity, actor):
        def read():
            with self.catalog.connection() as db:
                row = db.execute('SELECT * FROM account_imports WHERE id=? AND actor_id=?', (identity, actor)).fetchone()
                if row:
                    result = dict(row)
                    result['payload'] = json.loads(result['payload'])
                    return result
        return await asyncio.to_thread(read)

    async def jobs(self, actor):
        def read():
            with self.catalog.connection() as db:
                return [dict(row) for row in db.execute("SELECT * FROM account_imports WHERE actor_id=? AND stage NOT IN ('done','cancelled') ORDER BY updated_at DESC,id DESC", (actor,))]
        return await asyncio.to_thread(read)

    async def save(self, job):
        def write():
            with self.catalog.connection() as db:
                db.execute('UPDATE account_imports SET payload=?,stage=?,mode=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND actor_id=?',
                           (json.dumps(job['payload'], ensure_ascii=False), job['stage'], job['mode'], job['id'], job['actor_id']))
        await asyncio.to_thread(write)

    async def active(self, actor):
        for row in await self.jobs(actor):
            if row['stage'] in {'upload', 'phone', 'code', 'password'}:
                return await self.job(row['id'], actor)

    async def add_file(self, job, name, content):
        from .legacy_accounts import upload_helpers as upload
        payload = job['payload']
        suffix = Path(name).suffix.lower()
        if suffix == '.session':
            _, summary = await asyncio.to_thread(upload.store_uploaded_session, payload, name, content, 'bulk')
        elif suffix == '.json':
            summary = 'JSON принят: ' + await asyncio.to_thread(upload.store_uploaded_metadata, payload, name, content)
        elif suffix == '.zip':
            sessions, metadata, errors = await asyncio.to_thread(upload.process_uploaded_account_archive, payload, name, content)
            payload.setdefault('errors', []).extend(errors)
            summary = f'ZIP обработан: session {sessions}, json {metadata}.'
        else:
            raise CatalogError('Отправьте .session, .json или .zip.')
        await self.save(job)
        return summary

    async def find_existing(self, path='', phone='', telegram_id=None):
        # Original identity rules: path OR phone OR Telegram ID, across statuses.
        from .legacy_accounts.db import get_db_conn
        conditions, args = [], []
        for field, value in [('session_path', path), ('phone', phone), ('telegram_id', telegram_id)]:
            if value:
                conditions.append(field + '=?')
                args.append(value)
        if not conditions:
            return None
        async with get_db_conn() as db:
            async with db.execute("SELECT * FROM products WHERE status!='removed' AND (" + ' OR '.join(conditions) + ') ORDER BY product_id DESC LIMIT 1', args) as cursor:
                row = await cursor.fetchone()
                return dict(row) if row else None

    async def accept(self, job, item, result):
        from .legacy_accounts.db import get_db_conn, utcnow
        from .legacy_accounts.inventory_replacement import retire_matching_stock
        from .legacy_accounts.upload_helpers import save_account_metadata
        key = job['id'] + ':' + item['path']
        metadata = await asyncio.to_thread(save_account_metadata, item['path'], item.get('metadata') or {}, item.get('original_json') or '')
        phone = result.get('phone') or metadata.get('phone') or ''
        telegram_id = result.get('user_id') or metadata.get('telegram_id')
        async with get_db_conn() as db:
            await db.execute('BEGIN IMMEDIATE')
            async with db.execute('SELECT id FROM accounts WHERE import_item_key=?', (key,)) as cursor:
                row = await cursor.fetchone()
                if row:
                    return row[0]
            if job['mode'] == 'replace':
                await retire_matching_stock(db, phone=phone, telegram_id=telegram_id, session_path=item['path'])
            elif job['mode'] != 'duplicates':
                async with db.execute('SELECT id FROM accounts WHERE status!=\'removed\' AND (session_path=? OR (? != \'\' AND phone=?) OR (? IS NOT NULL AND telegram_id=?)) LIMIT 1',
                                      (item['path'], phone, phone, telegram_id, telegram_id)) as cursor:
                    if await cursor.fetchone():
                        raise CatalogError('Аккаунт уже есть в каталоге; выберите замену или загрузку повтора.')
            cursor = await db.execute('''INSERT INTO accounts(department_id,status,session_path,phone,telegram_id,
                username,first_name,twofa_password,created_by,created_at,import_item_key)
                VALUES(?,'available',?,?,?,?,?,?,?,?,?)''',
                (job['department_id'], item['path'], phone, telegram_id,
                 result.get('username') or metadata.get('username') or '',
                 result.get('first_name') or metadata.get('first_name') or '', metadata.get('twoFA') or '',
                 job['actor_id'], utcnow(), key))
            identity = cursor.lastrowid
            await db.execute("INSERT INTO account_checks(product_id,state,checked_at,last_authorized_at) VALUES(?,'authorized',?,?)",
                             (identity, result['checked_at'], result['checked_at']))
            await db.commit()
            return identity

    async def run(self, job):
        from .legacy_accounts.session_access import session_lock
        from .legacy_accounts.upload_helpers import attach_upload_metadata, discard_session_files
        payload = job['payload']
        # Recover the commit-to-draft gap after an interrupted import.
        def committed():
            with self.catalog.connection() as db:
                return {row['import_item_key']: row['id'] for row in db.execute('SELECT id,import_item_key FROM accounts WHERE import_item_key LIKE ?', (job['id'] + ':%',))}
        existing_items = await asyncio.to_thread(committed)
        for item in payload.get('sessions', []):
            identity = existing_items.get(job['id'] + ':' + item['path'])
            if identity:
                item['created_id'] = identity
        await asyncio.to_thread(attach_upload_metadata, payload)
        items = [item for item in payload.get('sessions', []) if not item.get('created_id') and not item.get('dead')]
        if not items:
            if payload.get('sessions'):
                payload['last_result'] = dict(success=0, errors=[], duplicates=False, retry=False)
                job['stage'] = 'done'
                await self.save(job)
                return payload['last_result']
            raise CatalogError('Загрузите хотя бы одну сессию.')
        if any(not item.get('metadata') and not Path(item['path']).with_suffix('.json').is_file() for item in items):
            raise CatalogError('Не для всех сессий найден JSON. Добавьте соответствующие JSON и нажмите «Готово».')
        department = await self.catalog.department(job['department_id'], False)
        country = await self.catalog.country(department['country_id'], False)
        proxy = json.loads(country['proxy_json']) if country['proxy_json'] else None
        # Same two levels of concurrency as finish_admin_add_products in the original bot.
        validation_slots = asyncio.Semaphore(self.settings.account_check_concurrency)
        async def validate(item):
            async with validation_slots:
                return await self.manager.verify_session_file_alive(item['path'], item.get('metadata') or None, proxy)
        job['stage'] = 'checking'
        await self.save(job)
        try:
            results = await asyncio.gather(*(validate(item) for item in items))
            errors = list(payload.pop('errors', []))
            seen, success, duplicates, retry = set(), 0, False, False
            for index, (item, result) in enumerate(zip(items, results), 1):
                if not result.get('alive'):
                    item['dead'] = bool(result.get('dead'))
                    if item['dead']:
                        await asyncio.to_thread(discard_session_files, item['path'])
                    retry |= not item['dead']
                    errors.append(f"{item['original_name']}: {result.get('error') or 'Проверка не завершена.'}")
                    continue
                keys = ([('telegram_id', result['user_id'])] if result.get('user_id') else [])
                keys += [('phone', result['phone'])] if result.get('phone') else []
                if any(key in seen for key in keys) and job['mode'] != 'duplicates':
                    duplicates = True
                    errors.append(f'Сессия #{index}: дубль в этой пачке.')
                    continue
                existing = await self.find_existing(item['path'], result.get('phone') or '', result.get('user_id'))
                if existing and job['mode'] == 'normal':
                    duplicates = True
                    errors.append(f"Сессия #{index}: уже есть товар #{existing['product_id']} ({existing['phone']})")
                    continue
                try:
                    async with session_lock(item['path']):
                        item['created_id'] = await self.accept(job, item, result)
                    seen.update(keys)
                    success += 1
                    await self.save(job)
                except ValueError as exc:
                    errors.append(f"{item['original_name']}: {exc}")
                    duplicates = True
            payload['last_result'] = dict(success=success, errors=errors, duplicates=duplicates, retry=retry)
            job['stage'] = 'result' if duplicates or retry else 'done'
            await self.save(job)
            return payload['last_result']
        finally:
            if job['stage'] == 'checking':
                job['stage'] = 'result'
                await self.save(job)

    async def recover(self):
        def recover():
            with self.catalog.connection() as db:
                db.execute("UPDATE account_imports SET stage='result' WHERE stage='checking'")
        await asyncio.to_thread(recover)

    async def stock(self, department):
        def read():
            with self.catalog.connection() as db:
                return [dict(row) for row in db.execute("SELECT id,phone,status FROM accounts WHERE department_id=? AND status!='removed' ORDER BY id DESC LIMIT 30", (department,))]
        return await asyncio.to_thread(read)

    async def close(self):
        for actor in list(self.manager.active):
            await self.manager.cleanup(actor)
