from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from telethon.errors import FloodWaitError

from shopbot.config import Settings
from shopbot.session_flow import ShopSessionManager


class ProbeRetryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.manager = ShopSessionManager(Settings(bot_token='test', admin_ids={1}, api_id=1, api_hash='test'))
        self.clients = [SimpleNamespace(disconnect=AsyncMock(), session=SimpleNamespace(close=Mock())) for _ in range(3)]

    async def test_third_attempt_uses_new_client_after_previous_client_is_closed(self):
        async def connect(client, **_):
            index = self.clients.index(client)
            if index:
                self.clients[index - 1].disconnect.assert_awaited_once()
                self.clients[index - 1].session.close.assert_called_once()
            if index < 2:
                raise ConnectionError('synthetic failure')

        proxy, metadata = {'route': 'unchanged'}, {'profile': 'unchanged'}
        with patch.object(self.manager, '_build_client', side_effect=self.clients) as build, \
             patch.object(self.manager, '_connect_with_backoff', AsyncMock(side_effect=connect)), \
             patch('shopbot.session_flow.asyncio.sleep', AsyncMock()) as pause:
            client = await self.manager._connect_probe_client(Path('test.session'), proxy, metadata)
        self.assertIs(client, self.clients[2])
        self.assertEqual(build.call_count, 3)
        for call in build.call_args_list:
            self.assertEqual(call.args, (Path('test.session'), proxy, metadata))
            self.assertEqual(call.kwargs, {'read_only': True})
        self.assertEqual(pause.await_count, 2)

    async def test_stops_after_three_failures_and_closes_every_client(self):
        with patch.object(self.manager, '_build_client', side_effect=self.clients) as build, \
             patch.object(self.manager, '_connect_with_backoff', AsyncMock(side_effect=ConnectionError('test'))), \
             patch('shopbot.session_flow.asyncio.sleep', AsyncMock()):
            with self.assertRaises(ConnectionError):
                await self.manager._connect_probe_client(Path('test.session'), None, {})
        self.assertEqual(build.call_count, 3)
        for client in self.clients:
            client.disconnect.assert_awaited_once()
            client.session.close.assert_called_once()

    async def test_flood_wait_does_not_trigger_connection_retries(self):
        with patch.object(self.manager, '_build_client', return_value=self.clients[0]) as build, \
             patch.object(self.manager, '_connect_with_backoff', AsyncMock(side_effect=FloodWaitError(None, 30))), \
             patch('shopbot.session_flow.asyncio.sleep', AsyncMock()) as pause:
            with self.assertRaises(FloodWaitError):
                await self.manager._connect_probe_client(Path('test.session'), None, {})
        build.assert_called_once()
        pause.assert_not_awaited()
