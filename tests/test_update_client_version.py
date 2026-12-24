import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


class UpdateClientVersionTests(unittest.TestCase):
    def test_updates_only_version_and_preserves_backup_and_account_json(self):
        script = Path(__file__).resolve().parents[1] / 'scripts/update_client_version.py'
        spec = importlib.util.spec_from_file_location('update_client_version', script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / 'config.local.json'
            data = {'BOT_TOKEN': 'test-token', 'TG_APP_VERSION': 'old', 'ADMIN_IDS': [1]}
            original = json.dumps(data).encode()
            config.write_bytes(original)
            account = root / 'account.json'
            account.write_text('{"app_version":"original"}')
            backup = module.update_version(config)
            self.assertEqual(backup.read_bytes(), original)
            self.assertEqual(json.loads(config.read_text()), {**data, 'TG_APP_VERSION': '7.4.7'})
            self.assertEqual(account.read_text(), '{"app_version":"original"}')
            self.assertIsNone(module.update_version(config))
