"""Update the configured app-version default; imported account JSON is untouched."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from shopbot.runtime_versions import DEFAULT_APP_VERSION


def update_version(config_path):
    config_path = Path(config_path)
    original = config_path.stat()
    raw = json.loads(config_path.read_text(encoding='utf-8-sig'))
    if not isinstance(raw, dict):
        raise ValueError('Configuration must be an object')
    if raw.get('TG_APP_VERSION') == DEFAULT_APP_VERSION:
        return None
    folder = config_path.parent / 'data/runtime/config_backups'
    folder.mkdir(parents=True, exist_ok=True)
    backup = folder / ('before-app-version-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f') + '.json')
    shutil.copy2(config_path, backup)
    os.chmod(backup, 0o600)
    raw['TG_APP_VERSION'] = DEFAULT_APP_VERSION
    fd, name = tempfile.mkstemp(prefix='.config-update-', suffix='.json', dir=config_path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as output:
            json.dump(raw, output, ensure_ascii=False, indent=2)
            output.write('\n')
        if hasattr(os, 'chown'):
            os.chown(temporary, original.st_uid, original.st_gid)
        os.chmod(temporary, 0o600)
        temporary.replace(config_path)
    finally:
        temporary.unlink(missing_ok=True)
    return backup


if __name__ == '__main__':
    try:
        backup = update_version(ROOT / 'config.local.json')
        print('TG_APP_VERSION=' + DEFAULT_APP_VERSION)
        if backup:
            print('Backup: ' + str(backup))
    except Exception as exc:
        print('Configuration update failed: ' + type(exc).__name__)
        raise SystemExit(1)
