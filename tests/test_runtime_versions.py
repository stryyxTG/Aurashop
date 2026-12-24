import unittest
from unittest.mock import patch

import telethon
from telethon.tl import alltlobjects

from shopbot import runtime_versions
from shopbot.account_metadata import normalize_account_metadata
from shopbot.config import Settings


class RuntimeVersionTests(unittest.TestCase):
    def test_actual_installed_schema_is_layer_233(self):
        runtime_versions.validate_telegram_runtime()
        self.assertEqual(telethon.__version__, '1.46.0')
        self.assertEqual(alltlobjects.LAYER, 233)

    def test_wrong_layer_is_rejected_without_patching_it(self):
        with patch.object(alltlobjects, 'LAYER', 232):
            with self.assertRaises(RuntimeError):
                runtime_versions.validate_telegram_runtime()
            self.assertEqual(alltlobjects.LAYER, 232)

    def test_explicit_imported_version_is_preserved(self):
        settings = Settings(bot_token='test', admin_ids={1}, api_id=1, api_hash='test')
        self.assertEqual(settings.app_version, '7.4.7')
        self.assertEqual(normalize_account_metadata({}, 'a.session', settings=settings)['app_version'], '7.4.7')
        self.assertEqual(normalize_account_metadata({'app_version':'original'}, 'a.session', settings=settings)['app_version'], 'original')
