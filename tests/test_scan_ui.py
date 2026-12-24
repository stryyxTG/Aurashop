import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from shopbot import app


def query(data):
    return SimpleNamespace(data=data, from_user=SimpleNamespace(id=1),
                           answer=AsyncMock(), message=object())


def state_for(data):
    return SimpleNamespace(get_data=AsyncMock(side_effect=lambda: dict(data)),
                           update_data=AsyncMock(side_effect=lambda **kw: data.update(kw)),
                           set_state=AsyncMock())


def callbacks(markup):
    return [b.callback_data for row in markup.inline_keyboard for b in row]


class ScanUITests(unittest.IsolatedAsyncioTestCase):
    async def test_main_panel_exposes_scope_and_interval(self):
        state = state_for({})
        with patch.object(app, 'safe_edit', AsyncMock()) as render:
            await app.render_scan_settings(object(), state)
        text, keyboard = render.call_args.args[1:]
        self.assertIn('Весь склад', text)
        self.assertIn('admin_scan_countries:0', callbacks(keyboard))
        self.assertIn('admin_scan_interval_custom', callbacks(keyboard))
        self.assertNotIn('admin_catalog', callbacks(keyboard))

    async def test_country_picker_stays_inside_scanner_and_paginates(self):
        countries = [{'country_id': i, 'name': f'Country {i}'} for i in range(1, 11)]
        with patch.object(app, 'ensure_known_user', AsyncMock()), patch.object(app, 'is_admin', return_value=True), \
             patch.object(app, 'list_catalog_countries', AsyncMock(return_value=countries)), \
             patch.object(app, 'safe_edit', AsyncMock()) as render:
            await app.admin_scan_countries(query('admin_scan_countries:0'))
            first = callbacks(render.call_args.args[2])
            self.assertIn('admin_scan_departments:1:0', first)
            self.assertIn('admin_scan_countries:1', first)
            self.assertNotIn('admin_scan_departments:10:0', first)
            await app.admin_scan_countries(query('admin_scan_countries:1'))
            self.assertIn('admin_scan_departments:10:0', callbacks(render.call_args.args[2]))

    async def test_country_page_offers_whole_country_and_each_department(self):
        groups = [dict(title='First', price=1, stock_count=3, sample_product_id=12),
                  dict(title='Last', price=2, stock_count=4, sample_product_id=15)]
        with patch.object(app, 'ensure_known_user', AsyncMock()), patch.object(app, 'is_admin', return_value=True), \
             patch.object(app, 'get_catalog_country', AsyncMock(return_value={'name': 'USA'})), \
             patch.object(app, 'list_product_departments', AsyncMock(return_value=groups)) as listing, \
             patch.object(app, 'safe_edit', AsyncMock()) as render:
            await app.admin_scan_departments(query('admin_scan_departments:7:0'))
            items = callbacks(render.call_args.args[2])
            self.assertIn('admin_scan_country:7', items)
            self.assertIn('admin_scan_group:12:7', items)
            self.assertIn('admin_scan_group:15:7', items)
            listing.assert_awaited_once_with(country='USA', limit=-1, available_only=True)

    async def test_department_and_interval_survive_selection_and_edit(self):
        data = {'scan_interval': 45}
        state = state_for(data)
        group = {'country': 'USA', 'title': 'Department'}
        with patch.object(app, 'ensure_known_user', AsyncMock()), patch.object(app, 'is_admin', return_value=True), \
             patch.object(app, 'get_catalog_country', AsyncMock(return_value={'name': 'USA'})), \
             patch.object(app, 'get_product_department', AsyncMock(return_value=group)), \
             patch.object(app, 'safe_edit', AsyncMock()) as render:
            await app.admin_scan_group(query('admin_scan_group:12:7'), state)
            self.assertEqual(data['scan_sample_product_id'], 12)
            self.assertEqual(data['scan_country_id'], 7)
            self.assertEqual(data['scan_interval'], 45)
            self.assertIn('Department', render.call_args.args[1])
            self.assertIn('admin_scan_departments:7:0', callbacks(render.call_args.args[2]))
            message = SimpleNamespace(text='90', from_user=SimpleNamespace(id=1),
                                      answer=AsyncMock(return_value=object()))
            await app.admin_scan_interval_message(message, state)
            self.assertEqual(data['scan_interval'], 90)
            self.assertEqual(data['scan_sample_product_id'], 12)
            self.assertIn('Department', render.call_args.args[1])
            self.assertIn('90 сек', render.call_args.args[1])

    async def test_removed_department_cannot_start_a_scan(self):
        q = query('admin_scan_start')
        with patch.object(app, 'is_admin', return_value=True), \
             patch.object(app, 'get_product_department', AsyncMock(return_value=None)), \
             patch.object(app, 'run_admin_scan', AsyncMock()) as run:
            await app.admin_scan_start(q, state_for({'scan_sample_product_id': 12}))
            run.assert_not_awaited()
            self.assertTrue(q.answer.call_args.kwargs['show_alert'])
