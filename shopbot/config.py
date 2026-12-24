from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    name: str
    token: str
    admins: frozenset[int]
    support_url: str
    preview_port: int
    database_path: Path
    api_id: int = 0
    api_hash: str = ''
    require_proxy_for_login: bool = False
    account_check_concurrency: int = 3
    account_check_timeout: int = 90
    account_check_queue_timeout: int = 10
    account_check_max_age: int = 300
    telegram_connection_parallel: int = 20
    device_model: str = 'Samsung Galaxy S24 Ultra'
    system_version: str = 'Android 14'
    app_version: str = '7.4.7'
    lang_code: str = 'ru'
    system_lang_code: str = 'ru-RU'


def load_settings() -> Settings:
    load_dotenv()
    return Settings(
        name=os.getenv('SHOP_NAME', 'Aura Shop').strip() or 'Aura Shop',
        token=os.getenv('BOT_TOKEN', '').strip(),
        admins=frozenset(int(value) for value in os.getenv('ADMIN_IDS', '').replace(',', ' ').split()),
        support_url=os.getenv('SUPPORT_URL', '').strip(),
        preview_port=int(os.getenv('PREVIEW_PORT', '8088')),
        database_path=(Path(__file__).resolve().parents[1] / os.getenv('DATABASE_PATH', 'data/shop.sqlite3')).resolve(),
        api_id=int(os.getenv('API_ID') or '0'),
        api_hash=os.getenv('API_HASH', '').strip(),
        require_proxy_for_login=os.getenv('REQUIRE_PROXY_FOR_LOGIN', 'false').lower() in {'1', 'true', 'yes'},
        account_check_concurrency=max(1, int(os.getenv('ACCOUNT_CHECK_CONCURRENCY', '3'))),
        account_check_timeout=max(1, int(os.getenv('ACCOUNT_CHECK_TIMEOUT', '90'))),
        account_check_queue_timeout=max(1, int(os.getenv('ACCOUNT_CHECK_QUEUE_TIMEOUT', '10'))),
        account_check_max_age=max(0, int(os.getenv('ACCOUNT_CHECK_MAX_AGE', '300'))),
        telegram_connection_parallel=max(1, int(os.getenv('TELEGRAM_CONNECTION_PARALLEL', '20'))),
        device_model=os.getenv('TG_DEVICE_MODEL', 'Samsung Galaxy S24 Ultra'),
        system_version=os.getenv('TG_SYSTEM_VERSION', 'Android 14'),
        app_version=os.getenv('TG_APP_VERSION', '7.4.7'),
        lang_code=os.getenv('TG_LANG_CODE', 'ru'),
        system_lang_code=os.getenv('TG_SYSTEM_LANG_CODE', 'ru-RU'),
    )
