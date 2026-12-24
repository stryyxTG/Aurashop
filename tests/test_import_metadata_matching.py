import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch
import zipfile
from telethon.sessions import SQLiteSession

from shopbot import app
from shopbot.account_archive import read_account_archive
from shopbot.config import Settings
from shopbot.session_flow import ShopSessionManager


class ImportMetadataMatchingTests(unittest.IsolatedAsyncioTestCase):
    async def test_finish_upload_waits_for_json_before_country_and_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / 'source.session')
            data = {'bulk_sessions': [path], 'upload_sessions': [{'path': path, 'metadata': None}]}
            state = SimpleNamespace(get_data=AsyncMock(return_value=data), update_data=AsyncMock())
            query = SimpleNamespace(from_user=SimpleNamespace(id=1), answer=AsyncMock(),
                                    message=SimpleNamespace(answer=AsyncMock()))
            with patch.object(app, 'ensure_known_user', AsyncMock()), \
                 patch.object(app, 'is_admin', return_value=True), \
                 patch.object(app, 'prompt_admin_add_country', AsyncMock()) as country:
                await app.bulk_sessions_done(query, state)
            country.assert_not_awaited()
            state.update_data.assert_not_awaited()
            self.assertIn('Не сопоставлен JSON', query.message.answer.call_args.args[0])

    async def test_uppercase_session_extension_is_normalized_before_telethon(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(app, 'SESSIONS_DIR', Path(tmp)):
            upload = {}
            app.store_uploaded_session(upload, 'source.SESSION', b'session')
            self.assertTrue(upload['sessions'][0]['path'].endswith('.session'))
            self.assertEqual(upload['sessions'][0]['original_name'], 'source.SESSION')

    async def test_dotted_session_base_reads_the_matching_sidecar(self):
        manager = ShopSessionManager(Settings(bot_token='test', admin_ids={1}, api_id=1, api_hash='test'))
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / 'source.account'
            session = SQLiteSession(str(base) + '.session')
            session.close()
            Path(str(base) + '.json').write_text(json.dumps({'app_id': 5, 'app_hash': 'saved', 'device': 'Saved'}))
            factory = Mock()
            manager._build_client(base, None, client_factory=factory)
            self.assertEqual(factory.call_args.kwargs['api_id'], 5)
            self.assertEqual(factory.call_args.kwargs['device_model'], 'Saved')

    async def test_session_filename_pairs_multiple_unrelated_json_names(self):
        content = io.BytesIO()
        with zipfile.ZipFile(content, 'w') as archive:
            archive.writestr('first.session', b'first')
            archive.writestr('second.session', b'second')
            archive.writestr('meta_a.json', json.dumps({'session_filename': 'second.session'}))
            archive.writestr('meta_b.json', json.dumps({'session_filename': 'first.session'}))
        pairs, _, errors = read_account_archive(content.getvalue())
        self.assertEqual(errors, [])
        self.assertEqual([p[2][0] for p in pairs], ['meta_b.json', 'meta_a.json'])

    async def test_one_unrelated_json_is_not_guessed(self):
        content = io.BytesIO()
        with zipfile.ZipFile(content, 'w') as archive:
            archive.writestr('first.session', b'first')
            archive.writestr('other.json', '{}')
        pairs, _, errors = read_account_archive(content.getvalue())
        self.assertIsNone(pairs[0][2])
        self.assertEqual(len(errors), 1)

    async def test_individual_upload_keeps_declared_session_filename(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(app, 'SESSIONS_DIR', Path(tmp)):
            upload = {}
            app.store_uploaded_session(upload, 'source.session', b'session')
            app.store_uploaded_metadata(upload, 'unrelated.json', json.dumps({
                'session_filename': 'source.session', 'app_id': 5, 'app_hash': 'test',
                'device': 'Saved device', 'SDK': 'Saved OS'}).encode())
            self.assertEqual(upload['sessions'][0]['metadata']['sdk'], 'Saved OS')
            self.assertEqual(upload['pending_metadata'], [])

    async def test_individual_unrelated_metadata_does_not_attach(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(app, 'SESSIONS_DIR', Path(tmp)):
            upload = {}
            app.store_uploaded_session(upload, 'first.session', b'session')
            app.store_uploaded_metadata(upload, 'other.json', b'{}')
            self.assertIsNone(upload['sessions'][0]['metadata'])
            self.assertEqual(len(upload['pending_metadata']), 1)

    async def test_import_without_json_never_reaches_checker(self):
        manager = ShopSessionManager(Settings(bot_token='test', admin_ids={1}, api_id=1, api_hash='test'))
        with tempfile.TemporaryDirectory() as tmp, patch.object(manager.checker, 'check_file', AsyncMock()) as check:
            path = Path(tmp) / 'source.session'
            path.write_bytes(b'session')
            result = await manager.verify_session_file_alive(path)
            self.assertEqual(result['error_code'], 'MISSING_METADATA')
            check.assert_not_awaited()
            factory = Mock()
            with self.assertRaises(ValueError):
                manager._build_client(path, None, client_factory=factory)
            factory.assert_not_called()
