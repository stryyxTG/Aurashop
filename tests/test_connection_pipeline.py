import asyncio
import json
import logging
import tempfile
from collections import defaultdict
from contextlib import closing
from pathlib import Path
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, Mock, patch
from types import SimpleNamespace

from telethon.sessions import MemorySession
from telethon.network.connection import ConnectionTcpFull, ConnectionTcpAbridged
from telethon.network.connection.tcpmtproxy import ConnectionTcpMTProxyIntermediate

from shopbot.config import Settings
from shopbot.account_metadata import normalize_account_metadata, read_session_metadata
from shopbot import proxy_utils as proxy
from shopbot.session_flow import ShopSessionManager
from shopbot.session_access import close_session_client
from telethon.sessions import SQLiteSession
from telethon.crypto import AuthKey


def settings(**kwargs):
    return Settings(bot_token="test", admin_ids={1}, api_id=123, api_hash="default-hash", **kwargs)


class MetadataTests(TestCase):
    def test_wrong_json_identity_is_rejected(self):
        client = SimpleNamespace(_shop_metadata_identity={"telegram_id": 10, "phone": "+1234567890"})
        with self.assertRaises(ValueError):
            ShopSessionManager._validate_metadata_identity(client, SimpleNamespace(id=11, phone="1234567890"))
        with self.assertRaises(ValueError):
            ShopSessionManager._validate_metadata_identity(client, SimpleNamespace(id=10, phone="9999999999"))
    def test_nested_aliases_round_trip_and_root_precedence(self):
        raw = {"app_id": "456", "app_hash": "imported-hash", "device": "Root",
               "client": {"device_model": "Nested", "sdk": "OS", "app_version": "9"}}
        first = normalize_account_metadata(raw, "a.session", settings=settings())
        second = normalize_account_metadata(first, "a.session", settings=settings())
        self.assertEqual(first, second)
        self.assertEqual((first["app_id"], first["device"], first["sdk"]), (456, "Root", "OS"))

    def test_partial_api_pair_is_rejected(self):
        for raw in ({"app_id": 456}, {"api_hash": "other"}, {"api_id": False, "api_hash": "x"}):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                normalize_account_metadata(raw, "a.session", settings=settings())

    def test_sidecar_bom_and_corruption(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.session"
            path.with_suffix(".json").write_text('{"device": "PC"}', encoding="utf-8-sig")
            self.assertEqual(read_session_metadata(path)["device"], "PC")
            path.with_suffix(".json").write_text("broken", encoding="utf-8")
            with self.assertRaises(ValueError):
                read_session_metadata(path)


class RoutingTests(IsolatedAsyncioTestCase):
    async def test_tdata_real_conversion_never_connects_and_keeps_proxy(self):
        from opentele.tl import TelegramClient as OpenTeleClient
        from shopbot import app
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "account.session"
            session = SQLiteSession(str(path))
            session.set_dc(2, "203.0.113.10", 443)
            session.auth_key = AuthKey(bytes(range(256)))
            session.save()
            session.close()
            product = dict(product_id=1, telegram_id=12345, phone="1234567890", username="",
                           first_name="User", twofa_password="", session_path=str(path))
            manager = ShopSessionManager(settings())
            route = {"type": "socks5", "host": "127.0.0.1", "port": 1080}
            with patch.object(app, "settings", settings()), patch.object(app, "session_manager", manager), \
                 patch.object(manager, "_load_product_proxy", AsyncMock(return_value=route)), \
                 patch.object(manager, "_build_client", wraps=manager._build_client) as build, \
                 patch.object(OpenTeleClient, "connect", AsyncMock(side_effect=AssertionError("Network during export"))) as connect:
                archive = await app._build_tdata_archive_locked(product, Path(tmp))
                self.assertTrue(archive.exists())
                self.assertEqual(build.call_args.args[1], route)
                connect.assert_not_awaited()

    async def test_corrupt_country_proxy_cannot_fall_back_to_global(self):
        import sqlite3
        from shopbot import db
        manager = ShopSessionManager(settings())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "shop.db"
            with closing(sqlite3.connect(path)) as conn:
                conn.executescript("""CREATE TABLE catalog_countries(country_id INTEGER, name TEXT,
                    is_active INTEGER, proxy_settings_json TEXT);
                    CREATE TABLE products(product_id INTEGER, country TEXT);
                    INSERT INTO catalog_countries VALUES (1, 'USA', 1, 'broken');
                    INSERT INTO products VALUES (1, 'USA');""")
                conn.commit()
            with patch.object(db, "DB_PATH", path), \
                 patch("shopbot.session_flow.load_global_proxy", side_effect=AssertionError("Fallback")):
                with self.assertRaises(ValueError):
                    await manager._load_product_proxy(1)

    async def test_country_overrides_global_and_required_proxy_stops_direct(self):
        manager = ShopSessionManager(settings(require_proxy_for_login=True))
        country = {"type": "socks5", "host": "country", "port": 1080}
        with patch("shopbot.session_flow.get_product_country_proxy", AsyncMock(return_value=country)), \
             patch("shopbot.session_flow.load_global_proxy", side_effect=AssertionError("global fallback")):
            self.assertEqual((await manager._load_product_proxy(1))["host"], "country")
        with self.assertRaises(RuntimeError):
            manager._build_client(Path("unused"), None)

    async def test_factory_gets_proxy_and_metadata_on_every_attempt(self):
        manager = ShopSessionManager(settings())
        route = {"type": "socks5", "host": "127.0.0.1", "port": 1080, "rdns": True}
        factory = Mock()
        for framing in (None, ConnectionTcpAbridged):
            manager._build_client(Path("unused"), route,
                                  {"app_id": 456, "app_hash": "imported", "device": "Saved"},
                                  connection=framing, client_factory=factory)
            _, kwargs = factory.call_args
            self.assertEqual(kwargs["api_id"], 456)
            self.assertEqual(kwargs["device_model"], "Saved")
            self.assertEqual(kwargs["proxy"]["addr"], "127.0.0.1")
            self.assertTrue(kwargs["proxy"]["rdns"])

    async def test_invalid_proxy_never_becomes_direct(self):
        factory = Mock()
        for value in ({}, {"type": "typo", "host": "x", "port": 1}, [], {"type": "https"}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                proxy.build_telegram_client("unused", 1, "hash", value, client_factory=factory)
        factory.assert_not_called()

    async def test_socks_and_http_credentials_are_forwarded(self):
        for kind in ("socks4", "socks5", "http"):
            with self.subTest(kind=kind):
                factory = Mock()
                route = proxy.parse_proxy_input(f"{kind}://user:pass@127.0.0.1:1080?rdns=false")
                proxy.build_telegram_client("unused", 1, "hash", route, client_factory=factory)
                actual = factory.call_args.kwargs["proxy"]
                self.assertEqual((actual["proxy_type"], actual["username"], actual["password"]),
                                 (kind, "user", "pass"))
                self.assertFalse(actual["rdns"])

    async def test_sidecar_and_explicit_metadata_produce_identical_client_arguments(self):
        manager = ShopSessionManager(settings())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "account.session"
            raw = {"app": {"api_id": 456, "api_hash": "imported"}, "client": {"device": "Saved", "sdk": "OS"}}
            path.with_suffix(".json").write_text(json.dumps(raw), encoding="utf-8-sig")
            factory = Mock()
            manager._build_client(path, None, raw, client_factory=factory)
            initial = factory.call_args
            manager._build_client(path, None, client_factory=factory)
            self.assertEqual(factory.call_args, initial)

    async def test_mtproto_secret_is_accepted_by_real_telethon_transport(self):
        factory = Mock()
        route = {"type": "mtproto", "host": "localhost", "port": 443, "secret": "ab" * 16}
        proxy.build_telegram_client("unused", 1, "hash", route, client_factory=factory)
        kwargs = factory.call_args.kwargs
        self.assertEqual(kwargs["connection"], ConnectionTcpMTProxyIntermediate)
        self.assertIsInstance(kwargs["proxy"][2], str)
        self.assertEqual(ConnectionTcpMTProxyIntermediate.normalize_secret(kwargs["proxy"][2]), bytes.fromhex("ab" * 16))
        for prefix in ("dd", "ee"):
            key = prefix + "ab" * 15
            proxy.build_telegram_client("unused", 1, "hash", {**route, "secret": key}, client_factory=factory)
            self.assertEqual(ConnectionTcpMTProxyIntermediate.normalize_secret(factory.call_args.kwargs["proxy"][2]), bytes.fromhex(key))
        with self.assertRaises(ValueError):
            proxy.normalize_proxy_settings({**route, "secret": "ee" + "ab" * 16 + "6578616d706c652e636f6d"})

    async def test_real_telethon_transport_reaches_local_socks_proxy(self):
        seen = asyncio.get_running_loop().create_future()

        async def socks_server(reader, writer):
            try:
                version, count = await reader.readexactly(2)
                self.assertEqual(version, 5)
                await reader.readexactly(count)
                writer.write(b"\x05\x00")
                await writer.drain()
                header = await reader.readexactly(4)
                self.assertEqual(header, b"\x05\x01\x00\x01")
                address = await reader.readexactly(4)
                port = int.from_bytes(await reader.readexactly(2), "big")
                seen.set_result((address, port))
                writer.write(b"\x05\x00\x00\x01" + b"\x00" * 6)
                await writer.drain()
                await reader.read()
            except Exception as exc:
                if not seen.done():
                    seen.set_exception(exc)
            finally:
                writer.close()
                await writer.wait_closed()

        server = await asyncio.start_server(socks_server, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        client = proxy.build_telegram_client(MemorySession(), 1, "hash",
                                            {"type": "socks5", "host": "127.0.0.1", "port": port})
        transport = ConnectionTcpFull("203.0.113.10", 443, 2,
                                      loggers=defaultdict(lambda: logging.getLogger("test.socks")), proxy=client._proxy)
        try:
            await transport.connect(timeout=3)
            self.assertEqual(await asyncio.wait_for(seen, 3), (bytes((203, 0, 113, 10)), 443))
        finally:
            await transport.disconnect()
            await close_session_client(client)
            server.close()
            await server.wait_closed()
