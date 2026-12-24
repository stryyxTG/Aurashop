"""Small, offline preflight and application entry point."""
import argparse
from pathlib import Path
import sqlite3

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]


def check():
    from .config import load_settings
    from .runtime_versions import validate_telegram_runtime
    from .paths import DB_PATH
    settings = load_settings()
    validate_telegram_runtime()
    if DB_PATH.exists():
        with sqlite3.connect(DB_PATH.resolve().as_uri() + '?mode=ro', uri=True) as db:
            names = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if 'accounts' in names and 'products' not in names:
            raise RuntimeError('SHOP_DATABASE_PATH указывает на базу макета. Укажите базу старого бота data/shop.db. Базы автоматически не объединяются.')
    return settings


def main(argv=None):
    load_dotenv(ROOT / '.env')
    parser = argparse.ArgumentParser(description='Aura Shop')
    parser.add_argument('command', nargs='?', choices=['run', 'check'], default='run')
    command = parser.parse_args(argv).command
    try:
        check()
    except (RuntimeError, ValueError) as exc:
        raise SystemExit(str(exc)) from None
    if command == 'check':
        print('Настройки и версия Telethon проверены. Сетевые подключения не выполнялись.')
        return
    from .app import main as run
    run()
