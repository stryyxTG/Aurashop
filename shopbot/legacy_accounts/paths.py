"""Filesystem adapter for the copied engine; no reference-project paths."""
from pathlib import Path
from ..config import load_settings

DATA_DIR = load_settings().database_path.parent
RUNTIME_DIR = DATA_DIR / 'runtime'
SESSIONS_DIR = DATA_DIR / 'sessions'


def temp_session_base_path(admin_id, login_id):
    folder = RUNTIME_DIR / 'users' / str(admin_id) / 'sessions'
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f'temp_session_{admin_id}_{login_id}'


def product_session_base_path(product_id):
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    return SESSIONS_DIR / f'product_{product_id}'
