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


def load_settings() -> Settings:
    load_dotenv()
    return Settings(
        name=os.getenv('SHOP_NAME', 'Aura Shop').strip() or 'Aura Shop',
        token=os.getenv('BOT_TOKEN', '').strip(),
        admins=frozenset(int(value) for value in os.getenv('ADMIN_IDS', '').replace(',', ' ').split()),
        support_url=os.getenv('SUPPORT_URL', '').strip(),
        preview_port=int(os.getenv('PREVIEW_PORT', '8088')),
        database_path=(Path(__file__).resolve().parents[1] / os.getenv('DATABASE_PATH', 'data/shop.sqlite3')).resolve(),
    )
