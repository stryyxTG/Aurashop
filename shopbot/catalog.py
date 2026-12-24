"""Persistent catalog and admin drafts. SQLite access runs outside the event loop."""
import asyncio
from contextlib import contextmanager
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path
import sqlite3


class CatalogError(ValueError):
    pass


def title(value):
    value = ' '.join(value.split())
    if not 2 <= len(value) <= 80:
        raise CatalogError('Название должно содержать от 2 до 80 символов.')
    return value


def price(value):
    try:
        amount = Decimal(str(value).strip().replace(',', '.'))
        if not amount.is_finite() or amount <= 0 or amount > 1_000_000:
            raise InvalidOperation
        with localcontext() as context:
            context.prec = max(28, len(amount.as_tuple().digits))
            normalized = amount.normalize()
            if normalized.as_tuple().exponent < -8:
                raise InvalidOperation
    except (InvalidOperation, ValueError):
        raise CatalogError('Введите цену больше нуля: например, 1.5 или 0,014. До 8 знаков после запятой.') from None
    return format(normalized, 'f')


class Catalog:
    def __init__(self, path):
        self.path = Path(path)

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        try:
            with db:
                yield db
        finally:
            db.close()

    async def initialize(self):
        def initialize():
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.connection() as db:
                db.execute('PRAGMA journal_mode=WAL')
                version = db.execute('PRAGMA user_version').fetchone()[0]
                if version > 2:
                    raise RuntimeError('База создана более новой версией приложения.')
                if version == 0:
                    db.executescript('''
                        BEGIN IMMEDIATE;
                        CREATE TABLE countries (
                            id INTEGER PRIMARY KEY, name TEXT NOT NULL, name_key TEXT NOT NULL UNIQUE,
                            visible INTEGER NOT NULL DEFAULT 1 CHECK(visible IN (0,1)),
                            created_by INTEGER NOT NULL, updated_by INTEGER NOT NULL,
                            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                        );
                        CREATE TABLE departments (
                            id INTEGER PRIMARY KEY, country_id INTEGER NOT NULL REFERENCES countries(id),
                            name TEXT NOT NULL, name_key TEXT NOT NULL, price TEXT NOT NULL,
                            description TEXT NOT NULL DEFAULT '',
                            visible INTEGER NOT NULL DEFAULT 1 CHECK(visible IN (0,1)),
                            created_by INTEGER NOT NULL, updated_by INTEGER NOT NULL,
                            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                            UNIQUE(country_id,name_key)
                        );
                        CREATE TABLE accounts (
                            id INTEGER PRIMARY KEY, department_id INTEGER NOT NULL REFERENCES departments(id),
                            status TEXT NOT NULL CHECK(status IN ('available','reserved','sold','removed'))
                        );
                        CREATE INDEX idx_accounts_department_status ON accounts(department_id,status);
                        CREATE TABLE admin_drafts (
                            actor_id INTEGER PRIMARY KEY, kind TEXT NOT NULL, payload TEXT NOT NULL,
                            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                        );
                        PRAGMA user_version=1;
                        COMMIT;
                    ''')
                    version = 1
                if version == 1:
                    db.executescript('''
                        BEGIN IMMEDIATE;
                        ALTER TABLE countries ADD COLUMN proxy_json TEXT;
                        ALTER TABLE accounts ADD COLUMN session_path TEXT NOT NULL DEFAULT '';
                        ALTER TABLE accounts ADD COLUMN phone TEXT NOT NULL DEFAULT '';
                        ALTER TABLE accounts ADD COLUMN telegram_id INTEGER;
                        ALTER TABLE accounts ADD COLUMN username TEXT NOT NULL DEFAULT '';
                        ALTER TABLE accounts ADD COLUMN first_name TEXT NOT NULL DEFAULT '';
                        ALTER TABLE accounts ADD COLUMN twofa_password TEXT NOT NULL DEFAULT '';
                        ALTER TABLE accounts ADD COLUMN created_by INTEGER;
                        ALTER TABLE accounts ADD COLUMN created_at TEXT;
                        ALTER TABLE accounts ADD COLUMN sold_to INTEGER;
                        ALTER TABLE accounts ADD COLUMN sold_at TEXT;
                        ALTER TABLE accounts ADD COLUMN import_item_key TEXT;
                        CREATE UNIQUE INDEX idx_accounts_import_item ON accounts(import_item_key);
                        CREATE INDEX idx_accounts_identity ON accounts(telegram_id,phone);
                        CREATE TABLE account_imports (
                            id TEXT PRIMARY KEY, actor_id INTEGER NOT NULL,
                            department_id INTEGER NOT NULL REFERENCES departments(id),
                            stage TEXT NOT NULL DEFAULT 'upload', payload TEXT NOT NULL DEFAULT '{}',
                            mode TEXT NOT NULL DEFAULT 'normal', updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                        );
                        CREATE TABLE account_checks (
                            product_id INTEGER PRIMARY KEY REFERENCES accounts(id), state TEXT NOT NULL DEFAULT 'unchecked',
                            checked_at TEXT, last_authorized_at TEXT, next_check_at TEXT, error_code TEXT,
                            version INTEGER NOT NULL DEFAULT 0, lease_owner TEXT, lease_until TEXT
                        );
                        CREATE TABLE session_check_backoff (
                            authorization_id TEXT PRIMARY KEY, next_check_at TEXT NOT NULL, error_code TEXT
                        );
                        CREATE TABLE session_handoffs (authorization_id TEXT PRIMARY KEY, transferred_at TEXT NOT NULL);
                        CREATE TABLE account_purchases (
                            product_id INTEGER NOT NULL REFERENCES accounts(id),
                            session_downloaded_at TEXT, tdata_downloaded_at TEXT
                        );
                        CREATE TABLE cart_items (product_id INTEGER NOT NULL REFERENCES accounts(id));
                        CREATE TRIGGER invalidate_account_check AFTER UPDATE OF status, session_path ON accounts
                        WHEN NEW.status != OLD.status OR NEW.session_path != OLD.session_path BEGIN
                            UPDATE account_checks SET version=version+1,
                                state=CASE WHEN NEW.status='available' THEN 'unknown' ELSE state END,
                                lease_owner=NULL, lease_until=NULL, next_check_at=NULL WHERE product_id=NEW.id;
                        END;
                        PRAGMA user_version=2;
                        COMMIT;
                    ''')
        await asyncio.to_thread(initialize)

    async def countries(self, public=True):
        def read():
            with self.connection() as db:
                return [dict(row) for row in db.execute('''
                    SELECT c.*, (SELECT COUNT(*) FROM departments d JOIN accounts a ON a.department_id=d.id
                                 WHERE d.country_id=c.id AND d.visible=1 AND a.status='available') AS stock
                    FROM countries c WHERE (?=0 OR c.visible=1) ORDER BY c.name_key,c.id
                ''', (int(public),))]
        return await asyncio.to_thread(read)

    async def country(self, country_id, public=True):
        return next((row for row in await self.countries(public) if row['id'] == country_id), None)

    async def departments(self, country_id, public=True):
        def read():
            with self.connection() as db:
                return [dict(row) for row in db.execute('''
                    SELECT d.*, c.name AS country_name,
                           (SELECT COUNT(*) FROM accounts a WHERE a.department_id=d.id AND a.status='available') AS stock
                    FROM departments d JOIN countries c ON c.id=d.country_id
                    WHERE d.country_id=? AND (?=0 OR (d.visible=1 AND c.visible=1)) ORDER BY d.name_key,d.id
                ''', (country_id, int(public)))]
        return await asyncio.to_thread(read)

    async def department(self, department_id, public=True):
        def read():
            with self.connection() as db:
                row = db.execute('''SELECT d.*, c.name AS country_name,
                    (SELECT COUNT(*) FROM accounts a WHERE a.department_id=d.id AND a.status='available') AS stock
                    FROM departments d JOIN countries c ON c.id=d.country_id
                    WHERE d.id=? AND (?=0 OR (d.visible=1 AND c.visible=1))''', (department_id, int(public))).fetchone()
                return dict(row) if row else None
        return await asyncio.to_thread(read)

    async def create_country(self, name, actor):
        name = title(name)
        def save():
            with self.connection() as db:
                try:
                    return db.execute('INSERT INTO countries(name,name_key,created_by,updated_by) VALUES(?,?,?,?)',
                                      (name, name.casefold(), actor, actor)).lastrowid
                except sqlite3.IntegrityError:
                    raise CatalogError('Страна с таким названием уже существует, в том числе среди скрытых.') from None
        return await asyncio.to_thread(save)

    async def create_department(self, country_id, name, amount, description, actor):
        name, amount = title(name), price(amount)
        def save():
            with self.connection() as db:
                if not db.execute('SELECT 1 FROM countries WHERE id=?', (country_id,)).fetchone():
                    raise CatalogError('Страна не найдена.')
                try:
                    return db.execute('''INSERT INTO departments(country_id,name,name_key,price,description,created_by,updated_by)
                        VALUES(?,?,?,?,?,?,?)''', (country_id, name, name.casefold(), amount, description, actor, actor)).lastrowid
                except sqlite3.IntegrityError:
                    raise CatalogError('В этой стране уже есть отдел с таким названием, в том числе среди скрытых.') from None
        return await asyncio.to_thread(save)

    async def update(self, entity, identity, field, value, actor):
        if entity not in {'country', 'department'}:
            raise CatalogError('Раздел не найден.')
        allowed = {'name', 'visible'} if entity == 'country' else {'name', 'visible', 'price', 'description'}
        if field not in allowed:
            raise CatalogError('Поле не найдено.')
        if field == 'name':
            value = title(value)
        if field == 'price':
            value = price(value)
        if field == 'visible' and value not in (0, 1):
            raise CatalogError('Неверный статус.')
        table = 'countries' if entity == 'country' else 'departments'
        def save():
            with self.connection() as db:
                columns = f'{field}=?, updated_by=?, updated_at=CURRENT_TIMESTAMP'
                values = [value, actor]
                if field == 'name':
                    columns += ', name_key=?'
                    values.append(value.casefold())
                try:
                    result = db.execute(f'UPDATE {table} SET {columns} WHERE id=?', (*values, identity))
                except sqlite3.IntegrityError:
                    raise CatalogError('Такое название уже используется.') from None
                if not result.rowcount:
                    raise CatalogError('Раздел больше не существует.')
        await asyncio.to_thread(save)

    async def draft(self, actor):
        import json
        def read():
            with self.connection() as db:
                row = db.execute('SELECT kind,payload FROM admin_drafts WHERE actor_id=?', (actor,)).fetchone()
                return (row['kind'], json.loads(row['payload'])) if row else None
        return await asyncio.to_thread(read)

    async def set_draft(self, actor, kind, payload):
        import json
        def save():
            with self.connection() as db:
                db.execute('''INSERT INTO admin_drafts(actor_id,kind,payload) VALUES(?,?,?)
                    ON CONFLICT(actor_id) DO UPDATE SET kind=excluded.kind,payload=excluded.payload,updated_at=CURRENT_TIMESTAMP''',
                           (actor, kind, json.dumps(payload, ensure_ascii=False)))
        await asyncio.to_thread(save)

    async def clear_draft(self, actor):
        def clear():
            with self.connection() as db:
                db.execute('DELETE FROM admin_drafts WHERE actor_id=?', (actor,))
        await asyncio.to_thread(clear)
