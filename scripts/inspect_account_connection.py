"""Offline connection diagnostics. Never constructs a Telegram client."""
import argparse
from contextlib import closing
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shopbot.account_metadata import normalize_account_metadata, read_session_metadata, deep_merge_account_json
from shopbot.config import load_settings
from shopbot.proxy_store import load_global_proxy
from shopbot.proxy_utils import normalize_proxy_settings


def fingerprint(value):
    return hashlib.sha256(str(value).encode()).hexdigest()[:16]


def inspect_product(product_id):
    settings = load_settings()
    with closing(sqlite3.connect((ROOT / 'data/shop.db').as_uri() + '?mode=ro', uri=True)) as db:
        db.row_factory = sqlite3.Row
        row = db.execute('SELECT session_path FROM products WHERE product_id=?', (product_id,)).fetchone()
        if not row:
            raise ValueError('PRODUCT_NOT_FOUND')
        route = db.execute('''SELECT c.proxy_settings_json FROM products p
            JOIN catalog_countries c ON p.country=c.name AND c.is_active=1
            WHERE p.product_id=?''', (product_id,)).fetchone()
    session = Path(row['session_path'])
    if not session.is_absolute():
        session = ROOT / session
    raw = read_session_metadata(session)
    effective = normalize_account_metadata(raw, session.name, settings=settings)
    source = 'country' if route and route[0] else 'global'
    proxy = normalize_proxy_settings(json.loads(route[0]) if source == 'country' else load_global_proxy())
    if proxy is None:
        source = 'direct'
    fields = ('device', 'sdk', 'app_version', 'lang_code', 'system_lang_code')
    parameters = {key: effective[key] for key in fields}
    parameters.update(api_id=effective['app_id'], api_hash_fingerprint=fingerprint(effective['app_hash']))
    merged = deep_merge_account_json(raw)
    canonical = {'device': 'device_model', 'sdk': 'system_version'}
    defaulted = [key for key in fields if not merged.get(canonical.get(key, key))]
    changed = None
    input_metadata = merged
    original = session.with_name(session.stem + '.original.json')
    if original.exists():
        parsed = json.loads(original.read_text(encoding='utf-8-sig'))
        input_metadata = deep_merge_account_json(parsed)
        original_effective = normalize_account_metadata(parsed, session.name, settings=settings)
        changed = [key for key in (*fields, 'app_id', 'app_hash') if original_effective[key] != effective[key]]
        defaulted = [key for key in fields if not input_metadata.get(canonical.get(key, key))]
    return dict(product_id=product_id, session_exists=session.is_file(),
                telethon_version=version('Telethon'),
                metadata_present=session.with_suffix('.json').is_file(),
                fields_using_config_defaults=defaulted,
                api_source='json' if merged.get('api_id') and merged.get('api_hash') else 'shop_config',
                input_api_source='json' if input_metadata.get('api_id') and input_metadata.get('api_hash') else 'shop_config',
                connection_parameters=parameters, changed_since_original=changed,
                route=dict(source=source, type=proxy['type'] if proxy else None,
                           endpoint_fingerprint=fingerprint(proxy['host']) if proxy else None,
                           port=proxy['port'] if proxy else None,
                           credentials_present=bool(proxy and (proxy.get('username') or proxy.get('secret'))),
                           required=settings.require_proxy_for_login,
                           blocked=proxy is None and settings.require_proxy_for_login))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('product_id', type=int)
    args = parser.parse_args()
    try:
        print(json.dumps(inspect_product(args.product_id), ensure_ascii=False, indent=2))
    except Exception as exc:
        # Do not print exception messages: malformed JSON may contain credentials.
        print(json.dumps({'diagnostic_error': type(exc).__name__}))
        raise SystemExit(1)
