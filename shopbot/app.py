from __future__ import annotations
import asyncio
import base64
import hashlib
import html
import inspect
import logging
import json
import math
import re
import shutil
import aiohttp
import tempfile
import time
import uuid
import zipfile
from telethon import __version__ as telethon_version
from telethon.tl import alltlobjects
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from aiogram import Bot, Dispatcher, F, BaseMiddleware
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatType, ParseMode
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BufferedInputFile, CallbackQuery, ChatJoinRequest, ChatMemberUpdated, FSInputFile, InlineKeyboardMarkup, Message, TelegramObject
from .rich_description import HTML_DESCRIPTION_PREFIX, description_card_html, description_from_message

from .db import (
    add_balance,
    add_catalog_country,
    add_product_group_to_cart,
    add_product_to_cart,
    add_topup_reviewer,
    approve_service_order,
    approve_topup_request,
    approve_referral_withdrawal,
    award_referral_for_product,
    claim_product_for_admin,
    count_product_departments,
    count_available_products_in_department,
    count_products_in_department,
    count_products,
    count_user_purchases,
    create_service_order_with_charge,
    create_topup_request,
    create_catalog_department,
    create_product,
    create_crypto_invoice,
    create_heleket_invoice,
    create_referral_withdrawal,
    clear_cart,
    delete_product_permanently,
    delete_product_department_permanently,
    force_remove_product,
    get_all_users_with_purchases,
    get_available_countries,
    get_catalog_country,
    get_catalog_country_proxy,
    get_balance,
    get_db_conn,
    get_product,
    get_crypto_invoice,
    get_referral_withdrawal,
    find_existing_product_identity,
    get_product_department,
    get_product_group,
    get_channel_join_request,
    get_app_meta,
    get_service_order,
    mark_service_order_external_success,
    mark_service_order_for_review,
    product_uses_session_path,
    get_referral_stats,
    get_stats,
    get_stuck_products,
    get_topup_request,
    get_user,
    get_waiting_products,
    init_db,
    is_topup_reviewer,
    list_catalog_countries,
    list_cart_items,
    list_country_counts,
    list_all_user_ids,
    list_available_products_in_department,
    list_products,
    list_products_in_department,
    list_all_products_in_department,
    list_product_departments,
    list_product_session_paths,
    list_sold_session_cleanup_candidates,
    list_user_batch_purchases,
    list_user_purchase_groups,
    list_topup_reviewers,
    list_pending_crypto_invoices,
    list_pending_heleket_invoices,
    list_user_purchases,
    mark_product_session_cleanup_disabled,
    mark_available_product_dead,
    mark_purchase_session_downloaded,
    mark_purchase_tdata_downloaded,
    mark_purchase_shop_session_terminated,
    process_crypto_topup,
    process_heleket_topup,
    purchase_cart,
    reject_topup_request,
    reject_service_order,
    reject_service_order_external,
    reject_referral_withdrawal,
    reset_revenue_stats,
    record_channel_member,
    record_channel_join_request,
    rename_catalog_country,
    remove_catalog_country,
    remove_product_department,
    remove_product_from_cart,
    remove_topup_reviewer,
    update_product_info,
    update_product_group_info,
    update_code_fetched_at,
    purchase_product,
    remove_product,
    reset_stats,
    return_product_to_catalog,
    update_product_session_path,
    update_product_status,
    update_channel_join_status,
    update_crypto_invoice_status,
    update_heleket_invoice_status,
    upsert_user,
    is_terms_accepted,
    set_terms_accepted,
    set_app_meta,
    set_catalog_country_proxy,
    set_user_referrer,
    search_products,
    search_users,
)
from .config import Settings, load_settings, update_config_value
from .formatting import format_number, human_size, parse_float, parse_iso_datetime, parse_phone, safe_filename_part, short_date
from .pricing import converted_amount_ceiling, multiply_price
from .performance import SlowUpdateMiddleware
from .account_metadata import normalize_account_metadata as normalize_metadata, read_session_metadata
from .check_store import record_import_check
from .runtime_versions import validate_telegram_runtime
from .session_handoff import ensure_server_access, mark_handed_off, authorization_id, SessionHandedOffError
from .keyboards import (
    InlineKeyboardButton,
    admin_catalog_kb,
    admin_countries_available_kb,
    admin_country_kb,
    admin_country_remove_confirm_kb,
    admin_clean_confirm_kb,
    admin_clean_kb,
    admin_product_group_kb,
    admin_product_group_remove_confirm_kb,
    admin_home_kb,
    admin_hard_delete_step1_kb,
    admin_hard_delete_step2_kb,
    admin_product_detail_kb,
    admin_product_kb,
    admin_claim_confirm_kb,
    admin_product_search_results_kb,
    admin_products_by_country_kb,
    admin_clean_chats_step1_kb,
    admin_clean_chats_step2_kb,
    admin_clean_chats_result_kb,
    admin_terminate_sessions_step1_kb,
    admin_terminate_sessions_step2_kb,
    admin_scan_confirm_kb,
    admin_scan_settings_kb,
    admin_stats_kb,
    admin_sold_history_kb,
    back_to_main_kb,
    BTN_ICON_ADMIN,
    BTN_ICON_AGREEMENT,
    BTN_ICON_BACK,
    BTN_ICON_CANCEL,
    BTN_ICON_CART_ADD,
    BTN_ICON_CHECK,
    BTN_ICON_CODE_READY,
    BTN_ICON_HOME,
    BTN_ICON_PAY,
    BTN_ICON_TG_PREMIUM,
    BTN_ICON_TG_STARS,
    batch_download_confirm_kb,
    cart_kb,
    catalog_sections_kb,
    help_menu_kb,
    cancel_flow_kb,
    catalog_home_kb,
    code_keypad_kb,
    code_received_kb,
    country_select_kb,
    main_menu_kb,
    menu_only_kb,
    open_cart_kb,
    product_detail_kb,
    product_group_cart_kb,
    product_group_detail_kb,
    premium_periods_kb,
    purchase_history_detail_kb,
    purchase_batch_kb,
    purchases_nav_kb,
    product_list_kb,
    proxy_menu_kb,
    country_proxy_menu_kb,
    purchase_success_kb,
    purchase_waiting_kb,
    referral_menu_kb,
    referral_withdraw_confirm_kb,
    referral_withdraw_review_kb,
    refresh_settings as refresh_keyboard_settings,
    stuck_products_kb,
    terms_agreement_kb,
    topup_confirm_kb,
    drop_manage_kb,
    drops_menu_kb,
    topup_methods_kb,
    topup_other_kb,
    topup_receipt_kb,
    topup_review_kb,
    verification_kb,
    admin_user_manage_kb,
    support_kb,
    service_detail_kb,
    service_order_confirm_kb,
    service_order_review_kb,
    service_recipient_cancel_kb,
    service_recipient_confirm_kb,
    stars_packages_kb,
    subscription_kb,
    verification_confirm_kb,
)
from .proxy_store import load_global_proxy, save_global_proxy
from .proxy_utils import check_proxy_connectivity, format_proxy_summary, parse_proxy_input
from .paths import product_session_base_path, SESSIONS_DIR, ROOT_DIR, RUNTIME_DIR
from .session_flow import LoginExpiredError, ShopSessionManager
from .states import AdminAddProductStates, AdminCatalogStates, AdminProxyStates, AdminTopUpStates, VerificationStates, AdminEditProductStates, AdminEditProductGroupStates, AdminSearchUserStates, AdminSearchProductStates, AdminDropsStates, UserTopUpStates, UserCartStates, ServiceOrderStates, AdminScanStates, AdminBroadcastStates, AdminSettingsStates


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    handlers=[logging.FileHandler("bot.log", encoding="utf-8"), logging.StreamHandler()],
)
logger = logging.getLogger("shopbot")

settings: Settings = load_settings()
PAGE_SIZE = 7
PURCHASE_PAGE_SIZE = 7
ADMIN_SOLD_PAGE_SIZE = 21
JOIN_REQUEST_PENDING_TTL = timedelta(hours=24)
REFERRAL_PERCENT = 5.0
LOG_CHANNEL_ID = settings.log_channel_id
RU_TOPUP_CHAT_ID = settings.ru_topup_chat_id
UA_TOPUP_CHAT_ID = settings.ua_topup_chat_id
STARS_RATE_USD = settings.stars_rate_usd
STARS_PACKAGES = [50, 100, 250, 500, 1000, 2500, 5000, 10000]
STARS_MIN_QUANTITY = 50
STARS_MAX_QUANTITY = 1_000_000
PREMIUM_PRICES_USD = {
    3: settings.premium_price_3_months,
    6: settings.premium_price_6_months,
    12: settings.premium_price_12_months,
}

FEATURE_TOPUP_RU = settings.feature_topup_ru
FEATURE_TOPUP_UA = settings.feature_topup_ua
FEATURE_TOPUP_CRYPTO = settings.feature_topup_crypto
FEATURE_TOPUP_OTHER = settings.feature_topup_other
FEATURE_CATALOG_PREMIUM = settings.feature_catalog_premium
FEATURE_CATALOG_STARS = settings.feature_catalog_stars
def refresh_settings() -> None:
    """Refresh runtime values after an admin changes the local configuration."""
    refresh_keyboard_settings()
    global LOG_CHANNEL_ID, RU_TOPUP_CHAT_ID, UA_TOPUP_CHAT_ID
    global FEATURE_TOPUP_RU, FEATURE_TOPUP_UA, FEATURE_TOPUP_CRYPTO, FEATURE_TOPUP_OTHER
    global FEATURE_CATALOG_PREMIUM, FEATURE_CATALOG_STARS, STARS_RATE_USD, PREMIUM_PRICES_USD
    LOG_CHANNEL_ID = settings.log_channel_id
    RU_TOPUP_CHAT_ID = settings.ru_topup_chat_id
    UA_TOPUP_CHAT_ID = settings.ua_topup_chat_id
    FEATURE_TOPUP_RU = settings.feature_topup_ru
    FEATURE_TOPUP_UA = settings.feature_topup_ua
    FEATURE_TOPUP_CRYPTO = settings.feature_topup_crypto
    FEATURE_TOPUP_OTHER = settings.feature_topup_other
    FEATURE_CATALOG_PREMIUM = settings.feature_catalog_premium
    FEATURE_CATALOG_STARS = settings.feature_catalog_stars
    STARS_RATE_USD = settings.stars_rate_usd
    PREMIUM_PRICES_USD = {
        3: settings.premium_price_3_months,
        6: settings.premium_price_6_months,
        12: settings.premium_price_12_months,
    }

MIN_CRYPTO_TOPUP_AMOUNT = 0.1
MONEY_EPSILON = 0.000001
ICON_SHOP = '<tg-emoji emoji-id="5920332557466997677">🏪</tg-emoji>'
ICON_COIN = '<tg-emoji emoji-id="5904462880941545555">🪙</tg-emoji>'
ICON_TAG = '<tg-emoji emoji-id="5890883384057533697">🏷</tg-emoji>'
ICON_BRIEFCASE = '<tg-emoji emoji-id="5938492039971737551">💼</tg-emoji>'
ICON_FOLDER = '<tg-emoji emoji-id="6037475557082403885">📁</tg-emoji>'
ICON_CART_BUTTON = '<tg-emoji emoji-id="5453980026305274747">🛒</tg-emoji>'
ICON_CRYPTO = '<tg-emoji emoji-id="6037083366438737901">💎</tg-emoji>'
ICON_CRYPTOPAY = '<tg-emoji emoji-id="5361914370068613491">💎</tg-emoji>'
ICON_UA = '<tg-emoji emoji-id="5264782095531661663">🇺🇦</tg-emoji>'
ICON_RU = '<tg-emoji emoji-id="5424670808700114602">🇷🇺</tg-emoji>'
ICON_HELP = '<tg-emoji emoji-id="6030848053177486888">❓</tg-emoji>'
ICON_COUNTRY = '<tg-emoji emoji-id="5870718740236079262">🌐</tg-emoji>'
ICON_SPARKLE = '<tg-emoji emoji-id="5453980026305274747">✨</tg-emoji>'
ICON_WALLET = '<tg-emoji emoji-id="5769126056262898415">👛</tg-emoji>'
ICON_CART = '<tg-emoji emoji-id="5935991549528570744">🛒</tg-emoji>'
ICON_PARTY = '<tg-emoji emoji-id="6041731551845159060">🎉</tg-emoji>'
ICON_PURCHASE_TAG = '<tg-emoji emoji-id="5886285355279193209">🏷</tg-emoji>'
ICON_SUCCESS = '<tg-emoji emoji-id="5938252440926163756">✅</tg-emoji>'
ICON_KEYBOARD = '<tg-emoji emoji-id="5873204392429096339">⌨</tg-emoji>'
ICON_CHECK = '<tg-emoji emoji-id="5870633910337015697">✅</tg-emoji>'
ICON_BLOCK = '<tg-emoji emoji-id="5872988737826197458">⛔️</tg-emoji>'
ICON_HEART = '<tg-emoji emoji-id="5872863028428410654">❤</tg-emoji>'
ICON_AUTO_SPARKLE = '<tg-emoji emoji-id="5890925363067886150">✨</tg-emoji>'
ICON_BANK = '<tg-emoji emoji-id="5380078126065807949">🏦</tg-emoji>'
ICON_CARD = '<tg-emoji emoji-id="5240450298345956614">💳</tg-emoji>'
ICON_TG_ACCOUNTS = '<tg-emoji emoji-id="6028346797368283073">✈️</tg-emoji>'
ICON_CATALOG_SECTIONS = '<tg-emoji emoji-id="6035162669948867129">🔣</tg-emoji>'
ICON_TG_PREMIUM = '<tg-emoji emoji-id="6028338546736107668">⭐️</tg-emoji>'
ICON_TG_STARS = '<tg-emoji emoji-id="5463289097336405244">⭐️</tg-emoji>'
ICON_STAR_RATE = '<tg-emoji emoji-id="5435957248314579621">⭐️</tg-emoji>'
ICON_TIME = '<tg-emoji emoji-id="5983150113483134607">⏰️</tg-emoji>'
ICON_NOTICE = '<tg-emoji emoji-id="6030563507299160824">❗️</tg-emoji>'
ICON_INFO = '<tg-emoji emoji-id="5870609858520158157">ℹ️</tg-emoji>'
bot = Bot(settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML, link_preview_is_disabled=True))
dp = Dispatcher(storage=MemoryStorage())
session_manager = ShopSessionManager(settings)
recent_callback_clicks: dict[tuple[int, int | None, str], float] = {}
subscription_access_cache: dict[int, tuple[float, bool, bool]] = {}
recent_user_touches: dict[int, float] = {}
SUBSCRIPTION_ACCESS_CACHE_TTL = 60.0
SUBSCRIPTION_DENIED_CACHE_TTL = 5.0
USER_TOUCH_CACHE_TTL = 300.0
sold_session_cleanup_lock = asyncio.Lock()
admin_scan_lock = asyncio.Lock()
bot_username_cache: str | None = None
HOME_BANNER_PATH = ROOT_DIR / "баннер.png"
HOME_BANNER_FILE_ID_PATH = RUNTIME_DIR / "home_banner_file_id.txt"


def topup_methods_keyboard() -> InlineKeyboardMarkup:
    return topup_methods_kb(
        bool(settings.cryptopay_token) and settings.feature_topup_crypto,
        heleket_enabled=bool(settings.heleket_merchant_uuid and settings.heleket_payment_api_key) and settings.feature_topup_heleket,
        ru_enabled=settings.feature_topup_ru,
        ua_enabled=settings.feature_topup_ua,
        other_enabled=settings.feature_topup_other,
    )


def catalog_sections_keyboard() -> InlineKeyboardMarkup:
    return catalog_sections_kb(
        premium_enabled=FEATURE_CATALOG_PREMIUM,
        stars_enabled=FEATURE_CATALOG_STARS,
    )


def is_topup_method_enabled(method: str) -> bool:
    return {
        "ru": settings.feature_topup_ru,
        "ua": settings.feature_topup_ua,
        "crypto": settings.feature_topup_crypto and bool(settings.cryptopay_token),
        "heleket": settings.feature_topup_heleket and bool(settings.heleket_merchant_uuid and settings.heleket_payment_api_key),
    }.get(method, False)


def subscription_keyboard() -> InlineKeyboardMarkup:
    return subscription_kb(settings.required_channel_url or settings.required_channel)


async def remember_required_channel(chat_id: int) -> None:
    await set_app_meta("required_channel_chat_id", str(chat_id))


async def get_required_channel_chat_id() -> str | None:
    if not settings.require_subscription:
        return None
    if settings.required_channel:
        return settings.required_channel
    return await get_app_meta("required_channel_chat_id")

async def has_subscription_access(user_id: int) -> tuple[bool, bool]:
    """Returns (allowed, allowed_by_join_request)."""
    required_channel = await get_required_channel_chat_id()
    if required_channel:
        try:
            member = await bot.get_chat_member(chat_id=required_channel, user_id=user_id)
            if member.status not in ("left", "kicked"):
                await update_channel_join_status(user_id, "joined")
                return True, False
            if member.status == "kicked":
                await update_channel_join_status(user_id, "kicked")
                return False, False
        except Exception as exc:
            logger.debug("Could not check channel member %s in %s: %s", user_id, required_channel, exc)

    join_request = await get_channel_join_request(user_id)
    if join_request:
        chat_id = int(join_request["chat_id"])
        stored_status = join_request["status"] or "pending"
        requested_at = parse_iso_datetime(join_request["requested_at"])
        if stored_status == "pending" and requested_at and datetime.now(timezone.utc) - requested_at > JOIN_REQUEST_PENDING_TTL:
            await update_channel_join_status(user_id, "expired")
            return False, False

        try:
            member = await bot.get_chat_member(chat_id=chat_id, user_id=user_id)
            if member.status not in ("left", "kicked"):
                await update_channel_join_status(user_id, "joined")
                return True, False
            if stored_status == "joined":
                await update_channel_join_status(user_id, member.status)
                return False, False
        except Exception as exc:
            logger.debug("Could not check stored channel member %s in %s: %s", user_id, chat_id, exc)
            if stored_status == "joined":
                return False, False

        if stored_status == "pending":
            return True, True

    return False, False


async def get_cached_subscription_access(user_id: int) -> tuple[bool, bool]:
    now = time.monotonic()
    cached = subscription_access_cache.get(user_id)
    if cached and cached[0] > now:
        return cached[1], cached[2]

    allowed, by_join_request = await has_subscription_access(user_id)
    ttl = SUBSCRIPTION_ACCESS_CACHE_TTL if allowed else SUBSCRIPTION_DENIED_CACHE_TTL
    subscription_access_cache[user_id] = (now + ttl, allowed, by_join_request)
    if len(subscription_access_cache) > 5000:
        for cached_user_id, value in list(subscription_access_cache.items()):
            if value[0] <= now:
                subscription_access_cache.pop(cached_user_id, None)
    return allowed, by_join_request


class SubscriptionMiddleware(BaseMiddleware):
    async def __call__(self, handler, event: TelegramObject, data: dict):
        user = data.get("event_from_user")
        if not user or user.is_bot:
            return await handler(event, data)

        # Админов не мучаем проверкой
        if is_admin(user.id):
            return await handler(event, data)

        # Разрешаем кнопку проверки подписки
        if isinstance(event, CallbackQuery) and event.data == "check_sub":
            return await handler(event, data)

        if isinstance(event, CallbackQuery) and (event.data or "").startswith("topup_"):
            chat_id = event.message.chat.id if event.message and event.message.chat else None
            if chat_id in {RU_TOPUP_CHAT_ID, UA_TOPUP_CHAT_ID}:
                return await handler(event, data)

        if isinstance(event, Message) and (event.text or "").startswith("/start"):
            state = data.get("state")
            if state:
                await reset_active_action(event.from_user.id, state)
            is_new_user = await ensure_known_user(event)
            referrer_id = parse_referrer_id_from_start(event.text)
            if is_new_user and referrer_id:
                await set_user_referrer(event.from_user.id, referrer_id)

        allowed, _ = await get_cached_subscription_access(user.id)
        if not allowed:
            display_name = html.escape(user.first_name or user.username or "друг")
            text = (
                f"<b>Добро пожаловать в {html.escape(settings.shop_title)}</b> {ICON_SHOP}\n\n"
                f'Рады видеть, {display_name} <tg-emoji emoji-id="6041921818896372382">👋</tg-emoji>\n\n'
                "Для доступа к сервису подпишитесь на канал и нажмите «Подтвердить»."
            )
            if isinstance(event, Message):
                await event.answer(text, reply_markup=subscription_keyboard())
            elif isinstance(event, CallbackQuery):
                await safe_edit(event.message, text, subscription_keyboard())
                await event.answer()
            return

        return await handler(event, data)


class AllowedChatMiddleware(BaseMiddleware):
    @staticmethod
    def _event_chat(event: TelegramObject):
        if isinstance(event, Message):
            return event.chat
        if isinstance(event, CallbackQuery) and event.message:
            return event.message.chat
        return None

    async def __call__(self, handler, event: TelegramObject, data: dict):
        chat = self._event_chat(event)
        if chat is None or chat.type == ChatType.PRIVATE:
            return await handler(event, data)

        allowed_service_chats = {
            chat_id
            for chat_id in (LOG_CHANNEL_ID, RU_TOPUP_CHAT_ID, UA_TOPUP_CHAT_ID)
            if chat_id
        }
        if int(chat.id) in allowed_service_chats:
            return await handler(event, data)

        if isinstance(event, CallbackQuery):
            try:
                await event.answer()
            except Exception:
                pass
        logger.info(
            "Ignored bot update outside private/service chats: chat_id=%s type=%s",
            chat.id,
            chat.type,
        )
        return


class CallbackThrottleMiddleware(BaseMiddleware):
    def __init__(self, min_interval: float = 0.75) -> None:
        self.min_interval = min_interval

    async def __call__(self, handler, event: TelegramObject, data: dict):
        if not isinstance(event, CallbackQuery):
            return await handler(event, data)

        user = data.get("event_from_user")
        callback_data = event.data or ""
        if not user or callback_data.startswith("code_digit:"):
            return await handler(event, data)

        message_id = event.message.message_id if event.message else None
        key = (int(user.id), message_id, callback_data)
        now = time.monotonic()
        last_click = recent_callback_clicks.get(key)

        if last_click is not None and now - last_click < self.min_interval:
            await event.answer("Уже обрабатываю.")
            return

        recent_callback_clicks[key] = now
        if len(recent_callback_clicks) > 5000:
            cutoff = now - 30
            for old_key, clicked_at in list(recent_callback_clicks.items()):
                if clicked_at < cutoff:
                    recent_callback_clicks.pop(old_key, None)

        return await handler(event, data)


class ActiveFlowGuardMiddleware(BaseMiddleware):
    def _is_allowed_callback(self, current_state: str, callback_data: str) -> bool:
        if callback_data.startswith("cancel_flow:"):
            return True
        # Reading a login code is a read-only admin action.  It must remain
        # available when an old FSM state was left behind by a previous flow.
        # The handler itself still verifies that the caller is an admin.
        if callback_data.startswith("admin_get_code:"):
            return True
        if callback_data == "admin_add_force_duplicates":
            return True

        allowed_by_state = {
            AdminAddProductStates.waiting_add_method.state: {
                "admin_add_by_phone",
                "admin_add_by_session",
            },
            AdminAddProductStates.waiting_bulk_sessions.state: {
                "bulk_sessions_done",
            },
            AdminAddProductStates.waiting_code.state: {
                "code_backspace",
                "code_clear",
                "code_submit",
            },
            AdminAddProductStates.waiting_department.state: {
                "add_department_new",
                "add_department_back",
            },
            AdminAddProductStates.waiting_extra_code.state: {
                "admin_add_force_duplicates",
                "admin_replace_import",
                "admin_retry_import",
                "admin_home",
            },
            ServiceOrderStates.waiting_recipient.state: {
                "service_order_cancel",
            },
            ServiceOrderStates.waiting_stars_quantity.state: {
                "service_order_cancel",
            },
            ServiceOrderStates.waiting_recipient_confirm.state: {
                "service_order_cancel",
                "service_recipient_change",
                "service_recipient_confirm",
            },
            UserTopUpStates.waiting_receipt.state: {
                "cancel_topup_receipt",
            },
            AdminBroadcastStates.waiting_text.state: {
                "broadcast_confirm",
            },
        }
        allowed_exact = allowed_by_state.get(current_state, set())
        if callback_data in allowed_exact:
            return True

        allowed_prefixes_by_state = {
            AdminAddProductStates.waiting_code.state: ("code_digit:",),
            AdminAddProductStates.waiting_country.state: ("add_country:",),
            AdminAddProductStates.waiting_department.state: ("add_department:",),
        }
        return any(callback_data.startswith(prefix) for prefix in allowed_prefixes_by_state.get(current_state, ()))

    async def __call__(self, handler, event: TelegramObject, data: dict):
        if not isinstance(event, CallbackQuery):
            return await handler(event, data)

        user = data.get("event_from_user")
        if not user:
            return await handler(event, data)

        state: FSMContext | None = data.get("state")
        current_state = await state.get_state() if state else None
        if not current_state:
            return await handler(event, data)

        callback_data = event.data or ""
        if not self._is_allowed_callback(current_state, callback_data):
            await event.answer("Сначала завершите текущий шаг или нажмите «Отменить».", show_alert=True)
            return

        return await handler(event, data)


@dp.callback_query(F.data == "check_sub")
async def check_sub_callback(query: CallbackQuery):
    allowed, by_request = await has_subscription_access(query.from_user.id)
    ttl = SUBSCRIPTION_ACCESS_CACHE_TTL if allowed else SUBSCRIPTION_DENIED_CACHE_TTL
    subscription_access_cache[query.from_user.id] = (time.monotonic() + ttl, allowed, by_request)
    if allowed:
        text = "✅ Доступ открыт." if by_request else "✅ Подписка подтверждена."
        await query.answer(text, show_alert=True)
        await start_logic(query)
    else:
        await query.answer("❌ Подписка не найдена.", show_alert=True)


@dp.chat_join_request()
async def channel_join_request_handler(request: ChatJoinRequest):
    required_username = settings.required_channel.lstrip("@").lower()
    request_username = (request.chat.username or "").lower()
    if required_username and request_username and request_username != required_username:
        return

    invite_link = request.invite_link.invite_link if request.invite_link else None
    expected_invite = (settings.required_channel_url or "").rstrip("/")
    actual_invite = (invite_link or "").rstrip("/")
    if settings.required_channel and expected_invite and actual_invite and actual_invite != expected_invite:
        return
    if expected_invite and not actual_invite and not settings.required_channel:
        logger.info("Join request without invite link recorded: user=%s chat=%s", request.from_user.id, request.chat.id)

    await record_channel_join_request(
        user_id=request.from_user.id,
        chat_id=request.chat.id,
        chat_username=request.chat.username,
        invite_link=invite_link,
    )
    await remember_required_channel(request.chat.id)
    await upsert_user(request.from_user.id, request.from_user.username, request.from_user.first_name)
    logger.info("Channel join request recorded: user=%s chat=%s", request.from_user.id, request.chat.id)


@dp.chat_member()
async def channel_member_update_handler(update: ChatMemberUpdated):
    user = update.new_chat_member.user
    if not user or user.is_bot:
        return

    subscription_access_cache.pop(user.id, None)
    join_request = await get_channel_join_request(user.id)
    if join_request and int(join_request["chat_id"]) != update.chat.id:
        return

    status = update.new_chat_member.status
    if status in ("left", "kicked"):
        if join_request:
            await update_channel_join_status(user.id, status)
        logger.info("Channel access revoked: user=%s chat=%s status=%s", user.id, update.chat.id, status)
    else:
        if join_request:
            await update_channel_join_status(user.id, "joined")
        else:
            await record_channel_member(user.id, update.chat.id, update.chat.username, "joined")
        await remember_required_channel(update.chat.id)
        logger.info("Channel access confirmed: user=%s chat=%s status=%s", user.id, update.chat.id, status)


def is_admin(user_id: int) -> bool:
    return user_id in settings.admin_ids


async def require_admin(target: Message | CallbackQuery) -> bool:
    if is_admin(target.from_user.id):
        return True
    text = "Доступ запрещен."
    if isinstance(target, CallbackQuery):
        await target.answer("Нет доступа.", show_alert=True)
        if target.message:
            await safe_edit(target.message, text)
    else:
        await target.answer(text)
    return False


def fmt_money(value: float, *, precision: int = 8) -> str:
    amount = format_number(value, precision)
    return f"${amount}" if settings.currency == "$" else f"{amount} {settings.currency}"


def fmt_money_compact(value: float) -> str:
    return fmt_money(value)


def payment_success_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="В меню", callback_data="payment_menu")],
    ])


async def send_payment_success(user_id: int, amount: float, balance: float, *, provider: str, partial: bool = False) -> None:
    partial_line = "\n<b>Тип:</b> частичная оплата" if partial else ""
    await bot.send_message(
        user_id,
        f"{ICON_SUCCESS} <b>Пополнение успешно</b>\n\n"
        f"<b>Способ:</b> {html.escape(provider)}{partial_line}\n"
        f"<b>Зачислено:</b> {fmt_money(amount)}\n"
        f"{ICON_COIN} <b>Текущий баланс:</b> {fmt_money(balance)}\n\n"
        "Спасибо за пополнение!",
        reply_markup=payment_success_kb(),
    )


def extract_custom_emoji_id(message: Message) -> str | None:
    for entity in message.entities or []:
        if entity.type == "custom_emoji" and entity.custom_emoji_id:
            return entity.custom_emoji_id
    text = message.text or ""
    match = re.search(r'emoji-id\\?=["\']?(\d+)', text)
    if match:
        return match.group(1)
    digits = re.sub(r"\D", "", text)
    return digits if len(digits) >= 10 else None


def _py_index_from_utf16_offset(text: str, offset: int) -> int:
    prefix = text.encode("utf-16-le")[: max(0, offset) * 2]
    return len(prefix.decode("utf-16-le", errors="ignore"))


def message_text_with_custom_emoji(message: Message) -> str:
    text = message.text or ""
    if not text or not message.entities:
        return text

    replacements: list[tuple[int, int, str]] = []
    for entity in message.entities:
        if entity.type != "custom_emoji" or not entity.custom_emoji_id:
            continue
        start = _py_index_from_utf16_offset(text, entity.offset)
        end = _py_index_from_utf16_offset(text, entity.offset + entity.length)
        label = html.escape(text[start:end] or "▫")
        replacements.append((start, end, f'<tg-emoji emoji-id="{entity.custom_emoji_id}">{label}</tg-emoji>'))

    for start, end, replacement in sorted(replacements, reverse=True):
        text = text[:start] + replacement + text[end:]
    return text


def topup_method_title(method: str) -> str:
    return {
        "ru": "Российская карта",
        "ua": "Украинская карта",
        "crypto": "Crypto Bot",
        "heleket": "Heleket",
    }.get(method, method)


def topup_method_icon(method: str) -> str:
    return {
        "ru": ICON_RU,
        "ua": ICON_UA,
        "crypto": ICON_CRYPTOPAY,
        "heleket": ICON_CRYPTO,
    }.get(method, "")


def topup_currency(method: str) -> str:
    return {"ru": "RUB", "ua": "UAH", "heleket": "USD"}.get(method, settings.cryptopay_fiat)


def topup_chat_id(method: str) -> int:
    return UA_TOPUP_CHAT_ID if method == "ua" else RU_TOPUP_CHAT_ID


async def get_usd_to_payment_rate(currency: str) -> tuple[float, str]:
    target_currency = currency.upper()
    if target_currency == "RUB":
        return settings.usd_to_rub_rate, "курс магазина"

    url = "https://open.er-api.com/v6/latest/USD"
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=8) as resp:
                data = await resp.json()
        rate = float((data.get("rates") or {}).get(target_currency) or 0)
        if rate > 0:
            return rate, "курс API"
    except Exception as exc:
        logger.warning("Could not fetch USD->%s rate, using fallback: %s", target_currency, exc)
    fallback = settings.usd_to_rub_rate if target_currency == "RUB" else settings.usd_to_uah_rate
    return float(fallback), "резервный курс"


async def get_usd_to_rub_display_rate() -> float:
    return settings.usd_to_rub_rate


async def fmt_price_with_rub(value: float, *, precision: int = 8) -> str:
    usd_value = float(value)
    rub_value = converted_amount_ceiling(usd_value, await get_usd_to_rub_display_rate())
    return f"{fmt_money(usd_value, precision=precision)} <i>(≈ {rub_value} ₽)</i>"


async def build_topup_quote(method: str, credit_amount: float) -> dict:
    payment_currency = topup_currency(method)
    rate, source = await get_usd_to_payment_rate(payment_currency)
    payment_amount = converted_amount_ceiling(credit_amount, rate)
    return {
        "credit_amount": credit_amount,
        "payment_amount": payment_amount,
        "payment_currency": payment_currency,
        "rate": rate,
        "rate_source": source,
    }


def manual_topup_requisites(method: str, quote: dict) -> str:
    credit_amount = float(quote["credit_amount"])
    payment_amount = float(quote["payment_amount"])
    payment_currency = str(quote["payment_currency"])
    method_title = "украинской" if method == "ua" else "российской"
    # Manual top-up has to work even when Telegram invalidates one of our
    # premium emoji documents. Use regular Unicode here, not <tg-emoji>.
    method_icon = "🇺🇦" if method == "ua" else "🇷🇺"
    payment_details = (
        "<b>ПриватБанк</b>\n<code>4731 2196 3733 7530</code>\n<b>Білик О</b>"
        if method == "ua"
        else "🏦 <b>Сбербанк</b>\nПо номеру телефона:\n<code>+79216521675</code>\n<b>Alexander Golovchanskiy</b>"
    )
    return (
        f"{method_icon} <b>Пополнение {method_title} картой</b>\n\n"
        f"<b>К зачислению:</b> {fmt_money(credit_amount)}\n"
        f"<b>К оплате:</b> {format_number(payment_amount, 2)} {payment_currency}\n"
        f"<b>Курс:</b> $1 = {format_number(quote['rate'])} {payment_currency}\n\n"
        f"{payment_details}\n\n"
        "⚠️ <b>ПОСЛЕ ОПЛАТЫ ОТПРАВЬТЕ ЧЕК В ФОРМАТЕ PDF ИЛИ СКРИНШОТ PDF-ФАЙЛА СЮДА!</b>"
    )

def user_profile_label(user) -> str:
    if user.username:
        return f"@{user.username}"
    name = " ".join(part for part in [user.first_name, user.last_name] if part)
    return name or str(user.id)


def user_profile_html(*, user_id: int, username: str | None, label: str) -> str:
    if username:
        return f"<a href=\"https://t.me/{html.escape(username)}\">{html.escape(label)}</a>"
    return html.escape(label)


def parse_referrer_id_from_start(text: str | None) -> int | None:
    parts = (text or "").strip().split(maxsplit=1)
    if len(parts) < 2:
        return None
    payload = parts[1].strip()
    match = re.fullmatch(r"ref_(\d{4,20})", payload)
    return int(match.group(1)) if match else None


async def get_bot_username() -> str:
    global bot_username_cache
    if bot_username_cache:
        return bot_username_cache
    me = await bot.get_me()
    bot_username_cache = me.username or ""
    return bot_username_cache


async def referral_link_for_user(user_id: int) -> str:
    username = await get_bot_username()
    if username:
        return f"https://t.me/{username}?start=ref_{user_id}"
    return f"ref_{user_id}"


async def process_referral_reward(product_id: int) -> None:
    reward = await award_referral_for_product(product_id, percent=REFERRAL_PERCENT)
    if not reward.get("ok"):
        return

    referrer_id = int(reward["referrer_id"])
    buyer_id = int(reward["buyer_id"])
    referrer_label = (
        f"@{reward['referrer_username']}"
        if reward.get("referrer_username")
        else reward.get("referrer_first_name") or str(referrer_id)
    )
    buyer_label = (
        f"@{reward['buyer_username']}"
        if reward.get("buyer_username")
        else reward.get("buyer_first_name") or str(buyer_id)
    )
    stats = await get_referral_stats(referrer_id)
    try:
        await bot.send_message(
            referrer_id,
            f"<b>Реферальное начисление</b>\n\n"
            f"Ваш приглашённый совершил покупку аккаунта.\n"
            f"Начислено к выводу: <b>{fmt_money(float(reward['reward_amount']))}</b>\n\n"
            f"{ICON_COIN} <b>Доступно к выводу:</b> {fmt_money(float(stats['pending_amount']))}",
        )
    except Exception as exc:
        logger.warning("Could not notify referrer %s: %s", referrer_id, exc)

    await log_purchase(
        "referral_reward",
        referrer_id=referrer_id,
        referrer_label=referrer_label,
        buyer_id=buyer_id,
        buyer_label=buyer_label,
        product_id=reward["product_id"],
        product_title=reward.get("product_title"),
        purchase_amount=reward["purchase_amount"],
        reward_amount=reward["reward_amount"],
        referrer_balance=stats["pending_amount"],
    )


def normalize_recipient_username(value: str) -> str | None:
    text = (value or "").strip()
    text = re.sub(r"^https?://t\.me/", "", text, flags=re.IGNORECASE).strip()
    text = text.lstrip("@").strip()
    if not re.fullmatch(r"[A-Za-z0-9_]{5,32}", text):
        return None
    return f"@{text}"


def api_recipient_username(recipient: str) -> str:
    return str(recipient or "").strip().lstrip("@")


def apifragment_configured() -> bool:
    return bool(settings.apifragment_token and settings.apifragment_api_base)


async def create_apifragment_task(*, order_id: int, service_type: str, recipient: str, quantity: int) -> tuple[str, str, dict]:
    if not apifragment_configured():
        raise RuntimeError("API token missing")
    endpoint = "stars" if service_type == "stars" else "premium"
    payload = {
        "username": api_recipient_username(recipient),
        "payment_method": settings.apifragment_payment_method,
        "idempotency_key": f"bot-service-{order_id}",
    }
    if service_type == "stars":
        payload["quantity"] = int(quantity)
    else:
        payload["months"] = int(quantity)
    url = f"{settings.apifragment_api_base.rstrip('/')}/{endpoint}"
    headers = {
        "Authorization": f"Bearer {settings.apifragment_token}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    timeout = aiohttp.ClientTimeout(total=30)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post(url, json=payload, headers=headers) as resp:
            body = await resp.text()
            if resp.status >= 400:
                raise RuntimeError(f"HTTP {resp.status}: {body[:1000]}")
            try:
                data = json.loads(body) if body else {}
            except Exception as exc:
                raise RuntimeError("Invalid JSON response") from exc
    if not isinstance(data, dict):
        raise RuntimeError("Invalid JSON response")
    task_id = str(data.get("task_id") or data.get("id") or "").strip()
    if not task_id:
        raise RuntimeError("Task id missing")
    status = str(data.get("status") or "accepted")
    return task_id, status, data


async def finalize_service_order_via_api(*, order_id: int, service_type: str, service_label: str, recipient: str, quantity: int, user, amount: float) -> tuple[bool, str, float | None, str | None, str | None]:
    try:
        task_id, task_status, _payload = await create_apifragment_task(
            order_id=order_id,
            service_type=service_type,
            recipient=recipient,
            quantity=quantity,
        )
    except Exception as exc:
        error = str(exc) or type(exc).__name__
        await mark_service_order_for_review(order_id, error)
        logger.exception("API Fragment order #%s failed: %s", order_id, error)
        await log_purchase(
            "admin_action",
            action=f"API Fragment ошибка заказа #{order_id}: {error}",
            admin_id="system",
        )
        order = await get_service_order(order_id)
        for admin_id in settings.admin_ids:
            try:
                await bot.send_message(
                    admin_id,
                    "<b>Заказ требует проверки у поставщика</b>\n\n"
                    + service_order_caption_from_row(order)
                    + f"\n\nОшибка: <code>{html.escape(error[:500])}</code>\n"
                    "Проверьте заказ у поставщика до выдачи или возврата.",
                    reply_markup=service_order_review_kb(order_id, order["username"]),
                )
            except Exception:
                logger.exception("Could not notify admin %s about uncertain order #%s", admin_id, order_id)
        return False, error, None, None, None

    await mark_service_order_external_success(
        order_id,
        provider="apifragment",
        task_id=task_id,
        external_status=task_status,
    )
    await log_purchase(
        "admin_action",
        action=(
            f"Успешная покупка Stars/Premium #{order_id}: {service_label}, "
            f"получатель {recipient}, сумма {fmt_money(amount)}, task {task_id}, status {task_status}"
        ),
        admin_id="system",
    )
    return True, "ok", None, task_id, task_status

def premium_service_label(months: int) -> str:
    return f"Premium на {premium_period_label(months)}"


def premium_period_label(months: int) -> str:
    if months == 12:
        return "1 год"
    if months in {3, 4}:
        return f"{months} месяца"
    return f"{months} месяцев"


def service_order_caption_from_row(order) -> str:
    username = order["username"] or ""
    first_name = order["first_name"] or ""
    profile_name = f"@{username}" if username else (first_name or str(order["user_id"]))
    status_map = {
        "pending": "ожидает выдачи",
        "delivered": "выдано",
        "rejected": "отказано",
    }
    return (
        f"<b>Заявка на выдачу #{order['order_id']}</b>\n\n"
        f"<b>Услуга:</b> {html.escape(order['service_label'])}\n"
        f"<b>Получатель:</b> <code>{html.escape(order['recipient'])}</code>\n"
        f"<b>Сумма:</b> {fmt_money(float(order['amount']))}\n\n"
        f"<b>Клиент:</b> {user_profile_html(user_id=int(order['user_id']), username=username or None, label=profile_name)}\n"
        f"<b>User ID:</b> <code>{order['user_id']}</code>\n"
        f"<b>Статус:</b> {status_map.get(order['status'], html.escape(order['status']))}"
    )


async def send_service_order_log(
    *,
    order_id: int,
    user,
    service_label: str,
    recipient: str,
    amount: float,
    new_balance: float,
) -> None:
    username = user.username or None
    profile_label = user_profile_label(user)
    text = (
        f"<b>Заявка на выдачу #{order_id}</b>\n\n"
        f"<b>Услуга:</b> {html.escape(service_label)}\n"
        f"<b>Получатель:</b> <code>{html.escape(recipient)}</code>\n"
        f"<b>Сумма:</b> {fmt_money(amount)}\n\n"
        f"<b>Клиент:</b> {user_profile_html(user_id=user.id, username=username, label=profile_label)}\n"
        f"<b>User ID:</b> <code>{user.id}</code>\n"
        f"<b>Баланс после списания:</b> {fmt_money(new_balance)}\n\n"
        "Статус: ожидает выдачи."
    )
    await bot.send_message(LOG_CHANNEL_ID, text, reply_markup=service_order_review_kb(order_id, username))


def topup_request_caption(request_id: int, *, user, method: str, payment_amount: float, currency: str, credit_amount: float) -> str:
    profile_label = user_profile_label(user)
    return (
        f"<b>Заявка на пополнение #{request_id}</b>\n\n"
        f"Метод: {topup_method_icon(method)} <b>{html.escape(topup_method_title(method))}</b>\n"
        f"<b>К оплате:</b> {format_number(payment_amount, 2)} {html.escape(currency)}\n"
        f"<b>К зачислению:</b> {fmt_money(credit_amount)}\n"
        f"Пользователь: {user_profile_html(user_id=user.id, username=user.username, label=profile_label)}\n"
        f"User ID: <code>{user.id}</code>\n\n"
        "Проверьте чек и выберите действие."
    )


def topup_request_caption_from_row(request) -> str:
    username = request["username"] or ""
    first_name = request["first_name"] or ""
    profile_name = f"@{username}" if username else (first_name or str(request["user_id"]))
    return (
        f"<b>Заявка на пополнение #{request['request_id']}</b>\n\n"
        f"Метод: {topup_method_icon(request['method'])} <b>{html.escape(topup_method_title(request['method']))}</b>\n"
        f"<b>К оплате:</b> {format_number(request['amount'], 2)} {html.escape(request['currency'])}\n"
        f"<b>К зачислению:</b> {fmt_money(float(request['credit_amount'] or request['amount']))}\n"
        f"Пользователь: {user_profile_html(user_id=int(request['user_id']), username=username or None, label=profile_name)}\n"
        f"User ID: <code>{request['user_id']}</code>\n\n"
        "Проверьте чек и выберите действие."
    )


def referral_withdrawal_caption(withdrawal: dict, rewards: list) -> str:
    request = withdrawal["withdrawal"]
    username = request["username"] or ""
    first_name = request["first_name"] or ""
    profile_name = f"@{username}" if username else (first_name or str(request["user_id"]))
    lines = []
    for idx, reward in enumerate(rewards[:20], 1):
        buyer = f"@{reward['buyer_username']}" if reward["buyer_username"] else (reward["buyer_first_name"] or str(reward["buyer_id"]))
        title = str(reward["product_title"] or "товар")[:32]
        phone = str(reward["phone"] or "—")
        lines.append(
            f"{idx}. {buyer} | #{reward['product_id']} | {title} | {phone} | "
            f"{float(reward['purchase_amount']):.2f} -> {float(reward['reward_amount']):.2f}"
        )
    if len(rewards) > 20:
        lines.append(f"...и ещё {len(rewards) - 20}")
    history = "\n".join(lines) or "История пустая"
    return (
        f"<b>Заявка на вывод реферальных #{request['withdrawal_id']}</b>\n\n"
        f"<b>Пользователь:</b> {user_profile_html(user_id=int(request['user_id']), username=username or None, label=profile_name)}\n"
        f"<b>User ID:</b> <code>{request['user_id']}</code>\n"
        f"<b>Сумма:</b> {fmt_money(float(request['amount']))}\n"
        f"<b>Начислений:</b> {len(rewards)}\n"
        f"<b>Статус:</b> {html.escape(str(request['status']))}\n\n"
        f"<b>История:</b>\n<pre>{html.escape(history)}</pre>"
    )


async def send_referral_withdrawal_log(withdrawal_id: int) -> None:
    data = await get_referral_withdrawal(withdrawal_id)
    if not data:
        return
    request = data["withdrawal"]
    text = referral_withdrawal_caption(data, data["rewards"])
    chat_id = LOG_CHANNEL_ID or settings.primary_admin_id
    await bot.send_message(
        chat_id,
        text,
        reply_markup=referral_withdraw_review_kb(withdrawal_id, request["username"]),
    )


async def can_review_topup(query: CallbackQuery) -> bool:
    chat_id = query.message.chat.id if query.message and query.message.chat else None
    if chat_id == LOG_CHANNEL_ID:
        return is_admin(query.from_user.id)
    if is_admin(query.from_user.id):
        return True
    return chat_id in {RU_TOPUP_CHAT_ID, UA_TOPUP_CHAT_ID} and await is_topup_reviewer(query.from_user.id)


async def build_drops_rows() -> list[list[InlineKeyboardButton]]:
    rows = []
    reviewers = await list_topup_reviewers()
    for row in reviewers:
        label = row["username"] or row["first_name"] or str(row["user_id"])
        if row["username"]:
            label = f"@{label}"
        rows.append([InlineKeyboardButton(text=f"{label} ({row['user_id']})", callback_data=f"drops_user:{row['user_id']}")])
    if not rows:
        rows.append([InlineKeyboardButton(text="Список пуст", callback_data="noop")])
    return rows


async def log_purchase(event_type: str, **data) -> None:
    """Логирует события покупок на канал"""
    buyer_id = data.get("user_id") or data.get("buyer_id")
    buyer = await get_user(int(buyer_id)) if str(buyer_id or "").isdigit() else None
    buyer_username = buyer["username"] if buyer and buyer["username"] else None
    now_text = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
    product_id = data.get("product_id") or "—"
    product_title = html.escape(str(data.get("product_title") or "—"))
    phone = html.escape(str(data.get("phone") or "—"))
    account_name = html.escape(str(data.get("account_name") or "—"))
    country = html.escape(str(data.get("country") or "—"))
    price = fmt_money(float(data.get("price", 0) or 0))
    telegram_id = data.get("telegram_id") or "—"
    username = html.escape(str(data.get("username") or "—"))
    error_text = html.escape(str(data.get("error") or "Unknown error"))
    referrer_id = data.get("referrer_id") or "—"
    referrer_label = html.escape(str(data.get("referrer_label") or referrer_id))
    referral_buyer_id = data.get("buyer_id") or "—"
    referral_buyer_label = html.escape(str(data.get("buyer_label") or referral_buyer_id))
    purchase_amount = fmt_money(float(data.get("purchase_amount", 0) or 0))
    reward_amount = fmt_money(float(data.get("reward_amount", 0) or 0))
    referrer_balance = fmt_money(float(data.get("referrer_balance", 0) or 0))

    product_info = (
        f"🆔 <b>ID товара:</b> <code>#{product_id}</code>\n"
        f"🏷 <b>Товар:</b> <code>{product_title}</code>\n"
        f"🌐 <b>Страна:</b> {country}\n"
        f"📱 <b>Номер:</b> <code>{phone}</code>\n"
        f"👤 <b>Аккаунт:</b> {account_name}\n"
        f"🪪 <b>TG ID:</b> <code>{telegram_id}</code>\n"
        f"🔗 <b>Username:</b> <code>{username}</code>"
    )
    if buyer:
        buyer_label = f"@{buyer['username']}" if buyer["username"] else (buyer["first_name"] or "без username")
        buyer_info = (
            f"👤 <b>Покупатель:</b> {user_profile_html(user_id=int(buyer['user_id']), username=buyer_username, label=buyer_label)}\n"
            f"🆔 <b>User ID:</b> <code>{buyer['user_id']}</code>\n"
            f"{ICON_COIN} <b>Баланс:</b> {fmt_money(float(buyer['balance']))}"
        )
    elif buyer_id:
        buyer_info = f"👤 <b>Покупатель:</b> <code>{buyer_id}</code>"
    else:
        buyer_info = "👤 <b>Покупатель:</b> N/A"

    messages = {
        "purchase_opened": (
            f"🛒 <b>НОВАЯ ПОКУПКА</b>\n\n"
            f"{product_info}\n\n"
            f"{ICON_COIN} <b>Цена:</b> {price}\n\n"
            f"{buyer_info}\n\n"
            f"⏰ <b>Время:</b> {now_text}"
        ),
        "code_sent": (
            f"{ICON_KEYBOARD} <b>K0D ПОЛУЧЕН</b>\n\n"
            f"{product_info}\n\n"
            "Код передан покупателю. Содержимое кода не журналируется.\n\n"
            f"{buyer_info}\n\n"
            f"⏰ <b>Время:</b> {now_text}"
        ),
        "purchase_successful": (
            f"{ICON_SUCCESS} <b>ПОКУПКА ОФОРМЛЕНА</b>\n\n"
            f"{product_info}\n\n"
            f"{buyer_info}\n\n"
            f"{ICON_COIN} <b>Цена:</b> {price}\n"
            f"⏰ <b>Время:</b> {now_text}"
        ),
        "purchase_timeout": (
            f"⏰ <b>Товар возвращён в каталог</b>\n\n"
            f"{product_info}\n\n"
            f"{buyer_info}\n\n"
            f"⏱ <b>Причина:</b> не выполнен вход в течение 15 минут\n"
            f"⏰ <b>Время:</b> {now_text}"
        ),
        "purchase_error": (
            f"{ICON_BLOCK} <b>ОШИБКА ПОЛУЧЕНИЯ K0DА</b>\n\n"
            f"{product_info}\n\n"
            f"{buyer_info}\n\n"
            f"⚠️ <b>Ошибка:</b>\n<code>{error_text}</code>\n"
            f"⏰ <b>Время:</b> {now_text}"
        ),
        "purchase_auto_detected": (
            f"{ICON_AUTO_SPARKLE} <b>ВХОД ОБНАРУЖЕН</b>\n\n"
            f"{product_info}\n\n"
            f"{buyer_info}\n\n"
            f"{ICON_COIN} <b>Цена:</b> {price}\n"
            f"🌐 <b>Способ:</b> автоматическая проверка входа\n"
            f"⏰ <b>Время:</b> {now_text}"
        ),
        "referral_reward": (
            f"<b>РЕФЕРАЛЬНОЕ НАЧИСЛЕНИЕ</b>\n\n"
            f"👤 <b>Рефер:</b> {referrer_label}\n"
            f"🆔 <b>Ref ID:</b> <code>{referrer_id}</code>\n\n"
            f"👤 <b>Покупатель:</b> {referral_buyer_label}\n"
            f"🆔 <b>Buyer ID:</b> <code>{referral_buyer_id}</code>\n\n"
            f"🆔 <b>ID товара:</b> <code>#{product_id}</code>\n"
            f"🏷 <b>Товар:</b> <code>{product_title}</code>\n\n"
            f"{ICON_COIN} <b>Сумма покупки:</b> {purchase_amount}\n"
            f"{ICON_COIN} <b>Бонус:</b> {reward_amount}\n"
            f"{ICON_COIN} <b>Доступно к выводу:</b> {referrer_balance}\n"
            f"⏰ <b>Время:</b> {now_text}"
        ),
        "new_user": (
            f"👤 <b>НОВЫЙ ПОЛЬЗОВАТЕЛЬ</b>\n\n"
            f"🆔 ID: <code>{data.get('user_id', 'N/A')}</code>\n"
            f"👤 Username: {('@' + data['username']) if data.get('username') else '—'}\n"
            f"📝 Имя: {data.get('first_name', '—')}\n"
            f"📝 Фамилия: {data.get('last_name', '—')}\n"
            f"🌐 Язык: <code>{data.get('language_code', '—')}</code>\n"
            f"🌟 Premium: {'Да' if data.get('is_premium') else 'Нет'}\n"
            f"⏰ Время: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        ),
        "admin_action": (
            f"🛠 <b>АДМИН-ДЕЙСТВИЕ</b>\n\n"
            f"👤 Админ: <code>{data.get('admin_id', 'N/A')}</code>\n"
            f"📝 Действие: {html.escape(str(data.get('action', 'N/A')))}\n"
            f"⏰ Время: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        ),
        "admin_topup": (
            f"💸 <b>ПОПОЛНЕНИЕ ОТ АДМИНА</b>\n\n"
            f"👤 Пользователь: <code>{data.get('user_id', 'N/A')}</code>\n"
            f"🛠 Админ: <code>{data.get('admin_id', 'N/A')}</code>\n"
            f"➕ <b>Сумма:</b> {fmt_money(float(data.get('amount', 0) or 0))}\n"
            f"⏰ Время: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        ),
        "crypto_topup": (
            f"💳 <b>CRYPTO PAY ПОПОЛНЕНИЕ</b>\n\n"
            f"👤 Пользователь: <code>{data.get('user_id', 'N/A')}</code>\n"
            f"🧾 Invoice: <code>{data.get('invoice_id', 'N/A')}</code>\n"
            f"➕ <b>Сумма:</b> {fmt_money(float(data.get('amount', 0) or 0))}\n"
            f"⏰ Время: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        ),
    }
    text = messages.get(event_type, "")
    if text:
        try:
            reply_markup = None
            if buyer_username:
                reply_markup = InlineKeyboardMarkup(
                    inline_keyboard=[[InlineKeyboardButton(text="Открыть профиль", url=f"https://t.me/{buyer_username}")]]
                )
            await bot.send_message(LOG_CHANNEL_ID, text, reply_markup=reply_markup)
        except Exception as e:
            logger.error(f"Не смог залогировать {event_type}: {e}")


async def create_full_database_excel() -> str:
    """Создает Excel файл с полной экспортом БД: юзеры, их покупки и товары"""
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
    except ImportError:
        logger.error("openpyxl не установлен. Установи: pip install openpyxl")
        return None
    
    users_data = await get_all_users_with_purchases()
    
    if not users_data:
        return None
    
    # Создаем рабочую книгу
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Статистика пользователей"
    
    # Заголовки
    headers = ["№", "User ID", "Ник", "Имя", "Дата присоединения", "Баланс", "Кол-во покупок", "ID товаров"]
    ws.append(headers)
    
    # Форматирование заголовков
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    
    for cell in ws[1]:
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    
    # Заполняем данные
    for idx, row in enumerate(users_data, 1):
        user_id = row["user_id"]
        username = row["username"] or "—"
        first_name = row["first_name"] or "—"
        joined_at = row["joined_at"][:10] if row["joined_at"] else "—"
        balance = row["balance"]
        purchase_count = row["purchase_count"] or 0
        product_ids = row["product_ids"] or "—"
        
        ws.append([idx, user_id, username, first_name, joined_at, f"{balance:.2f}", purchase_count, product_ids])
    
    # Ширина колонок
    ws.column_dimensions["A"].width = 5
    ws.column_dimensions["B"].width = 15
    ws.column_dimensions["C"].width = 20
    ws.column_dimensions["D"].width = 20
    ws.column_dimensions["E"].width = 18
    ws.column_dimensions["F"].width = 12
    ws.column_dimensions["G"].width = 15
    ws.column_dimensions["H"].width = 25
    
    # Центрирование
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=1, max_col=8):
        for cell in row:
            cell.alignment = Alignment(horizontal="center", vertical="center")
    
    # Сохраняем в файл
    filepath = f"data/database_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    wb.save(filepath)
    
    return filepath


def related_session_files(session_path: str | Path) -> set[Path]:
    path = Path(session_path).resolve()
    base = str(path)
    if base.endswith(".session"):
        base = base[:-8]
    return {Path(f"{stem}{suffix}").resolve() for stem in (base, base + '.telethon')
            for suffix in (".session", ".session-journal", ".session-wal", ".session-shm")}


def discard_session_files(session_path: str | Path) -> None:
    for path in related_session_files(session_path):
        if path.exists():
            try:
                path.unlink()
            except Exception:
                logger.warning("Could not remove rejected session file: %s", path)


async def scan_session_files() -> dict:
    db_paths = [Path(path).resolve() for path in await list_product_session_paths()]
    protected_files: set[Path] = set()
    for path in db_paths:
        protected_files.update(related_session_files(path))

    scan_roots = [ROOT_DIR / "sessions", SESSIONS_DIR, ROOT_DIR / "data" / "runtime"]
    all_files: set[Path] = set()
    for root in scan_roots:
        if not root.exists():
            continue
        for pattern in ("*.session", "*.session-journal", "*.session-wal", "*.session-shm"):
            all_files.update(path.resolve() for path in root.rglob(pattern) if path.is_file())

    orphan_files = sorted(path for path in all_files if path not in protected_files)
    protected_existing = sorted(path for path in all_files if path in protected_files)
    return {
        "total_files": len(all_files),
        "protected_files": len(protected_existing),
        "orphan_files": orphan_files,
        "orphan_size": sum(path.stat().st_size for path in orphan_files if path.exists()),
        "db_paths": len(db_paths),
    }


def get_home_banner_file_id() -> str:
    try:
        return HOME_BANNER_FILE_ID_PATH.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return ""
    except Exception:
        logger.warning("Could not read home banner file_id", exc_info=True)
        return ""


def save_home_banner_file_id(file_id: str) -> None:
    if not file_id:
        return
    try:
        HOME_BANNER_FILE_ID_PATH.write_text(file_id, encoding="utf-8")
    except Exception:
        logger.warning("Could not save home banner file_id", exc_info=True)


async def send_home_banner(message: Message, text: str, reply_markup=None) -> Message:
    if not HOME_BANNER_PATH.exists():
        return await message.answer(text, reply_markup=reply_markup)

    cached_file_id = get_home_banner_file_id()
    photo = cached_file_id or FSInputFile(HOME_BANNER_PATH)
    try:
        sent = await message.answer_photo(photo=photo, caption=text, reply_markup=reply_markup)
    except TelegramBadRequest:
        if cached_file_id:
            try:
                HOME_BANNER_FILE_ID_PATH.unlink(missing_ok=True)
            except Exception:
                pass
            sent = await message.answer_photo(photo=FSInputFile(HOME_BANNER_PATH), caption=text, reply_markup=reply_markup)
        else:
            raise

    if sent.photo:
        save_home_banner_file_id(sent.photo[-1].file_id)
    return sent


async def delete_message_quietly(message: Message) -> None:
    try:
        await message.delete()
    except TelegramAPIError:
        pass


async def show_home_banner_from_callback(query: CallbackQuery, text: str, reply_markup=None) -> None:
    if query.message.photo:
        try:
            await query.message.edit_caption(caption=text, reply_markup=reply_markup)
        except TelegramBadRequest as exc:
            if "message is not modified" not in str(exc).lower():
                raise
        return
    await send_home_banner(query.message, text, reply_markup)
    asyncio.create_task(delete_message_quietly(query.message))


async def safe_edit(message: Message, text: str, reply_markup=None) -> None:
    try:
        if message.photo or message.document or message.video or message.animation:
            await message.answer(text, reply_markup=reply_markup)
            asyncio.create_task(delete_message_quietly(message))
        else:
            await message.edit_text(text, reply_markup=reply_markup)
    except TelegramBadRequest as exc:
        if "message is not modified" in str(exc).lower():
            return
        await message.answer(text, reply_markup=reply_markup)


async def edit_review_message(message: Message, text: str, reply_markup=None) -> None:
    try:
        if message.photo or message.document:
            await message.edit_caption(caption=text, reply_markup=reply_markup)
        else:
            await message.edit_text(text, reply_markup=reply_markup)
    except TelegramBadRequest as exc:
        if "message is not modified" in str(exc).lower():
            return
        raise


async def ensure_known_user(message_or_query: Message | CallbackQuery) -> bool:
    user = message_or_query.from_user
    now = time.monotonic()
    if recent_user_touches.get(user.id, 0.0) > now:
        return False

    existing = await get_user(user.id)
    await upsert_user(user.id, user.username, user.first_name)
    recent_user_touches[user.id] = now + USER_TOUCH_CACHE_TTL
    if len(recent_user_touches) > 5000:
        for cached_user_id, expires_at in list(recent_user_touches.items()):
            if expires_at <= now:
                recent_user_touches.pop(cached_user_id, None)

    if not existing:
        await log_purchase("new_user",
            user_id=user.id,
            username=user.username,
            first_name=user.first_name,
            last_name=user.last_name,
            language_code=user.language_code,
            is_premium=user.is_premium
        )
    return not bool(existing)


TG_EMOJI_TAG_RE = re.compile(
    r'<tg-emoji\s+emoji-id=\\?["\']?(\d+)\\?["\']?\s*>(.*?)</tg-emoji>',
    re.IGNORECASE | re.DOTALL,
)


def render_description_html(value: str | None) -> str:
    text = str(value or "")
    if not text:
        return ""
    if text.startswith(HTML_DESCRIPTION_PREFIX):
        return text[len(HTML_DESCRIPTION_PREFIX):]

    placeholders: dict[str, str] = {}

    def keep_tg_emoji(match: re.Match[str]) -> str:
        token = f"__TG_EMOJI_{len(placeholders)}__"
        emoji_id = match.group(1)
        label = html.escape(re.sub(r"<[^>]*>", "", match.group(2)).strip()[:8] or "▫")
        placeholders[token] = f'<tg-emoji emoji-id="{emoji_id}">{label}</tg-emoji>'
        return token

    rendered = html.escape(TG_EMOJI_TAG_RE.sub(keep_tg_emoji, text))
    for token, tag in placeholders.items():
        rendered = rendered.replace(token, tag)
    return rendered


def product_public_text(product) -> str:
    # Вариант 1: Очень минимальный
    # return (
    #     f"<b>{html.escape(product['title'])}</b>\n"
    #     f"{fmt_money(float(product['price']))} | {html.escape(product['country'])}"
    # )
    
    # Вариант 2: Нормальный (текущий)
    description = product['description']
    desc_html = description_card_html(render_description_html(description))
    return (
        f"{ICON_TAG} <b>{render_description_html(product['title'])}</b>\n\n"
        f"{ICON_COUNTRY} <b>Страна:</b> {html.escape(product['country'])}\n"
        f"{ICON_COIN} <b>Цена:</b> {fmt_money(float(product['price']))}"
        f"{desc_html}"
    )
    
    # Вариант 3: Минимальный с делителем
    # return (
    #     f"<b>{html.escape(product['title'])}</b>\n"
    #     f"─ ─ ─ ─ ─\n"
    #     f"Страна: {html.escape(product['country'])} | "
    #     f"Цена: {fmt_money(float(product['price']))}\n\n"
    #     f"{html.escape(product['description'] or '')}"
    # )


OUT_OF_STOCK_LABEL = '<tg-emoji emoji-id="5872988737826197458">⛔️</tg-emoji> <b>Нет в наличии</b>'


def stock_display_html(stock_count: object) -> str:
    count = int(stock_count or 0)
    return str(count) if count > 0 else OUT_OF_STOCK_LABEL


async def product_group_public_text(group, *, in_cart_count: int | None = None, available_to_add: int | None = None) -> str:
    description = group["description"]
    desc_html = description_card_html(render_description_html(description))
    cart_text = ""
    if in_cart_count is not None and available_to_add is not None and int(in_cart_count) > 0:
        cart_text = f"\n<b>В корзине:</b> {int(in_cart_count)}"
    return (
        f"{ICON_TAG} <b>{render_description_html(group['title'])}</b>\n\n"
        f"{ICON_COUNTRY} <b>Страна:</b> {html.escape(group['country'])}\n"
        f"{ICON_COIN} <b>Цена:</b> {await fmt_price_with_rub(float(group['price']))}"
        f"{desc_html}\n\n"
        f"<b>В наличии:</b> {stock_display_html(group['stock_count'])}"
        f"{cart_text}"
    )


def product_admin_status(status: object) -> str:
    return {
        "available": "in stock",
        "stock": "in stock",
        "sold": "sold",
        "dead": "error",
        "error": "error",
        "waiting_code": "error",
        "verifying": "error",
        "removed": "error",
    }.get(str(status or ""), "error")


def format_moscow_datetime(value: object) -> str:
    parsed = parse_iso_datetime(str(value) if value else None)
    if not parsed:
        return "—"
    moscow_tz = timezone(timedelta(hours=3))
    return parsed.astimezone(moscow_tz).strftime("%d.%m.%Y %H:%M МСК")


def product_admin_text(product) -> str:
    status = str(product['status'] or '')
    account_name = html.escape(product['first_name'] or '—')
    username = html.escape(product['username'] or '—')
    description = render_description_html(product['description']) or '—'
    text = (
        f"<b>ID товара:</b> <code>{product['product_id']}</code>\n"
        f"<b>Название:</b> {render_description_html(product['title'])}\n"
        f"<b>Страна:</b> {html.escape(product['country'])}\n"
        f"<b>Цена:</b> {fmt_money(float(product['price']))}\n\n"
        "<blockquote>"
        f"<b>Ник:</b> {account_name}\n"
        f"<b>Номер:</b> <code>{html.escape(product['phone'] or '—')}</code>\n"
        f"<b>TG ID:</b> <code>{product['telegram_id'] or '—'}</code>\n"
        f"<b>Username:</b> {username}"
        "</blockquote>\n\n"
        "<blockquote>"
        f"<b>2FA:</b> {html.escape(product['twofa_password'] or '—')}\n"
        f"<b>Заметка:</b> {html.escape(product['extra_code'] or '—')}\n"
        f"<b>Описание:</b> {description}"
        "</blockquote>\n\n"
        f"<b>Статус:</b> {product_admin_status(status)}"
    )
    if status == "sold":
        text += (
            f"\n<b>Покупатель:</b> <code>{product['sold_to'] or '—'}</code>"
            f"\n<b>Дата продажи:</b> {format_moscow_datetime(product['sold_at'])}"
        )
    return text

def product_group_admin_text(group) -> str:
    description = render_description_html(group["description"] or "")
    text = (
        f"<b>{render_description_html(group['title'])}</b>\n\n"
        f"<b>Страна:</b> {html.escape(group['country'])}\n"
        f"<b>Цена:</b> {fmt_money(float(group['price']))}\n"
        f"<b>В наличии:</b> {int(group['stock_count'] or 0)} аккаунтов"
    )
    if description:
        text += f"\n\n<b>Описание</b>\n{description}"
    return text

def has_server_session(product) -> bool:
    session_path = (product["session_path"] if product else "") or ""
    return bool(session_path.strip()) and session_path != "pending"


def product_session_file(product) -> Path | None:
    if not has_server_session(product):
        return None
    session_file = Path(product["session_path"])
    return session_file if session_file.exists() else None


async def get_owned_sold_product(user_id: int, product_id: int):
    async with get_db_conn() as db:
        async with db.execute(
            """
            SELECT pr.*, p.purchase_id, p.batch_id,
                   p.code_fetched_at AS purchase_code_fetched_at,
                   p.session_downloaded_at, p.tdata_downloaded_at,
                   p.shop_session_terminated_at
            FROM purchases p
            JOIN products pr ON pr.product_id = p.product_id
            WHERE p.user_id = ? AND p.product_id = ?
            ORDER BY p.purchase_id DESC
            LIMIT 1
            """,
            (user_id, product_id),
        ) as cursor:
            product = await cursor.fetchone()
    if not product:
        return None
    if int(product["sold_to"] or 0) != user_id or product["status"] != "sold":
        return None
    return product


async def batch_purchase_neighbors(user_id: int, batch_id: str | None, purchase_id: int) -> tuple[int | None, int | None]:
    """Return adjacent purchases inside one multi-account order."""
    if not batch_id:
        return None, None
    purchases = await list_user_batch_purchases(user_id, batch_id)
    ids = [int(item["purchase_id"]) for item in purchases]
    try:
        index = ids.index(int(purchase_id))
    except ValueError:
        return None, None
    return (
        ids[index - 1] if index > 0 else None,
        ids[index + 1] if index + 1 < len(ids) else None,
    )


async def notify_dead_product_to_admins(product, error: str, context: str) -> None:
    def present(value: object) -> str:
        text_value = str(value or "").strip()
        return html.escape(text_value) if text_value else "отсутствует"

    session_path = str(product["session_path"] or "").strip()
    session_text = present(session_path)
    twofa_text = "есть" if str(product["twofa_password"] or "").strip() else "отсутствует"
    username_raw = str(product["username"] or "").strip()
    username_text = f"@{html.escape(username_raw)}" if username_raw else "отсутствует"
    text = (
        f"{ICON_NOTICE} <b>Мёртвый аккаунт при выдаче</b>\n\n"
        f"<b>Контекст:</b> {html.escape(context)}\n"
        f"<b>ID:</b> <code>{product['product_id']}</code>\n"
        f"<b>Товар:</b> {present(product['title'])}\n"
        f"<b>Страна:</b> {present(product['country'])}\n"
        f"<b>Цена:</b> {fmt_money(float(product['price'] or 0))}\n"
        f"<b>Статус до снятия:</b> {present(product['status'])}\n"
        f"<b>Телефон:</b> <code>{present(product['phone'])}</code>\n"
        f"<b>Telegram ID:</b> <code>{present(product['telegram_id'])}</code>\n"
        f"<b>Username:</b> {username_text}\n"
        f"<b>Имя:</b> {present(product['first_name'])}\n"
        f"<b>2FA:</b> {twofa_text}\n"
        f"<b>Session:</b> <code>{session_text}</code>\n\n"
        f"<b>Ошибка проверки:</b>\n<code>{html.escape(str(error or 'unknown'))}</code>"
    )
    for admin_id in settings.admin_ids:
        try:
            await bot.send_message(admin_id, text)
        except Exception:
            logger.exception("Could not notify admin %s about dead product #%s", admin_id, product["product_id"])


async def verify_product_alive_for_sale(product, *, context: str) -> str:
    product_id = int(product["product_id"])
    try:
        result = await session_manager.verify_account_alive(product_id, force=False)
    except SessionHandedOffError:
        logger.warning("Sale check blocked for handed-off authorization | product=%s", product_id)
        return "retry"
    if result.get("alive"):
        await update_product_info(
            product_id,
            phone=result.get("phone") or product["phone"] or "",
            telegram_id=result.get("user_id") or product["telegram_id"],
            username=result.get("username") or product["username"] or "",
            first_name=result.get("first_name") or product["first_name"] or "",
        )
        return "alive"
    error = result.get("error", "Неизвестная ошибка")
    if not (result.get("dead") or result.get("frozen")):
        logger.warning("Temporary product verification failure for #%s: %s", product_id, error)
        return "retry"
    if await mark_available_product_dead(product_id, checked_at=result.get("checked_at")):
        await notify_dead_product_to_admins(product, error, context)
        return "dead"
    return "retry"


async def count_user_cart_in_department(user_id: int, sample_product_id: int) -> int:
    if sample_product_id < 0:
        group = await get_product_department(sample_product_id)
        if not group:
            return 0
        country = group["country"]
        title = group["title"]
        price = float(group["price"])
    else:
        country = title = None
        price = 0.0
    async with get_db_conn() as db:
        if sample_product_id >= 0:
            async with db.execute(
                """
                SELECT country, title, price
                FROM products p
                WHERE p.product_id = ?
                  AND p.status != 'removed'
                """,
                (sample_product_id,),
            ) as cursor:
                sample = await cursor.fetchone()
            if not sample:
                return 0
            country = sample["country"]
            title = sample["title"]
            price = float(sample["price"])
        async with db.execute(
            """
            SELECT COUNT(*) AS total
            FROM cart_items c
            JOIN products p ON p.product_id = c.product_id
            WHERE c.user_id = ?
              AND p.status = 'available'
              AND p.country = ?
              AND p.title = ?
              AND p.price = ?
            """,
            (user_id, country, title, price),
        ) as cursor:
            row = await cursor.fetchone()
        return int(row["total"]) if row else 0


async def get_department_cart_capacity(user_id: int, sample_product_id: int) -> tuple[int, int, int]:
    stock = await count_available_products_in_department(sample_product_id)
    in_cart = await count_user_cart_in_department(user_id, sample_product_id)
    return stock, in_cart, max(0, stock - in_cart)


def zip_directory(source_dir: Path, archive_path: Path) -> None:
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in source_dir.rglob("*"):
            if path.is_file():
                archive.write(path, path.relative_to(source_dir.parent))


def account_metadata_paths(session_file: str | Path) -> tuple[Path, Path]:
    path = Path(session_file)
    return path.with_suffix(".json"), path.with_name(f"{path.stem}.original.json")


def normalize_account_metadata(raw: dict | None, session_name: str, twofa_password: str = "") -> dict:
    return normalize_metadata(raw, session_name, twofa_password, settings=settings)


def metadata_match_keys(metadata: dict, original_name: str = "") -> set[str]:
    from .account_archive import json_keys
    keys: set[str] = json_keys(original_name, metadata)
    for value in (original_name, metadata.get("session_file"), metadata.get("session_filename"), metadata.get("session")):
        if value:
            name = Path(str(value)).name.lower()
            keys.add(name)
            keys.add(Path(name).stem)
    for field in ("phone", "user_id", "telegram_id", "username"):
        value = str(metadata.get(field) or "").strip().lower().lstrip("@")
        if value:
            keys.add(f"{field}:{value}")
    return keys


def session_match_keys(session_path: str | Path, original_name: str = "", account: dict | None = None) -> set[str]:
    from .account_archive import match_keys
    keys: set[str] = match_keys(original_name or session_path)
    for value in (original_name, Path(session_path).name):
        if value:
            name = Path(str(value)).name.lower()
            keys.add(name)
            keys.add(Path(name).stem)
    if account:
        for field in ("phone", "user_id", "telegram_id", "username"):
            value = str(account.get(field) or "").strip().lower().lstrip("@")
            if value:
                keys.add(f"{field}:{value}")
    return keys


def attach_upload_metadata(upload: dict) -> None:
    sessions = upload.setdefault("sessions", [])
    pending = upload.setdefault("pending_metadata", [])
    for session in sessions:
        if session.get("metadata"):
            continue
        skeys = session_match_keys(session["path"], session.get("original_name", ""))
        candidates = [item for item in pending if skeys & set(item.get("match_keys", []))]
        match = candidates[0] if len(candidates) == 1 else None
        if match and sum(bool(session_match_keys(other["path"], other.get("original_name", "")) & set(match.get("match_keys", [])))
                         for other in sessions if not other.get("metadata")) == 1:
            session["metadata"] = normalize_account_metadata(match.get("raw") or {}, Path(session["path"]).name, session.get("twofa_password", ""))
            session["original_json"] = match.get("original_json") or ""
            pending.remove(match)


def save_account_metadata(session_path: str | Path, metadata: dict | None, original_json: str = "", twofa_password: str = "") -> dict:
    session_file = Path(session_path)
    normalized = normalize_account_metadata(metadata or {}, session_file.name, twofa_password)
    normalized_path, original_path = account_metadata_paths(session_file)
    normalized_path.write_text(json.dumps(normalized, ensure_ascii=False, indent=2), encoding="utf-8")
    if original_json:
        original_path.write_text(original_json, encoding="utf-8")
    return normalized


def read_account_metadata(session_file: Path, product=None) -> dict:
    metadata_path, _original_path = account_metadata_paths(session_file)
    raw = read_session_metadata(session_file)
    fallback = {
        "phone": product["phone"] if product else "",
        "telegram_id": product["telegram_id"] if product else None,
        "username": product["username"] if product else "",
        "first_name": product["first_name"] if product else "",
        "twoFA": product["twofa_password"] if product else "",
    }
    if raw:
        fallback.update(raw)
    return normalize_account_metadata(fallback, session_file.name, str(fallback.get("twoFA") or ""))


def add_session_json_to_archive(archive: zipfile.ZipFile, product, session_file: Path, folder: str = "") -> None:
    label = safe_filename_part(product["phone"] or product["product_id"], str(product["product_id"]))
    session_arcname = f"{folder}{label}.session"
    json_arcname = f"{folder}{label}.json"
    archive.write(session_file, session_arcname)
    metadata_path, original_path = account_metadata_paths(session_file)
    if original_path.exists():
        raw = json.loads(original_path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            raw["session_file"] = f"{label}.session"
        payload = json.dumps(raw, ensure_ascii=False, indent=2)
    else:
        metadata = read_account_metadata(session_file, product)
        metadata["session_file"] = f"{label}.session"
        payload = json.dumps(metadata, ensure_ascii=False, indent=2)
        if not metadata_path.exists():
            metadata_path.write_text(payload, encoding="utf-8")
    archive.writestr(json_arcname, payload)


def _build_session_json_archive_sync(product, output_dir: Path) -> Path:
    session_file = product_session_file(product)
    if not session_file:
        raise RuntimeError("Файл .session не найден.")
    label = safe_filename_part(product["phone"] or product["product_id"], str(product["product_id"]))
    archive_path = output_dir / f"account_{label}_session_json.zip"
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
        add_session_json_to_archive(archive, product, session_file)
    return archive_path


async def build_session_json_archive(product, output_dir: Path) -> Path:
    # ZIP compression and disk reads are blocking; keep polling responsive
    # while a buyer's archive is being prepared.
    from .session_access import session_lock
    async with session_lock(product["session_path"]):
        return await asyncio.to_thread(_build_session_json_archive_sync, product, output_dir)


async def build_batch_session_json_archive(items, output_dir: Path, batch_id: str) -> tuple[Path, list[str], list]:
    from .session_access import session_lock
    archive_path = output_dir / f"batch_{safe_filename_part(batch_id, 'batch')}_session_json.zip"
    warnings, included = [], []
    # Separate archives avoid partially written entries when one item fails.
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for item in items:
            try:
                async with session_lock(item["session_path"]):
                    item_dir = output_dir / str(item["product_id"])
                    item_dir.mkdir(exist_ok=True)
                    child_path = await asyncio.to_thread(_build_session_json_archive_sync, item, item_dir)
                    with zipfile.ZipFile(child_path) as child:
                        for entry in child.infolist():
                            archive.writestr(f"account_{item['product_id']}/{entry.filename}", child.read(entry))
                included.append(item)
            except Exception as exc:
                warnings.append(f"#{item['product_id']}: {exc}")
    return archive_path, warnings, included


def parse_uploaded_account_json(file_name: str, file_bytes: bytes) -> dict:
    try:
        text = file_bytes.decode("utf-8-sig")
        raw = json.loads(text)
    except Exception as exc:
        raise ValueError(f"JSON {file_name}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ValueError(f"JSON {file_name}: нужен объект")
    metadata = normalize_account_metadata(raw, Path(file_name).with_suffix(".session").name)
    return {
        "file_name": Path(file_name).name,
        "raw": raw,
        "metadata": metadata,
        "original_json": json.dumps(raw, ensure_ascii=False, indent=2),
        "match_keys": list(metadata_match_keys(raw, file_name)),
    }


def store_uploaded_session(upload: dict, file_name: str, file_bytes: bytes, prefix: str = "bulk") -> tuple[bool, str]:
    file_hash = hashlib.sha256(file_bytes).hexdigest()
    hashes = set(upload.setdefault("hashes", []))
    is_repeat = file_hash in hashes
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = safe_filename_part(Path(file_name).name, "account.session")
    if safe_name.lower().endswith(".session"):
        safe_name = str(Path(safe_name).with_suffix(".session"))
    else:
        safe_name += ".session"
    repeat_index = sum(1 for item in upload.get("sessions", []) if item.get("hash") == file_hash)
    repeat_suffix = f"_{repeat_index + 1}" if is_repeat else ""
    session_path = SESSIONS_DIR / f"{prefix}_{file_hash[:16]}{repeat_suffix}_{safe_name}"
    counter = 2
    original_path = session_path
    while session_path.exists():
        session_path = original_path.with_name(f"{original_path.stem}_{counter}.session")
        counter += 1
    session_path.write_bytes(file_bytes)
    session = {
        "path": str(session_path),
        "original_name": Path(file_name).name,
        "hash": file_hash,
        "metadata": None,
        "original_json": "",
        "repeat_upload": is_repeat,
    }
    upload.setdefault("sessions", []).append(session)
    hashes.add(file_hash)
    upload["hashes"] = list(hashes)
    attach_upload_metadata(upload)
    note = Path(file_name).name
    if is_repeat:
        note += " (повтор в текущей загрузке, принят)"
    return True, note


def store_uploaded_metadata(upload: dict, file_name: str, file_bytes: bytes) -> str:
    metadata_item = parse_uploaded_account_json(file_name, file_bytes)
    upload.setdefault("pending_metadata", []).append(metadata_item)
    attach_upload_metadata(upload)
    return metadata_item["file_name"]


def process_uploaded_account_archive(upload: dict, file_name: str, file_bytes: bytes) -> tuple[int, int, list[str]]:
    from .account_archive import read_account_archive

    entries, metadata, errors = read_account_archive(file_bytes)
    sessions_added = 0
    for name, content, paired_json in entries:
        try:
            # Isolate each pair from pending JSON belonging to other uploads.
            local = {"hashes": upload.setdefault("hashes", [])[:], "sessions": []}
            store_uploaded_session(local, name, content, "zip")
            session = local["sessions"][0]
            if paired_json:
                item = parse_uploaded_account_json(*paired_json)
                session["metadata"] = item["metadata"]
                session["original_json"] = item["original_json"]
            upload.setdefault("sessions", []).append(session)
            upload["hashes"] = local["hashes"]
            sessions_added += 1
        except Exception as exc:
            errors.append(f"{name}: {exc}")
    if not entries:
        for path, content, _keys in metadata:
            upload.setdefault("pending_metadata", []).append(parse_uploaded_account_json(path.name, content))
    attach_upload_metadata(upload)
    return sessions_added, len(metadata), errors


async def handle_admin_account_upload(message: Message, state: FSMContext) -> None:
    if not message.document:
        await message.answer("Отправьте .session, .json или .zip.")
        return
    doc = message.document
    file_name = Path(doc.file_name or "upload").name
    suffix = Path(file_name).suffix.lower()
    if suffix not in {".session", ".json", ".zip"}:
        await message.answer(f"Нужен .session, .json или .zip. Получен: {html.escape(file_name)}")
        return
    data = await state.get_data()
    upload = {
        "sessions": data.get("upload_sessions") or [],
        "hashes": data.get("upload_hashes") or data.get("bulk_session_hashes") or [],
        "pending_metadata": data.get("upload_pending_metadata") or [],
    }
    upload_errors = list(data.get("upload_errors") or [])
    try:
        file_info = await bot.get_file(doc.file_id)
        file_content = await bot.download(file_info)
        file_bytes = file_content.read()
        if suffix == ".session":
            added, result = store_uploaded_session(upload, file_name, file_bytes, "bulk")
            summary = result if added else result
        elif suffix == ".json":
            stored = store_uploaded_metadata(upload, file_name, file_bytes)
            summary = f"JSON принят: {stored}"
        else:
            sessions_added, json_added, errors = await asyncio.to_thread(process_uploaded_account_archive, upload, file_name, file_bytes)
            summary = f"ZIP обработан: session {sessions_added}, json {json_added}"
            if errors:
                upload_errors.extend(f"{file_name}: {error}" for error in errors)
                summary += f"\nОшибок обработки: {len(errors)} (будут в errors.txt)"
    except Exception as exc:
        logger.exception("Could not process admin account upload %s", file_name)
        await message.answer(f"Ошибка загрузки: {html.escape(str(exc))}")
        return
    attach_upload_metadata(upload)
    sessions = upload.get("sessions", [])
    await state.update_data(
        upload_sessions=sessions,
        upload_hashes=upload.get("hashes", []),
        upload_pending_metadata=upload.get("pending_metadata", []),
        upload_errors=upload_errors,
        bulk_sessions=[item["path"] for item in sessions],
        bulk_session_hashes=upload.get("hashes", []),
    )
    matched = sum(1 for item in sessions if item.get("metadata"))
    pending = len(upload.get("pending_metadata", []))
    await message.answer(
        f"{html.escape(summary)}\n\n"
        f"Session в загрузке: <b>{len(sessions)}</b>\n"
        f"JSON привязано к session: <b>{matched}</b>\n"
        f"JSON ждёт session: <b>{pending}</b>\n\n"
        "Отправьте ещё файлы или нажмите <b>Готово</b>.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Готово", callback_data="bulk_sessions_done")],
            [InlineKeyboardButton(text="Отменить", callback_data="cancel_flow:admin_home", icon_custom_emoji_id=BTN_ICON_CANCEL)],
        ]),
    )


def mask_cart_phone(phone: object) -> str:
    text = str(phone or "").strip()
    if not text:
        return "—"
    if len(text) <= 4:
        return "*" * len(text)
    return f"{text[:-4]}****"


async def build_tdata_archive(product, output_dir: Path) -> Path:
    from .session_access import session_lock
    session_file = product_session_file(product)
    if not session_file:
        raise RuntimeError("Файл .session не найден.")
    async with session_lock(session_file):
        identity = authorization_id(session_file)
        cache = RUNTIME_DIR / "deliveries" / f"{identity}_tdata.zip" if identity else None
        if cache and cache.exists():
            archive = output_dir / f"account_{product['product_id']}_tdata.zip"
            await asyncio.to_thread(shutil.copy2, cache, archive)
            return archive
        await ensure_server_access(session_file)
        archive = await _build_tdata_archive_locked(product, output_dir)
        if cache:
            cache.parent.mkdir(parents=True, exist_ok=True)
            await asyncio.to_thread(shutil.copy2, archive, cache)
        return archive


async def _build_tdata_archive_locked(product, output_dir: Path) -> Path:
    try:
        from opentele.api import APIData, UseCurrentSession
        from opentele.tl import TelegramClient as OpenTeleClient
    except ImportError as exc:
        raise RuntimeError("На сервере не установлена библиотека opentele.") from exc

    session_file = product_session_file(product)
    if not session_file:
        raise RuntimeError("Файл .session не найден.")

    file_label = safe_filename_part(product["phone"] or product["product_id"], str(product["product_id"]))
    tdata_dir = output_dir / f"tdata"
    archive_path = output_dir / f"account_{file_label}_tdata.zip"
    client = None
    try:
        metadata = read_account_metadata(session_file, product)
        proxy = await session_manager._load_product_proxy(int(product["product_id"]))
        client = session_manager._build_client(session_file, proxy, metadata, client_factory=OpenTeleClient)
        # UserId is required by OpenTele; without it UseCurrentSession connects
        # to Telegram implicitly. Pass the known product identity explicitly.
        user_id = product["telegram_id"] or metadata.get("telegram_id")
        if not user_id:
            raise RuntimeError("Telegram ID неизвестен; конвертация tdata отменена без сетевого подключения.")
        client.UserId = int(user_id)
        api = APIData(api_id=metadata["app_id"], api_hash=metadata["app_hash"],
                      device_model=metadata["device"], system_version=metadata["sdk"],
                      app_version=metadata["app_version"], lang_code=metadata["lang_code"],
                      system_lang_code=metadata["system_lang_code"], lang_pack=metadata["lang_pack"])
        tdesk = await asyncio.wait_for(client.ToTDesktop(flag=UseCurrentSession, api=api), timeout=25)
        # SaveTData and ZIP compression perform sizeable synchronous filesystem
        # work. Running them in a worker avoids stalling all bot updates.
        save_result = await asyncio.to_thread(tdesk.SaveTData, str(tdata_dir))
        if inspect.isawaitable(save_result):
            await save_result
        if not tdata_dir.exists():
            raise RuntimeError("tdata не была создана конвертером.")
        await asyncio.to_thread(zip_directory, tdata_dir, archive_path)
        return archive_path
    finally:
        if client is not None:
            from .session_access import close_session_client
            await close_session_client(client)


async def build_country_rows(counts=None) -> list[list[InlineKeyboardButton]]:
    rows = []
    if counts is None:
        counts = await list_country_counts()
    for row in counts:
        if not row["total"]:
            continue
        rows.append([
            InlineKeyboardButton(
                text=f"{row['country']} ({row['total']})",
                callback_data=f"catalog_country:{row['country_id']}:0",
                icon_custom_emoji_id=row["icon_custom_emoji_id"],
            )
        ])
    return rows


async def build_admin_country_rows() -> list[list[InlineKeyboardButton]]:
    rows = []
    counts = await list_country_counts()
    for row in counts:
        rows.append([
            InlineKeyboardButton(
                text=f"{row['country']} ({row['total']})",
                callback_data=f"admin_country:{row['country_id']}",
                icon_custom_emoji_id=row["icon_custom_emoji_id"],
            )
        ])
    return rows


async def build_country_select_rows(flow_id: str | None = None) -> list[list[InlineKeyboardButton]]:
    rows = []
    countries = await list_catalog_countries()
    for row in countries:
        callback_data = f"add_country:{row['country_id']}"
        if flow_id:
            callback_data = f"add_country:{flow_id}:{row['country_id']}"
        rows.append([
            InlineKeyboardButton(
                text=f"{row['name']}",
                callback_data=callback_data,
                icon_custom_emoji_id=row["icon_custom_emoji_id"],
            )
        ])
    return rows


async def build_department_select_rows(country_id: int, country: str, flow_id: str | None = None) -> list[list[InlineKeyboardButton]]:
    rows = []
    groups = await list_product_departments(country=country, limit=50)
    for group in groups:
        stock_count = int(group["stock_count"] or 0)
        stock_text = f"{stock_count} шт" if stock_count else "нет в наличии"
        callback_data = f"add_department:{group['sample_product_id']}"
        if flow_id:
            callback_data = f"add_department:{flow_id}:{group['sample_product_id']}"
        rows.append([
            InlineKeyboardButton(
                text=f"{group['title']} • {fmt_money(float(group['price']))} • {stock_text}",
                callback_data=callback_data,
            )
        ])
    rows.append([InlineKeyboardButton(text="Создать новый отдел", callback_data="add_department_new")])
    rows.append([InlineKeyboardButton(text="Назад к странам", callback_data="add_department_back")])
    return rows


async def prompt_admin_add_country(message: Message, state: FSMContext, text: str = "Выберите страну каталога для аккаунта.") -> None:
    flow_id = uuid.uuid4().hex[:12]
    country_rows = await build_country_select_rows(flow_id)
    if not country_rows:
        await message.answer("Сначала добавьте хотя бы одну страну: Админка → Страны каталога.", reply_markup=admin_home_kb())
        return
    await state.update_data(add_flow_id=flow_id)
    await state.set_state(AdminAddProductStates.waiting_country)
    await message.answer(text, reply_markup=country_select_kb(country_rows))


def build_code_prompt_text(code_input: str) -> str:
    display = "•" * len(code_input)
    return (
        "📩 <b>Вв0д к0Dа</b>\n\n"
        f"Введено: <b>{display or '—'}</b>\n\n"
        "Введите к0D кнопками ниже."
    )


def build_proxy_text() -> str:
    proxy = load_global_proxy()
    return (
        "<b>Прокси</b>\n\n"
        "Используется для новых добавлений аккаунтов.\n\n"
        f"<code>{html.escape(format_proxy_summary(proxy))}</code>"
    )


def build_country_proxy_text(country, proxy: dict | None) -> str:
    return (
        f"<b>Прокси страны: {html.escape(country['name'])}</b>\n\n"
        "Он применяется ко всем аккаунтам этой страны и её отделов. "
        "Если не задан — используется общий прокси.\n\n"
        f"<code>{html.escape(format_proxy_summary(proxy) if proxy else 'Не задан — используется общий прокси.')}</code>"
    )


def build_proxy_check_text(proxy: dict, result: dict | None = None, error: Exception | None = None) -> str:
    summary = html.escape(format_proxy_summary(proxy))
    if error is not None:
        return (
            "<b>Проверка прокси не пройдена</b>\n\n"
            f"<code>{summary}</code>\n\n"
            f"Ошибка: <code>{html.escape(str(error) or type(error).__name__)}</code>"
        )
    result = result or {}
    dc = html.escape(str(result.get("nearest_dc") or "—"))
    country = html.escape(str(result.get("country") or "—"))
    latency = int(result.get("latency_ms") or 0)
    return (
        "<b>Прокси работает</b>\n\n"
        f"<code>{summary}</code>\n\n"
        "Telegram API ответил:\n"
        f"• Ближайший DC: <b>{dc}</b>\n"
        f"• Страна: <b>{country}</b>\n"
        f"• Задержка: <b>{latency} мс</b>"
    )


async def show_home(target: Message | CallbackQuery) -> None:
    user_id = target.from_user.id
    display_name = html.escape(target.from_user.first_name or target.from_user.username or "друг")
    text = (
        f'<b>{display_name}</b> <tg-emoji emoji-id="6041921818896372382">👋</tg-emoji>\n'
        f"Добро пожаловать в <b>{html.escape(settings.shop_title)}</b>\n\n"
        f"{ICON_COIN} <b>Баланс:</b> {fmt_money(await get_balance(user_id))}\n"
        f"{ICON_BRIEFCASE} <b>Товаров в наличии:</b> {await count_products(status='available')}"
    )
    kb = main_menu_kb(is_admin(user_id))
    if isinstance(target, CallbackQuery):
        await show_home_banner_from_callback(target, text, kb)
    else:
        await send_home_banner(target, text, kb)


def is_admin_add_state(state_name: str | None) -> bool:
    return state_name in {
        AdminAddProductStates.waiting_add_method.state,
        AdminAddProductStates.waiting_bulk_sessions.state,
        AdminAddProductStates.waiting_bulk_password.state,
        AdminAddProductStates.waiting_phone.state,
        AdminAddProductStates.waiting_code.state,
        AdminAddProductStates.waiting_password.state,
        AdminAddProductStates.waiting_country.state,
        AdminAddProductStates.waiting_department.state,
        AdminAddProductStates.waiting_title.state,
        AdminAddProductStates.waiting_price.state,
        AdminAddProductStates.waiting_description.state,
        AdminAddProductStates.waiting_extra_code.state,
    }


async def reset_active_action(user_id: int, state: FSMContext) -> str | None:
    current_state = await state.get_state()
    data = await state.get_data()
    await state.clear()
    if is_admin(user_id) and is_admin_add_state(current_state):
        await session_manager.cleanup(user_id)
        paths: set[str] = set()
        uploaded_session_path = data.get("session_path")
        if uploaded_session_path:
            paths.add(str(uploaded_session_path))
        for session_path in data.get("bulk_sessions", []) or []:
            paths.add(str(session_path))
        for item in data.get("upload_sessions", []) or []:
            if isinstance(item, dict) and item.get("path"):
                paths.add(str(item["path"]))
        for session_path in paths:
            if session_path not in set(data.get("created_upload_paths") or []) and not await product_uses_session_path(session_path):
                discard_session_files(session_path)
    return current_state

async def start_logic(target: Message | CallbackQuery, referrer_id: int | None = None) -> None:
    """Единая логика входа: проверка регистрации, принятых условий и показ меню."""
    is_new_user = await ensure_known_user(target)
    user_id = target.from_user.id
    if is_new_user and referrer_id:
        linked = await set_user_referrer(user_id, referrer_id)
        if linked:
            await log_purchase(
                "admin_action",
                action=f"Новый пользователь {user_id} привязан к реферу {referrer_id}",
                admin_id="system",
            )
    
    if not settings.require_terms or await is_terms_accepted(user_id):
        await show_home(target)
    else:
        display_name = html.escape(target.from_user.first_name or target.from_user.username or "друг")
        text = (
            f"<b>{html.escape(settings.shop_title)}</b> {ICON_SHOP}\n\n"
            f'Добро пожаловать, {display_name} <tg-emoji emoji-id="6041921818896372382">👋</tg-emoji>\n\n'
            "Перед началом примите условия сервиса."
        )
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Условия", url=settings.terms_url, icon_custom_emoji_id=BTN_ICON_AGREEMENT)],
            [InlineKeyboardButton(text="Принять", callback_data="start_accept_terms", icon_custom_emoji_id=BTN_ICON_CART_ADD)]
        ])
        if isinstance(target, Message):
            await target.answer(text, reply_markup=kb)
        else:
            await safe_edit(target.message, text, kb)


@dp.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    await reset_active_action(message.from_user.id, state)
    await start_logic(message, parse_referrer_id_from_start(message.text))


@dp.callback_query(F.data == "start_accept_terms")
async def callback_accept_terms(query: CallbackQuery):
    """Обработка принятия условий при первом входе."""
    await ensure_known_user(query)
    user_id = query.from_user.id
    
    await set_terms_accepted(user_id)
    await query.answer("✅ Условия приняты.", show_alert=True)
    await show_home(query)


@dp.message(Command("admin"))
async def cmd_admin(message: Message):
    await ensure_known_user(message)
    if not is_admin(message.from_user.id):
        await message.answer("Эта команда только для владельца.")
        return
    await message.answer("<b>Администрирование</b>", reply_markup=admin_home_kb())


@dp.message(Command("search"))
async def cmd_search(message: Message, state: FSMContext):
    await ensure_known_user(message)
    if not is_admin(message.from_user.id): return
    await state.set_state(AdminSearchUserStates.waiting_user_query)
    await message.answer("<b>Поиск пользователя</b>\n\nОтправь <code>User ID</code> для управления.")


@dp.message(Command("scan_sessions"))
async def cmd_scan_sessions(message: Message):
    await ensure_known_user(message)
    if not is_admin(message.from_user.id):
        await message.answer("Эта команда только для владельца.")
        return
    result = await scan_session_files()
    examples = "\n".join(
        f"• <code>{html.escape(str(path.relative_to(ROOT_DIR) if path.is_relative_to(ROOT_DIR) else path))}</code>"
        for path in result["orphan_files"][:10]
    )
    if len(result["orphan_files"]) > 10:
        examples += f"\n...и еще {len(result['orphan_files']) - 10}"
    text = (
        "<b>Скан сессий</b>\n\n"
        "Teleгram-аkkаунты не открывались. Это только проверка файлов.\n\n"
        f"<b>Путей в базе:</b> {result['db_paths']}\n"
        f"<b>Файлов найдено:</b> {result['total_files']}\n"
        f"<b>Привязано к товарам:</b> {result['protected_files']}\n"
        f"<b>К удалению:</b> {len(result['orphan_files'])}\n"
        f"<b>Размер мусора:</b> {human_size(result['orphan_size'])}"
    )
    if examples:
        text += f"\n\n<b>Примеры:</b>\n{examples}"
    text += "\n\nДля удаления безопасного мусора используйте /cleanup_sessions."
    await message.answer(text)


@dp.message(Command("cleanup_sessions"))
async def cmd_cleanup_sessions(message: Message):
    await ensure_known_user(message)
    if not is_admin(message.from_user.id):
        await message.answer("Эта команда только для владельца.")
        return
    result = await scan_session_files()
    removed = 0
    failed = 0
    removed_size = 0
    for path in result["orphan_files"]:
        try:
            size = path.stat().st_size if path.exists() else 0
            path.unlink()
            removed += 1
            removed_size += size
        except Exception:
            failed += 1
            logger.warning("Could not remove orphan session file: %s", path)
    await message.answer(
        "<b>Очистка сессий завершена</b>\n\n"
        "аkkауHты не открывались. Удалялись только файлы, не привязанные к товарам в базе.\n\n"
        f"<b>Удалено файлов:</b> {removed}\n"
        f"<b>Освобождено:</b> {human_size(removed_size)}\n"
        f"<b>Ошибок:</b> {failed}"
    )


async def scan_sold_session_cleanup() -> dict:
    products = await list_sold_session_cleanup_candidates()
    unique_files: set[Path] = set()
    missing_products = 0
    protected_products = 0
    unsafe_products = 0

    for product in products:
        candidates = sold_session_file_candidates(product["session_path"])
        if candidates is None:
            unsafe_products += 1
            continue
        existing_files = {path for path in candidates if path.exists()}
        if existing_files:
            unique_files.update(existing_files)
        else:
            missing_products += 1
        if int(product["skip_session_cleanup"] or 0):
            protected_products += 1

    return {
        "products": products,
        "product_count": len(products),
        "file_count": len(unique_files),
        "total_size": sum(path.stat().st_size for path in unique_files if path.exists()),
        "missing_products": missing_products,
        "protected_products": protected_products,
        "unsafe_products": unsafe_products,
    }


def sold_session_file_candidates(session_path: str | Path) -> set[Path] | None:
    resolved = Path(session_path).resolve()
    allowed_roots = (
        SESSIONS_DIR.resolve(),
        (ROOT_DIR / "sessions").resolve(),
        (ROOT_DIR / "data" / "runtime").resolve(),
    )
    if not any(resolved == root or root in resolved.parents for root in allowed_roots):
        return None
    return related_session_files(resolved)


def sold_session_cleanup_text(scan: dict) -> str:
    code_lines = [
        "CLEAN SOLD SESSIONS",
        f"sold_products : {scan['product_count']}",
        f"session_files : {scan['file_count']}",
        f"missing_files : {scan['missing_products']}",
        f"unsafe_paths  : {scan['unsafe_products']}",
        f"server_size   : {human_size(scan['total_size'])}",
        "account_login : disabled",
    ]
    if scan["protected_products"]:
        code_lines.append(f"manual_only   : {scan['protected_products']}")
    return (
        "<b>Очистка проданных сессий</b>\n\n"
        "<pre><code>" + html.escape("\n".join(code_lines)) + "</code></pre>\n\n"
        "Будут удалены локальные session-файлы и записи проданных товаров из базы, "
        "включая связанную историю покупок.\n"
        "Аккаунты в наличии и активные сделки не затрагиваются."
    )


async def send_sold_cleanup_log(admin_id: int, lines: list[str], summary: str) -> None:
    header = (
        "<b>Очистка проданных сессий</b>\n"
        f"Админ: <code>{admin_id}</code>\n\n"
    )
    chunks: list[list[str]] = []
    current: list[str] = []
    current_size = 0
    for line in lines:
        line_size = len(line) + 1
        if current and current_size + line_size > 3000:
            chunks.append(current)
            current = []
            current_size = 0
        current.append(line)
        current_size += line_size
    if current:
        chunks.append(current)
    if not chunks:
        chunks = [["no files"]]

    for index, chunk in enumerate(chunks):
        suffix = f"\n\n<pre><code>{html.escape(summary)}</code></pre>" if index == len(chunks) - 1 else ""
        try:
            await bot.send_message(
                LOG_CHANNEL_ID,
                header + "<pre><code>" + html.escape("\n".join(chunk)) + "</code></pre>" + suffix,
            )
        except Exception:
            logger.exception("Could not send sold session cleanup log")


@dp.message(Command("clean"))
async def cmd_clean(message: Message, state: FSMContext):
    await ensure_known_user(message)
    if not is_admin(message.from_user.id):
        await message.answer("Эта команда только для владельца.")
        return
    if await state.get_state():
        await message.answer("Сначала завершите текущий процесс или нажмите «Отменить».")
        return
    scan = await scan_sold_session_cleanup()
    await message.answer(
        sold_session_cleanup_text(scan),
        reply_markup=admin_clean_kb(can_clean=bool(scan["product_count"])),
    )


@dp.callback_query(F.data == "admin_clean_menu")
async def admin_clean_menu(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    scan = await scan_sold_session_cleanup()
    await safe_edit(
        query.message,
        sold_session_cleanup_text(scan),
        admin_clean_kb(can_clean=bool(scan["product_count"])),
    )


@dp.callback_query(F.data == "admin_clean_ask")
async def admin_clean_ask(query: CallbackQuery):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id):
        await query.answer("Нет доступа.", show_alert=True)
        return
    scan = await scan_sold_session_cleanup()
    if not scan["product_count"]:
        await query.answer("Проданных сессий для очистки нет.", show_alert=True)
        await safe_edit(query.message, sold_session_cleanup_text(scan), admin_clean_kb(can_clean=False))
        return
    await query.answer()
    await safe_edit(
        query.message,
        f"{ICON_BLOCK} <b>Подтвердите очистку</b>\n\n"
        "<pre><code>"
        + html.escape(
            f"products : {scan['product_count']}\n"
            f"files    : {scan['file_count']}\n"
            f"size     : {human_size(scan['total_size'])}"
        )
        + "</code></pre>\n\n"
        "Бот попробует выйти из каждого аккаунта через серверную сессию, затем удалит "
        "файлы и записи проданных товаров без возможности восстановления.",
        admin_clean_confirm_kb(),
    )


@dp.callback_query(F.data == "admin_clean_execute")
async def admin_clean_execute(query: CallbackQuery):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id):
        await query.answer("Нет доступа.", show_alert=True)
        return
    if sold_session_cleanup_lock.locked():
        await query.answer("Очистка уже выполняется.", show_alert=True)
        return

    await query.answer("Начинаю очистку...")
    await safe_edit(
        query.message,
        "<b>Очистка выполняется</b>\n\n<pre><code>status: running</code></pre>",
        None,
    )

    async with sold_session_cleanup_lock:
        products = await list_sold_session_cleanup_candidates()
        try:
            await bot.send_message(
                LOG_CHANNEL_ID,
                "<b>Очистка проданных сессий запущена</b>\n\n"
                "<pre><code>"
                + html.escape(
                    f"CLEAN START\nadmin    : {query.from_user.id}\nproducts : {len(products)}\nlocal_files_only: enabled"
                )
                + "</code></pre>",
            )
        except Exception:
            logger.exception("Could not send sold session cleanup start log")

        removed_products = 0
        removed_files = 0
        removed_size = 0
        missing_products = 0
        failed_products = 0
        log_lines: list[str] = []

        for product in products:
            product_id = int(product["product_id"])
            session_path = str(product["session_path"] or "")
            candidates = sold_session_file_candidates(session_path)
            if candidates is None:
                failed_products += 1
                log_lines.append(f"#{product_id} | {product['phone'] or '-'} | UNSAFE PATH")
                continue
            existing_before = {path for path in candidates if path.exists()}
            size_before = sum(path.stat().st_size for path in existing_before if path.exists())

            if not existing_before:
                deleted_product = await delete_product_permanently(product_id)
                if deleted_product:
                    removed_products += 1
                    missing_products += 1
                    log_lines.append(f"#{product_id} | {product['phone'] or '-'} | DB PURGED | FILE MISSING")
                else:
                    failed_products += 1
                    log_lines.append(f"#{product_id} | {product['phone'] or '-'} | DB DELETE FAILED")
                continue

            from .session_access import session_lock
            try:
                # Keep the transfer record even when old purchase rows are purged.
                await mark_handed_off(session_path)
            except Exception:
                failed_products += 1
                logger.exception("Could not retire authorization before local cleanup #%s", product_id)
                continue
            async with session_lock(session_path):
                for path in existing_before:
                    try:
                        path.unlink(missing_ok=True)
                    except OSError:
                        logger.exception("Could not remove local session file for #%s", product_id)
            existing_after = {path for path in candidates if path.exists()}
            deleted_count = len(existing_before) - len(existing_after)
            deleted_size = size_before - sum(path.stat().st_size for path in existing_after if path.exists())

            removed_files += deleted_count
            removed_size += max(0, deleted_size)
            if existing_after:
                failed_products += 1
                log_lines.append(
                    f"#{product_id} | {product['phone'] or '-'} | PARTIAL {deleted_count}/{len(existing_before)}"
                )
                continue

            deleted_product = await delete_product_permanently(product_id)
            if deleted_product:
                removed_products += 1
                log_lines.append(
                    f"#{product_id} | {product['phone'] or '-'} | "
                    f"PURGED | {human_size(max(0, deleted_size))}"
                )
            else:
                failed_products += 1
                log_lines.append(f"#{product_id} | {product['phone'] or '-'} | DB DELETE FAILED")

        summary = (
            "CLEAN COMPLETE\n"
            f"db_records_purged: {removed_products}\n"
            f"files_removed    : {removed_files}\n"
            f"space_freed      : {human_size(removed_size)}\n"
            "telegram_logout  : disabled\n"
            f"missing          : {missing_products}\n"
            f"errors           : {failed_products}"
        )
        await send_sold_cleanup_log(query.from_user.id, log_lines, summary)

    await safe_edit(
        query.message,
        f"{ICON_SUCCESS} <b>Очистка завершена</b>\n\n"
        "<pre><code>" + html.escape(summary) + "</code></pre>",
        admin_clean_kb(can_clean=bool((await scan_sold_session_cleanup())["product_count"])),
    )


@dp.callback_query(F.data == "admin_user_search")
async def admin_user_search_start(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    await state.set_state(AdminSearchUserStates.waiting_user_query)
    await safe_edit(
        query.message,
        "<b>Поиск пользователя</b>\n\n"
        "Отправьте <code>User ID</code>, <code>@username</code> или имя пользователя.",
        cancel_flow_kb("admin_home"),
    )


@dp.message(Command("drops"))
async def cmd_drops(message: Message, state: FSMContext):
    await ensure_known_user(message)
    if not is_admin(message.from_user.id):
        await message.answer("Эта команда только для владельца.")
        return
    await state.clear()
    await message.answer(
        "<b>Доступ к заявкам</b>\n\n"
        "Эти пользователи могут одобрять и отклонять заявки на пополнение в чатах заявок.",
        reply_markup=drops_menu_kb(await build_drops_rows()),
    )


@dp.message(Command("delbalance"))
async def cmd_delbalance(message: Message):
    await ensure_known_user(message)
    if not is_admin(message.from_user.id):
        await message.answer("Эта команда только для владельца.")
        return
    
    args = message.text.split()
    if len(args) < 2:
        await message.answer("Используй: /delbalance `user_id`", parse_mode=None)
        return
    
    try:
        user_id = int(args[1])
    except ValueError:
        await message.answer("User ID должен быть числом.")
        return
    
    # Обнуляем баланс
    await add_balance(
    user_id,
    -await get_balance(user_id),
    "admin_remove",
    "Баланс обнулён администратором"
)
    
    await message.answer(
        f"<b>{ICON_COIN} Баланс обнулен</b>\n\n"
        f"User ID: <code>{user_id}</code>\n"
        f"{ICON_COIN} <b>Новый баланс:</b> 0.00",
        parse_mode=ParseMode.HTML
    )



@dp.callback_query(F.data == "menu_home")
async def menu_home(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer()
    await state.update_data(cart_picker_back_callback="")
    await show_home(query)


@dp.callback_query(F.data == "payment_menu")
async def payment_menu(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    display_name = html.escape(query.from_user.first_name or query.from_user.username or "друг")
    text = (
        f"<b>{display_name}</b> {ICON_PARTY}\n"
        f"Добро пожаловать в <b>{html.escape(settings.shop_title)}</b>\n\n"
        f"{ICON_COIN} <b>Баланс:</b> {fmt_money(await get_balance(query.from_user.id))}\n"
        f"{ICON_BRIEFCASE} <b>Товаров в наличии:</b> {await count_products(status='available')}"
    )
    await bot.send_message(query.from_user.id, text, reply_markup=main_menu_kb(is_admin(query.from_user.id)))


def catalog_country_list_callback(country_id: int, page: int = 0, back_mode: str = "c") -> str:
    mode = "m" if back_mode == "m" else "c"
    return f"catalog_country_list:{country_id}:{mode}:{page}"


def catalog_country_list_back_callback(back_mode: str = "c") -> str:
    return "menu_home" if back_mode == "m" else "catalog_accounts"


async def render_accounts_country_list(query: CallbackQuery, *, countries=None) -> None:
    rows = await build_country_rows(countries)
    text = f"{ICON_TG_ACCOUNTS} <b>Аккаунты</b>\n\n" + ("Выберите страну:" if rows else "Пока нет аккаунтов в наличии.")
    await safe_edit(query.message, text, catalog_home_kb(rows))


async def render_accounts_catalog_entry(query: CallbackQuery, state: FSMContext) -> None:
    countries = [row for row in await list_country_counts() if row["total"]]
    if len(countries) == 1:
        country_id = int(countries[0]["country_id"])
        country_name = str(countries[0]["country"])
        departments = await list_product_departments(country=country_name, limit=2, available_only=True)
        if len(departments) == 1:
            await _render_product_group_detail(
                query,
                state,
                sample_product_id=int(departments[0]["sample_product_id"]),
                scope=f"c{country_id}",
                page_raw="0",
                back_callback="menu_home",
                group_back_mode="h",
            )
            return
        await _render_product_list(query, country_id=country_id, page=0, back_callback="menu_home", country_back_mode="m")
        return
    await render_accounts_country_list(query, countries=countries)


@dp.callback_query(F.data == "menu_catalog")
async def menu_catalog(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer()
    await render_accounts_catalog_entry(query, state)


@dp.callback_query(F.data == "catalog_accounts")
async def catalog_accounts(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    await render_accounts_country_list(query)


@dp.callback_query(F.data == "fragment_services")
async def fragment_services(query: CallbackQuery):
    await ensure_known_user(query)
    if not (FEATURE_CATALOG_PREMIUM or FEATURE_CATALOG_STARS):
        await query.answer("Раздел временно недоступен.", show_alert=True)
        return
    await query.answer()
    rows = []
    if FEATURE_CATALOG_STARS:
        rows.append([InlineKeyboardButton(text="Stars", callback_data="catalog_stars", icon_custom_emoji_id=BTN_ICON_TG_STARS)])
    if FEATURE_CATALOG_PREMIUM:
        rows.append([InlineKeyboardButton(text="Premium", callback_data="catalog_premium", icon_custom_emoji_id=BTN_ICON_TG_PREMIUM)])
    if not rows:
        rows.append([InlineKeyboardButton(text="Временно недоступно", callback_data="noop")])
    rows.append([InlineKeyboardButton(text="В меню", callback_data="menu_home", icon_custom_emoji_id=BTN_ICON_HOME)])
    text = (
        f"{ICON_TG_STARS} <b>Stars/Premium</b>\n\n"
        "Покупка Telegram Stars и Premium. Укажите username получателя, оплатите с баланса, "
        "и заказ уйдёт в выдачу автоматически."
    )
    await safe_edit(query.message, text, InlineKeyboardMarkup(inline_keyboard=rows))

@dp.callback_query(F.data == "catalog_premium")
async def catalog_premium(query: CallbackQuery):
    await ensure_known_user(query)
    if not FEATURE_CATALOG_PREMIUM:
        await query.answer("Раздел временно недоступен.", show_alert=True)
        await safe_edit(query.message, f"{ICON_CATALOG_SECTIONS} <b>Каталог</b>\n\nВыберите услугу:", catalog_sections_keyboard())
        return
    await query.answer()
    text = (
        f"{ICON_TG_PREMIUM} <b>Premium</b>\n\n"
        "Выберите период подписки:"
    )
    await safe_edit(query.message, text, premium_periods_kb())


@dp.callback_query(F.data.startswith("premium_period:"))
async def premium_period(query: CallbackQuery):
    await ensure_known_user(query)
    if not FEATURE_CATALOG_PREMIUM:
        await query.answer("Premium временно недоступен.", show_alert=True)
        return
    await query.answer()
    try:
        months = int(query.data.split(":", 1)[1])
    except ValueError:
        await query.answer("Период не найден.", show_alert=True)
        return
    if months not in PREMIUM_PRICES_USD:
        await query.answer("Период не найден.", show_alert=True)
        return

    price = float(PREMIUM_PRICES_USD[months])
    can_buy = price > 0
    period = premium_period_label(months)
    price_line = await fmt_price_with_rub(price) if can_buy else "скоро появится"
    text = (
        f"{ICON_TG_PREMIUM} <b>Premium</b>\n\n"
        f"{ICON_TIME} <b>Период:</b> {period}\n"
        f"{ICON_COIN} <b>Цена:</b> {price_line}\n"
        f"{ICON_NOTICE} Premium активируется в течение 5 минут после оплаты."
    )
    await safe_edit(
        query.message,
        text,
        service_detail_kb(
            f"service_buy:premium:{months}",
            "catalog_premium",
            can_buy=can_buy,
        ),
    )


@dp.callback_query(F.data == "catalog_stars")
async def catalog_stars(query: CallbackQuery):
    await ensure_known_user(query)
    if not FEATURE_CATALOG_STARS:
        await query.answer("Stars временно недоступны.", show_alert=True)
        await safe_edit(query.message, f"{ICON_CATALOG_SECTIONS} <b>Каталог</b>\n\nВыберите услугу:", catalog_sections_keyboard())
        return
    await query.answer()
    text = (
        f"{ICON_TG_STARS} <b>Stars</b>\n\n"
        f"<b>Курс:</b> 1 {ICON_STAR_RATE} = {await fmt_price_with_rub(STARS_RATE_USD, precision=8)}\n"
        "Выберите количество:"
    )
    await safe_edit(query.message, text, stars_packages_kb(STARS_PACKAGES))


@dp.callback_query(F.data.startswith("stars_package:"))
async def stars_package(query: CallbackQuery):
    await ensure_known_user(query)
    if not FEATURE_CATALOG_STARS:
        await query.answer("Stars временно недоступны.", show_alert=True)
        return
    await query.answer()
    try:
        quantity = int(query.data.split(":", 1)[1])
    except ValueError:
        await query.answer("Пакет не найден.", show_alert=True)
        return
    if quantity not in STARS_PACKAGES:
        await query.answer("Пакет не найден.", show_alert=True)
        return

    amount = multiply_price(STARS_RATE_USD, quantity)
    balance = await get_balance(query.from_user.id)
    text = (
        f"{ICON_TG_STARS} <b>Stars</b>\n\n"
        f"<b>Количество:</b> {quantity}\n"
        f"<b>Курс:</b> 1 {ICON_STAR_RATE} = {await fmt_price_with_rub(STARS_RATE_USD, precision=8)}\n"
        f"<b>К оплате:</b> {await fmt_price_with_rub(amount)}\n"
        f"{ICON_COIN} <b>Ваш баланс:</b> {fmt_money(balance)}\n\n"
        f"{ICON_NOTICE} Stars приходят в течение 5 минут после оплаты."
    )
    await safe_edit(
        query.message,
        text,
        service_detail_kb(f"service_buy:stars:{quantity}", "catalog_stars"),
    )


@dp.callback_query(F.data == "stars_custom")
async def stars_custom(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    if not FEATURE_CATALOG_STARS:
        await query.answer("Stars временно недоступны.", show_alert=True)
        return
    await query.answer()
    await state.set_state(ServiceOrderStates.waiting_stars_quantity)
    await state.update_data(service_back_callback="catalog_stars")
    await safe_edit(
        query.message,
        f"{ICON_TG_STARS} <b>Своё количество Stars</b>\n\n"
        f"Введите количество от <b>{STARS_MIN_QUANTITY}</b> до <b>{STARS_MAX_QUANTITY}</b>.",
        service_recipient_cancel_kb("catalog_stars"),
    )


@dp.message(ServiceOrderStates.waiting_stars_quantity)
async def service_stars_quantity(message: Message, state: FSMContext):
    await ensure_known_user(message)
    raw = (message.text or "").strip().replace(" ", "")
    if not raw.isdigit():
        await message.answer(f"Отправьте количество числом. Минимум {STARS_MIN_QUANTITY}.")
        return
    quantity = int(raw)
    if quantity < STARS_MIN_QUANTITY or quantity > STARS_MAX_QUANTITY:
        await message.answer(f"Количество должно быть от {STARS_MIN_QUANTITY} до {STARS_MAX_QUANTITY}.")
        return
    amount = multiply_price(STARS_RATE_USD, quantity)
    balance = await get_balance(message.from_user.id)
    service_label = f"Stars: {quantity}"
    await state.update_data(
        service_type="stars",
        service_label=service_label,
        service_quantity=quantity,
        service_amount=amount,
        service_back_callback="catalog_stars",
    )
    await state.set_state(ServiceOrderStates.waiting_recipient)
    text = (
        f"{ICON_TG_STARS} <b>Stars</b>\n\n"
        f"<b>Количество:</b> {quantity}\n"
        f"<b>Курс:</b> 1 {ICON_STAR_RATE} = {await fmt_price_with_rub(STARS_RATE_USD, precision=8)}\n"
        f"<b>К оплате:</b> {await fmt_price_with_rub(amount)}\n"
        f"{ICON_COIN} <b>Ваш баланс:</b> {fmt_money(balance)}\n\n"
        "Отправьте username получателя.\n"
        "Пример: <code>@username</code>"
    )
    await message.answer(text, reply_markup=service_recipient_cancel_kb("catalog_stars"))

@dp.callback_query(F.data.startswith("service_buy:"))
async def service_buy(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer()
    parts = query.data.split(":")
    if len(parts) != 3:
        await query.answer("Услуга не найдена.", show_alert=True)
        return

    service_type, package_raw = parts[1], parts[2]
    if service_type == "premium" and not FEATURE_CATALOG_PREMIUM:
        await query.answer("Premium временно недоступен.", show_alert=True)
        return
    if service_type == "stars" and not FEATURE_CATALOG_STARS:
        await query.answer("Stars временно недоступны.", show_alert=True)
        return
    if service_type == "premium":
        try:
            months = int(package_raw)
        except ValueError:
            await query.answer("Период не найден.", show_alert=True)
            return
        amount = float(PREMIUM_PRICES_USD.get(months, 0.0))
        if amount <= 0:
            await query.answer("Цена пока не настроена.", show_alert=True)
            return
        service_label = premium_service_label(months)
        quantity = months
        back_callback = f"premium_period:{months}"
        prompt = (
            f"{ICON_TG_PREMIUM} <b>{html.escape(service_label)}</b>\n\n"
            "Отправьте username получателя, на который нужно оформить Premium.\n"
            "Пример: <code>@username</code>"
        )
    elif service_type == "stars":
        try:
            quantity = int(package_raw)
        except ValueError:
            await query.answer("Пакет не найден.", show_alert=True)
            return
        if quantity not in STARS_PACKAGES:
            await query.answer("Пакет не найден.", show_alert=True)
            return
        amount = multiply_price(STARS_RATE_USD, quantity)
        service_label = f"Stars: {quantity}"
        back_callback = f"stars_package:{quantity}"
        prompt = (
            f"{ICON_TG_STARS} <b>Stars</b>\n\n"
            "Отправьте username получателя.\n"
            "Пример: <code>@username</code>"
        )
    else:
        await query.answer("Услуга не найдена.", show_alert=True)
        return

    balance = await get_balance(query.from_user.id)
    if balance + MONEY_EPSILON < amount:
        await query.answer("Недостаточно средств на балансе.", show_alert=True)
        await safe_edit(
            query.message,
            f"{ICON_COIN} <b>Недостаточно средств</b>\n\n"
            f"<b>К оплате:</b> {fmt_money(amount)}\n"
            f"<b>Ваш баланс:</b> {fmt_money(balance)}",
            back_to_main_kb(is_admin(query.from_user.id)),
        )
        return

    await state.update_data(
        service_type=service_type,
        service_label=service_label,
        service_quantity=quantity,
        service_amount=amount,
        service_back_callback=back_callback,
    )
    await state.set_state(ServiceOrderStates.waiting_recipient)
    await safe_edit(query.message, prompt, service_recipient_cancel_kb(back_callback))


async def render_service_back(message: Message, user_id: int, back_callback: str) -> None:
    if back_callback == "catalog_premium":
        await safe_edit(
            message,
            f"{ICON_TG_PREMIUM} <b>Premium</b>\n\nВыберите период подписки:",
            premium_periods_kb(),
        )
        return
    if back_callback == "catalog_stars":
        await safe_edit(
            message,
            f"{ICON_TG_STARS} <b>Stars</b>\n\n"
            f"<b>Курс:</b> 1 {ICON_STAR_RATE} = {await fmt_price_with_rub(STARS_RATE_USD, precision=8)}\n"
            "Выберите количество:",
            stars_packages_kb(STARS_PACKAGES),
        )
        return
    if back_callback.startswith("premium_period:"):
        try:
            months = int(back_callback.split(":", 1)[1])
        except ValueError:
            months = 0
        if months in PREMIUM_PRICES_USD:
            price = float(PREMIUM_PRICES_USD[months])
            can_buy = price > 0
            period = premium_period_label(months)
            price_line = await fmt_price_with_rub(price) if can_buy else "скоро появится"
            await safe_edit(
                message,
                f"{ICON_TG_PREMIUM} <b>Premium</b>\n\n"
                f"{ICON_TIME} <b>Период:</b> {period}\n"
                f"{ICON_COIN} <b>Цена:</b> {price_line}\n"
                f"{ICON_NOTICE} Premium активируется в течение 5 минут после оплаты.",
                service_detail_kb(f"service_buy:premium:{months}", "catalog_premium", can_buy=can_buy),
            )
            return
    if back_callback.startswith("stars_package:"):
        try:
            quantity = int(back_callback.split(":", 1)[1])
        except ValueError:
            quantity = 0
        if quantity in STARS_PACKAGES:
            amount = multiply_price(STARS_RATE_USD, quantity)
            balance = await get_balance(user_id)
            await safe_edit(
                message,
                f"{ICON_TG_STARS} <b>TStars</b>\n\n"
                f"<b>Количество:</b> {quantity}\n"
                f"<b>Курс:</b> 1 {ICON_STAR_RATE} = {await fmt_price_with_rub(STARS_RATE_USD, precision=8)}\n"
                f"<b>К оплате:</b> {await fmt_price_with_rub(amount)}\n"
                f"{ICON_COIN} <b>Ваш баланс:</b> {fmt_money(balance)}\n\n"
                f"{ICON_NOTICE} Stars приходят в течение 5 минут после оплаты.",
                service_detail_kb(f"service_buy:stars:{quantity}", "catalog_stars"),
            )
            return
    await safe_edit(message, f"{ICON_CATALOG_SECTIONS} <b>Каталог</b>\n\nВыберите услугу:", catalog_sections_keyboard())


@dp.callback_query(F.data == "service_order_cancel")
async def service_order_cancel(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    data = await state.get_data()
    back_callback = str(data.get("service_back_callback") or "menu_catalog")
    await query.answer("Отменено.")
    await state.clear()
    await render_service_back(query.message, query.from_user.id, back_callback)


@dp.message(ServiceOrderStates.waiting_recipient)
async def service_order_recipient(message: Message, state: FSMContext):
    await ensure_known_user(message)
    data = await state.get_data()
    recipient = normalize_recipient_username(message.text or "")
    if not recipient:
        await message.answer("Отправьте корректный username. Пример: <code>@username</code>")
        return

    service_type = str(data.get("service_type") or "")
    service_label = str(data.get("service_label") or "")
    quantity = int(data.get("service_quantity") or 0)
    amount = float(data.get("service_amount") or 0)
    if service_type not in {"premium", "stars"} or not service_label or quantity <= 0 or amount <= 0:
        await state.clear()
        await message.answer("Заявка устарела. Откройте раздел заново.", reply_markup=back_to_main_kb(is_admin(message.from_user.id)))
        return
    if service_type == "premium" and not FEATURE_CATALOG_PREMIUM:
        await message.answer("Premium временно недоступен.", reply_markup=back_to_main_kb(is_admin(message.from_user.id)))
        return
    if service_type == "stars" and not FEATURE_CATALOG_STARS:
        await message.answer("Stars временно недоступны.", reply_markup=back_to_main_kb(is_admin(message.from_user.id)))
        return
    if not apifragment_configured():
        await message.answer(
            "Раздел временно недоступен. Напишите поддержке, мы поможем с заказом.",
            reply_markup=support_kb(),
        )
        return

    await state.update_data(service_recipient=recipient)
    await state.set_state(ServiceOrderStates.waiting_recipient_confirm)
    text = (
        f"{ICON_NOTICE} <b>Проверьте получателя</b>\n\n"
        f"<b>Услуга:</b> {html.escape(service_label)}\n"
        f"<b>Получатель:</b> <code>{html.escape(recipient)}</code>\n"
        f"<b>К оплате:</b> {await fmt_price_with_rub(amount)}\n\n"
        "Откройте профиль и убедитесь, что Stars/Premium придут именно на этот username. "
        "После подтверждения заказ будет оплачен с баланса."
    )
    await message.answer(text, reply_markup=service_recipient_confirm_kb(recipient))


@dp.callback_query(F.data == "service_recipient_change")
async def service_recipient_change(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    data = await state.get_data()
    back_callback = str(data.get("service_back_callback") or "menu_catalog")
    service_type = str(data.get("service_type") or "")
    await query.answer()
    await state.update_data(service_recipient="")
    await state.set_state(ServiceOrderStates.waiting_recipient)
    if service_type == "premium":
        prompt = (
            f"{ICON_TG_PREMIUM} <b>Premium</b>\n\n"
            "Отправьте username получателя, на который нужно оформить Premium.\n"
            "Пример: <code>@username</code>"
        )
    else:
        prompt = (
            f"{ICON_TG_STARS} <b>Stars</b>\n\n"
            "Отправьте username получателя.\n"
            "Пример: <code>@username</code>"
        )
    await safe_edit(query.message, prompt, service_recipient_cancel_kb(back_callback))


@dp.callback_query(F.data == "service_recipient_confirm")
async def service_recipient_confirm(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    data = await state.get_data()
    recipient = str(data.get("service_recipient") or "")
    service_type = str(data.get("service_type") or "")
    service_label = str(data.get("service_label") or "")
    quantity = int(data.get("service_quantity") or 0)
    amount = float(data.get("service_amount") or 0)
    if not recipient or service_type not in {"premium", "stars"} or not service_label or quantity <= 0 or amount <= 0:
        await state.clear()
        await query.answer("Заявка устарела.", show_alert=True)
        await safe_edit(query.message, "Заявка устарела. Откройте раздел заново.", back_to_main_kb(is_admin(query.from_user.id)))
        return
    if service_type == "premium" and not FEATURE_CATALOG_PREMIUM:
        await query.answer("Premium временно недоступен.", show_alert=True)
        return
    if service_type == "stars" and not FEATURE_CATALOG_STARS:
        await query.answer("Stars временно недоступны.", show_alert=True)
        return
    if not apifragment_configured():
        await query.answer("Раздел временно недоступен.", show_alert=True)
        await safe_edit(query.message, "Раздел временно недоступен. Напишите поддержке, мы поможем с заказом.", support_kb())
        return

    await query.answer("Создаю заказ...")
    ok, new_balance, order_id = await create_service_order_with_charge(
        user_id=query.from_user.id,
        username=query.from_user.username,
        first_name=query.from_user.first_name,
        service_type=service_type,
        service_label=service_label,
        recipient=recipient,
        quantity=quantity,
        amount=amount,
    )
    if not ok or order_id is None:
        await state.clear()
        await safe_edit(
            query.message,
            f"{ICON_COIN} <b>Недостаточно средств</b>\n\n"
            f"<b>К оплате:</b> {fmt_money(amount)}\n"
            f"<b>Ваш баланс:</b> {fmt_money(new_balance)}",
            back_to_main_kb(is_admin(query.from_user.id)),
        )
        return

    await safe_edit(query.message, "Создаю заказ у провайдера...")
    success, error, refund_balance, task_id, task_status = await finalize_service_order_via_api(
        order_id=order_id,
        service_type=service_type,
        service_label=service_label,
        recipient=recipient,
        quantity=quantity,
        user=query.from_user,
        amount=amount,
    )
    await state.clear()
    if not success:
        await safe_edit(
            query.message,
            f"<b>Заказ #{order_id} на проверке</b>\n\n"
            "Поставщик не подтвердил результат. Средства удержаны до проверки заказа; "
            "администратор проверит выдачу и при необходимости оформит возврат.",
            support_kb(),
        )
        return

    fresh_balance = await get_balance(query.from_user.id)
    delivery_note = (
        "Stars придут в течение 5 минут."
        if service_type == "stars"
        else "Premium активируется в течение 5 минут."
    )
    await safe_edit(
        query.message,
        f"{ICON_SUCCESS} <b>Заказ оплачен</b>\n\n"
        f"<b>Услуга:</b> {html.escape(service_label)}\n"
        f"<b>Получатель:</b> <code>{html.escape(recipient)}</code>\n\n"
        f"{delivery_note}\n\n"
        f"<b>Task ID:</b> <code>{html.escape(task_id or '—')}</code>\n"
        f"<b>Task status:</b> <code>{html.escape(task_status or 'accepted')}</code>\n"
        f"<b>Текущий баланс:</b> {fmt_money(fresh_balance)}",
        purchase_success_kb(is_admin(query.from_user.id)),
    )


async def can_review_service_order(query: CallbackQuery) -> bool:
    return is_admin(query.from_user.id)


@dp.callback_query(F.data.startswith("service_done:"))
async def service_done_start(query: CallbackQuery):
    if not await can_review_service_order(query):
        await query.answer("Нет доступа.", show_alert=True)
        return
    order_id = int(query.data.split(":", 1)[1])
    order = await get_service_order(order_id)
    if not order:
        await query.answer("Заявка не найдена.", show_alert=True)
        return
    if order["status"] != "pending":
        await query.answer(f"Заявка уже обработана: {order['status']}", show_alert=True)
        return
    await query.answer()
    text = service_order_caption_from_row(order) + "\n\n<b>Подтвердить выдачу?</b>"
    await edit_review_message(query.message, text, service_order_confirm_kb("done", order_id, order["username"]))


@dp.callback_query(F.data.startswith("service_reject:"))
async def service_reject_start(query: CallbackQuery):
    if not await can_review_service_order(query):
        await query.answer("Нет доступа.", show_alert=True)
        return
    order_id = int(query.data.split(":", 1)[1])
    order = await get_service_order(order_id)
    if not order:
        await query.answer("Заявка не найдена.", show_alert=True)
        return
    if order["status"] != "pending":
        await query.answer(f"Заявка уже обработана: {order['status']}", show_alert=True)
        return
    await query.answer()
    text = service_order_caption_from_row(order) + "\n\n<b>Отказать по заявке и вернуть средства?</b>"
    await edit_review_message(query.message, text, service_order_confirm_kb("reject", order_id, order["username"]))


@dp.callback_query(F.data.startswith("service_review_cancel:"))
async def service_review_cancel(query: CallbackQuery):
    if not await can_review_service_order(query):
        await query.answer("Нет доступа.", show_alert=True)
        return
    order_id = int(query.data.split(":", 1)[1])
    order = await get_service_order(order_id)
    if not order:
        await query.answer("Заявка не найдена.", show_alert=True)
        return
    await query.answer("Действие отменено.")
    await edit_review_message(
        query.message,
        service_order_caption_from_row(order),
        service_order_review_kb(order_id, order["username"]),
    )


@dp.callback_query(F.data.startswith("service_confirm:"))
async def service_confirm_action(query: CallbackQuery):
    if not await can_review_service_order(query):
        await query.answer("Нет доступа.", show_alert=True)
        return
    _, action, order_id_raw = query.data.split(":", 2)
    order_id = int(order_id_raw)
    order = await get_service_order(order_id)
    if not order:
        await query.answer("Заявка не найдена.", show_alert=True)
        return

    base_text = service_order_caption_from_row(order)
    user_id = int(order["user_id"])
    service_label = order["service_label"]
    recipient = order["recipient"]
    if action == "done":
        ok, status, amount, _ = await approve_service_order(order_id, query.from_user.id)
        if not ok:
            await query.answer(f"Заявка уже обработана: {status}", show_alert=True)
            await edit_review_message(query.message, base_text + f"\n\nСтатус: <b>{html.escape(status)}</b>")
            return
        await query.answer("Заявка отмечена как выданная.", show_alert=True)
        await edit_review_message(query.message, base_text + f"\n\n<b>Выдано</b>\nАдмин: <code>{query.from_user.id}</code>")
        await log_purchase("admin_action", action=f"Выдана заявка #{order_id}: {service_label}", admin_id=query.from_user.id)
        if order["service_type"] == "stars":
            title = "Звёзды выданы"
            body = "Звёзды уже отправлены на указанный аккаунт."
        else:
            title = "Premium выдан"
            body = "Подписка оформлена на указанный аккаунт."
        try:
            await bot.send_message(
                user_id,
                f"{ICON_PARTY} <b>{title}</b>\n\n"
                f"<b>Услуга:</b> {html.escape(service_label)}\n"
                f"<b>Получатель:</b> <code>{html.escape(recipient)}</code>\n\n"
                f"{body}\n"
                f"Спасибо за покупку. {ICON_HEART}",
                reply_markup=purchase_success_kb(is_admin(user_id)),
            )
        except Exception:
            logger.exception("Could not notify user %s about delivered service order #%s", user_id, order_id)
        return

    if action == "reject":
        ok, status, amount, _, new_balance = await reject_service_order(order_id, query.from_user.id)
        if not ok:
            await query.answer(f"Заявка уже обработана: {status}", show_alert=True)
            await edit_review_message(query.message, base_text + f"\n\nСтатус: <b>{html.escape(status)}</b>")
            return
        await query.answer("Заявка отклонена, средства возвращены.", show_alert=True)
        await edit_review_message(query.message, base_text + f"\n\n<b>Отказано</b>\nАдмин: <code>{query.from_user.id}</code>\nВозврат: <b>{fmt_money(amount or 0)}</b>")
        await log_purchase("admin_action", action=f"Отклонена заявка #{order_id}: {service_label}, возврат {fmt_money(amount or 0)}", admin_id=query.from_user.id)
        try:
            await bot.send_message(
                user_id,
                f"{ICON_BLOCK} <b>Заявка отклонена</b>\n\n"
                f"<b>Услуга:</b> {html.escape(service_label)}\n"
                f"<b>Возврат:</b> {fmt_money(amount or 0)}\n"
                f"<b>Текущий баланс:</b> {fmt_money(new_balance or 0)}\n\n"
                "Если вы считаете, что это ошибка, напишите в поддержку.",
                reply_markup=support_kb(),
            )
        except Exception:
            logger.exception("Could not notify user %s about rejected service order #%s", user_id, order_id)
        return

    await query.answer("Неизвестное действие.", show_alert=True)


@dp.callback_query(F.data == "menu_balance")
async def menu_balance(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    text = (
        f"{ICON_COIN} <b>Баланс:</b> {fmt_money(await get_balance(query.from_user.id))}"
    )
    await safe_edit(query.message, text, back_to_main_kb(is_admin(query.from_user.id)))


async def call_crypto_pay(method: str, params: dict = None) -> dict:
    """Вспомогательная функция для запросов к Crypto Pay API."""
    if not settings.cryptopay_token:
        logger.error("CRYPTOPAY_TOKEN не настроен!")
        return {"ok": False, "error": "Token missing"}
    
    url = f"https://pay.crypt.bot/api/{method}"
    headers = {"Crypto-Pay-API-Token": settings.cryptopay_token}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=params, headers=headers) as resp:
                try:
                    payload = await resp.json()
                except Exception as exc:
                    body = await resp.text()
                    logger.exception("CryptoPay returned non-json response for %s: status=%s body=%s", method, resp.status, body[:500])
                    return {"ok": False, "error": f"Invalid JSON response: {exc}"}
                if resp.status >= 400:
                    logger.error("CryptoPay HTTP error for %s: status=%s payload=%s", method, resp.status, payload)
                return payload
    except Exception as exc:
        logger.exception("CryptoPay request failed for %s", method)
        return {"ok": False, "error": str(exc)}


async def call_heleket(method: str, params: dict) -> dict:
    """Send a signed request to the Heleket Merchant API."""
    if not settings.heleket_merchant_uuid or not settings.heleket_payment_api_key:
        logger.error("Heleket credentials are not configured")
        return {"state": 1, "message": "Credentials missing"}

    body = json.dumps(params, ensure_ascii=False, separators=(",", ":"))
    encoded_body = base64.b64encode(body.encode("utf-8")).decode("ascii")
    signature = hashlib.md5((encoded_body + settings.heleket_payment_api_key).encode("utf-8")).hexdigest()
    headers = {
        "merchant": settings.heleket_merchant_uuid,
        "sign": signature,
        "Content-Type": "application/json",
    }
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(f"https://api.heleket.hk/v1/{method}", data=body.encode("utf-8"), headers=headers, timeout=15, allow_redirects=False) as resp:
                try:
                    payload = await resp.json(content_type=None)
                except Exception:
                    payload = {"state": 1, "message": (await resp.text())[:500]}
                if resp.status >= 400:
                    logger.error("Heleket HTTP error for %s: status=%s payload=%s", method, resp.status, payload)
                return payload
    except Exception as exc:
        logger.exception("Heleket request failed for %s", method)
        return {"state": 1, "message": str(exc)}


def heleket_success(response: dict) -> bool:
    return isinstance(response, dict) and str(response.get("state")) == "0" and isinstance(response.get("result"), dict)


@dp.callback_query(F.data == "user_topup_start")
async def user_topup_start(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer()
    await state.clear()
    text = (
        f"<b>{ICON_WALLET} Пополнение баланса</b>\n\n"
        f"{ICON_COIN} <b>Текущий баланс:</b> {fmt_money(await get_balance(query.from_user.id))}\n\n"
        "Выберите метод пополнения:"
    )
    await safe_edit(query.message, text, topup_methods_keyboard())


@dp.callback_query(F.data == "user_topup_methods")
async def user_topup_methods(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer()
    await state.clear()
    text = (
        f"<b>{ICON_WALLET} Пополнение баланса</b>\n\n"
        f"{ICON_COIN} <b>Текущий баланс:</b> {fmt_money(await get_balance(query.from_user.id))}\n\n"
        "Выберите метод пополнения:"
    )
    await safe_edit(query.message, text, topup_methods_keyboard())


@dp.callback_query(F.data == "topup_other")
async def topup_other(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    if not settings.feature_topup_other:
        await query.answer("Этот способ пополнения временно недоступен.", show_alert=True)
        return
    await query.answer()
    await state.clear()
    text = (
        "<b>Другие способы пополнения</b>\n\n"
        "Доступны карты Беларуси, Казахстана и Узбекистана.\n"
        "Также возможно пополнение криптовалютой по адресу.\n\n"
        "Напишите в поддержку — оператор подскажет актуальные реквизиты и поможет с оплатой."
    )
    await safe_edit(query.message, text, topup_other_kb())


@dp.callback_query(F.data == "cancel_topup_receipt")
async def cancel_topup_receipt(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer("Пополнение отменено.")
    await state.clear()
    await show_home(query)


@dp.callback_query(F.data.startswith("topup_method:"))
async def user_topup_method(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer()
    method = query.data.split(":", 1)[1]
    if not is_topup_method_enabled(method):
        await query.answer("Этот способ пополнения временно недоступен.", show_alert=True)
        await safe_edit(
            query.message,
            f"<b>{ICON_WALLET} Пополнение баланса</b>\n\n"
            f"{ICON_COIN} <b>Текущий баланс:</b> {fmt_money(await get_balance(query.from_user.id))}\n\n"
            "Выберите метод пополнения:",
            topup_methods_keyboard(),
        )
        return
    await state.update_data(topup_method=method)
    await state.set_state(UserTopUpStates.waiting_amount)
    currency = settings.currency
    text = (
        f"{topup_method_icon(method)} <b>{html.escape(topup_method_title(method))}</b>\n\n"
        f"Введите любую сумму пополнения в {html.escape(currency)}."
    )
    await safe_edit(query.message, text, cancel_flow_kb("user_topup_methods"))


@dp.message(UserTopUpStates.waiting_amount)
async def user_topup_amount(message: Message, state: FSMContext):
    await ensure_known_user(message)
    data = await state.get_data()
    method = data.get("topup_method")
    if method not in {"ru", "ua", "crypto", "heleket"} or not is_topup_method_enabled(method):
        await state.clear()
        await message.answer("Метод пополнения не выбран. Откройте пополнение заново.", reply_markup=topup_methods_keyboard())
        return

    credit_amount = parse_float(message.text)
    if credit_amount is None or credit_amount < MIN_CRYPTO_TOPUP_AMOUNT:
        await message.answer(
            f"Введите корректную сумму. Минимум: {MIN_CRYPTO_TOPUP_AMOUNT:g} {html.escape(settings.cryptopay_fiat)}."
        )
        return

    if method in {"ru", "ua"}:
        quote = await build_topup_quote(method, credit_amount)
        await state.update_data(
            topup_payment_amount=quote["payment_amount"],
            topup_credit_amount=quote["credit_amount"],
            topup_currency=quote["payment_currency"],
            topup_rate=quote["rate"],
            topup_rate_source=quote["rate_source"],
        )
        # Do not switch to receipt mode until the user has actually received
        # the payment details. Previously a transient Telegram/API error here
        # left the FSM waiting for a receipt although no requisites were shown.
        try:
            await message.answer(manual_topup_requisites(method, quote), reply_markup=topup_receipt_kb())
        except Exception:
            logger.exception(
                "Could not send manual topup requisites | user=%s method=%s",
                message.from_user.id,
                method,
            )
            try:
                await message.answer(
                    "Не удалось отправить реквизиты. Попробуйте ещё раз отправить сумму.",
                    reply_markup=cancel_flow_kb("user_topup_methods"),
                )
            except Exception:
                logger.exception("Could not notify user %s about topup requisites failure", message.from_user.id)
            return
        await state.set_state(UserTopUpStates.waiting_receipt)
        return

    if method == "heleket":
        order_id = f"hk-{message.from_user.id}-{uuid.uuid4().hex}"
        response = await call_heleket("payment", {
            "amount": f"{credit_amount:.2f}",
            "currency": "USD",
            "order_id": order_id,
            "lifetime": 3600,
            "subtract": 100,
            "is_payment_multiple": True,
            "additional_data": f"Telegram user {message.from_user.id}",
        })
        if not heleket_success(response):
            logger.error("Heleket payment creation failed: %s", response)
            await message.answer("Не удалось создать счет Heleket. Попробуйте позже.")
            return

        invoice = response["result"]
        invoice_id = str(invoice.get("uuid") or "")
        pay_url = str(invoice.get("url") or "")
        if not invoice_id or not pay_url:
            logger.error("Heleket returned incomplete invoice: %s", invoice)
            await message.answer("Не удалось получить ссылку на оплату. Попробуйте позже.")
            return
        await create_heleket_invoice(
            invoice_id=invoice_id,
            order_id=order_id,
            user_id=message.from_user.id,
            amount=credit_amount,
            currency="USD",
            pay_url=pay_url,
        )
        text = (
            f"{ICON_CRYPTO} <b>Счет Heleket создан</b>\n\n"
            f"<b>Сумма:</b> {fmt_money(credit_amount)}\n"
            "<b>Статус:</b> ожидает оплаты\n\n"
            f"После оплаты {ICON_COIN} баланс будет пополнен автоматически."
        )
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Оплатить", url=pay_url, icon_custom_emoji_id=BTN_ICON_PAY)],
            [InlineKeyboardButton(text="В меню", callback_data="user_topup_methods", icon_custom_emoji_id=BTN_ICON_BACK)],
        ])
        await message.answer(text, reply_markup=kb)
        await state.clear()
        return

    # Создаем инвойс через Crypto Pay
    res = await call_crypto_pay("createInvoice", {
        "amount": str(credit_amount),
        "fiat": settings.cryptopay_fiat,
        "currency_type": "fiat",
        "description": f"Пополнение баланса Stryx Shop (User ID: {message.from_user.id})"
    })

    if not res.get("ok"):
        logger.error(f"CryptoPay error: {res}")
        await message.answer("Не удалось создать счет. Попробуйте позже.")
        return

    invoice = res["result"]
    pay_url = invoice["pay_url"]
    invoice_id = str(invoice["invoice_id"])
    await create_crypto_invoice(
        invoice_id=invoice_id,
        user_id=message.from_user.id,
        amount=credit_amount,
        fiat=settings.cryptopay_fiat,
        pay_url=pay_url,
    )

    text = (
        f"{ICON_CRYPTOPAY} <b>Счет Crypto Bot создан</b>\n\n"
        f"<b>Сумма:</b> {credit_amount:.2f} {html.escape(settings.cryptopay_fiat)}\n"
        "<b>Статус:</b> ожидает оплаты\n\n"
        f"После оплаты {ICON_COIN} баланс будет пополнен автоматически."
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Оплатить", url=pay_url, icon_custom_emoji_id=BTN_ICON_PAY)],
        [InlineKeyboardButton(text="Отменить", callback_data=f"crypto_cancel:{invoice_id}", icon_custom_emoji_id=BTN_ICON_CANCEL)]
    ])
    await message.answer(text, reply_markup=kb)
    await state.clear()


@dp.message(UserTopUpStates.waiting_receipt)
async def user_topup_receipt(message: Message, state: FSMContext):
    await ensure_known_user(message)
    data = await state.get_data()
    method = data.get("topup_method")
    payment_amount = float(data.get("topup_payment_amount") or 0)
    credit_amount = float(data.get("topup_credit_amount") or 0)
    currency = data.get("topup_currency") or topup_currency(method)
    if method not in {"ru", "ua"} or payment_amount <= 0 or credit_amount <= 0:
        await state.clear()
        await message.answer("Заявка устарела. Создайте пополнение заново.", reply_markup=topup_methods_keyboard())
        return

    receipt_type = ""
    receipt_file_id = ""
    if message.photo:
        receipt_type = "photo"
        receipt_file_id = message.photo[-1].file_id
    elif message.document:
        document = message.document
        mime_type = (document.mime_type or "").lower()
        file_name = (document.file_name or "").lower()
        if mime_type not in {"application/pdf", "image/jpeg", "image/png", "image/webp"} and not file_name.endswith((".pdf", ".jpg", ".jpeg", ".png", ".webp")):
            await message.answer("Отправьте фото чека или PDF-файл.")
            return
        receipt_type = "document"
        receipt_file_id = document.file_id
    else:
        await message.answer("Отправьте фото чека или PDF-файл одним сообщением.")
        return

    request_id = await create_topup_request(
        user_id=message.from_user.id,
        username=message.from_user.username,
        first_name=message.from_user.first_name,
        method=method,
        amount=payment_amount,
        currency=currency,
        credit_amount=credit_amount,
        receipt_type=receipt_type,
        receipt_file_id=receipt_file_id,
    )
    caption = topup_request_caption(
        request_id,
        user=message.from_user,
        method=method,
        payment_amount=payment_amount,
        currency=currency,
        credit_amount=credit_amount,
    )
    try:
        if receipt_type == "photo":
            await bot.send_photo(topup_chat_id(method), receipt_file_id, caption=caption, reply_markup=topup_review_kb(request_id, message.from_user.id, message.from_user.username))
        else:
            await bot.send_document(topup_chat_id(method), receipt_file_id, caption=caption, reply_markup=topup_review_kb(request_id, message.from_user.id, message.from_user.username))
    except Exception as exc:
        logger.exception("Could not send topup request #%s", request_id)
        await message.answer(
            f"{ICON_BLOCK} <b>Не удалось передать чек оператору</b>\n\n"
            "Чек получен, но заявка не была отправлена на проверку. "
            "Напишите в поддержку, чтобы мы быстро разобрались.",
            reply_markup=support_kb(),
        )
        await state.clear()
        return

    await state.clear()
    await message.answer(
        "<b>Заявка принята</b>\n\n"
        "Чек отправлен на проверку. После подтверждения баланс обновится.",
        reply_markup=support_kb(),
    )

@dp.callback_query(F.data.startswith("crypto_cancel:"))
async def crypto_cancel(query: CallbackQuery):
    await ensure_known_user(query)
    try:
        invoice_id = query.data.split(":", 1)[1]
    except IndexError:
        await query.answer("Счет не найден.", show_alert=True)
        return
    invoice = await get_crypto_invoice(invoice_id)
    if not invoice or int(invoice["user_id"]) != query.from_user.id:
        await query.answer("Счет не найден.", show_alert=True)
        return
    if invoice["status"] == "paid":
        await query.answer("Этот счет уже оплачен.", show_alert=True)
        return
    if invoice["status"] in {"cancelled", "expired"}:
        await query.answer("Счет уже закрыт.", show_alert=True)
        return
    result = await call_crypto_pay("deleteInvoice", {"invoice_id": invoice_id})
    if not result.get("ok"):
        await query.answer("Не удалось отменить счет. Попробуйте позже.", show_alert=True)
        return
    await update_crypto_invoice_status(invoice_id, "cancelled")
    await query.answer("Счет отменен.")
    await safe_edit(query.message, "<b>Счет отменен.</b> Создайте новый, если хотите пополнить баланс.", topup_methods_keyboard())

@dp.callback_query(F.data.startswith("check_pay:"))
async def check_pay_callback(query: CallbackQuery):
    if not FEATURE_TOPUP_CRYPTO:
        await query.answer("Crypto Bot временно недоступен.", show_alert=True)
        return
    parts = query.data.split(":")
    invoice_id = parts[1]
    saved_invoice = await get_crypto_invoice(invoice_id)
    if not saved_invoice:
        await query.answer("Счет устарел. Создайте новый.", show_alert=True)
        await safe_edit(query.message, "<b>Счет не найден.</b> Создайте новое пополнение.", back_to_main_kb(is_admin(query.from_user.id)))
        return
    if int(saved_invoice["user_id"]) != int(query.from_user.id):
        await query.answer("Этот счет создан другим пользователем.", show_alert=True)
        return
    
    res = await call_crypto_pay("getInvoices", {"invoice_ids": invoice_id})
    items = ((res.get("result") or {}).get("items") or []) if isinstance(res, dict) else []
    if not res.get("ok") or not items:
        logger.warning("CryptoPay invoice check failed: invoice=%s response=%s", invoice_id, res)
        await query.answer("Счет не найден.", show_alert=True)
        return

    invoice = items[0]
    status = invoice["status"]

    if status == "paid":
        processed, _new_balance, reason, amount = await process_crypto_topup(invoice_id, query.from_user.id)
        if not processed:
            if reason == "wrong_user":
                await query.answer("Этот счет создан другим пользователем.", show_alert=True)
                return
            if reason == "not_found":
                await query.answer("Счет устарел. Создайте новый.", show_alert=True)
                return
            await query.answer("Этот счет уже был зачислен.", show_alert=True)
            await show_home(query)
            return
        await log_purchase("crypto_topup", user_id=query.from_user.id, invoice_id=invoice_id, amount=amount)
        await query.answer("Оплата получена. Баланс пополнен.", show_alert=True)
        await show_home(query)
    elif status == "expired":
        await update_crypto_invoice_status(invoice_id, "expired")
        await query.answer("Время оплаты счета истекло.", show_alert=True)
        await safe_edit(query.message, "<b>Счет просрочен.</b> Попробуйте создать новый.", back_to_main_kb(is_admin(query.from_user.id)))
    else:
        await update_crypto_invoice_status(invoice_id, str(status))
        await query.answer("Оплата еще не поступила. Попробуйте через минуту.", show_alert=True)


@dp.callback_query(F.data.startswith("topup_approve:"))
async def topup_approve_start(query: CallbackQuery):
    if not await can_review_topup(query):
        await query.answer("Нет доступа.", show_alert=True)
        return
    request_id = int(query.data.split(":", 1)[1])
    request = await get_topup_request(request_id)
    if not request:
        await query.answer("Заявка не найдена.", show_alert=True)
        return
    if request["status"] != "pending":
        await query.answer(f"Заявка уже обработана: {request['status']}", show_alert=True)
        return
    await query.answer()
    text = topup_request_caption_from_row(request) + "\n\n<b>Вы уверены, что хотите одобрить эту заявку?</b>"
    await edit_review_message(query.message, text, topup_confirm_kb("approve", request_id, int(request["user_id"]), request["username"]))


@dp.callback_query(F.data.startswith("topup_reject:"))
async def topup_reject_start(query: CallbackQuery):
    if not await can_review_topup(query):
        await query.answer("Нет доступа.", show_alert=True)
        return
    request_id = int(query.data.split(":", 1)[1])
    request = await get_topup_request(request_id)
    if not request:
        await query.answer("Заявка не найдена.", show_alert=True)
        return
    if request["status"] != "pending":
        await query.answer(f"Заявка уже обработана: {request['status']}", show_alert=True)
        return
    await query.answer()
    text = topup_request_caption_from_row(request) + "\n\n<b>Вы уверены, что хотите отказать по этой заявке?</b>"
    await edit_review_message(query.message, text, topup_confirm_kb("reject", request_id, int(request["user_id"]), request["username"]))


@dp.callback_query(F.data.startswith("topup_cancel:"))
async def topup_cancel_review(query: CallbackQuery):
    if not await can_review_topup(query):
        await query.answer("Нет доступа.", show_alert=True)
        return
    request_id = int(query.data.split(":", 1)[1])
    request = await get_topup_request(request_id)
    if not request:
        await query.answer("Заявка не найдена.", show_alert=True)
        return
    await query.answer("Действие отменено.")
    await edit_review_message(
        query.message,
        topup_request_caption_from_row(request),
        topup_review_kb(request_id, int(request["user_id"]), request["username"]),
    )


@dp.callback_query(F.data.startswith("topup_confirm:"))
async def topup_confirm_action(query: CallbackQuery):
    if not await can_review_topup(query):
        await query.answer("Нет доступа.", show_alert=True)
        return
    _, action, request_id_raw = query.data.split(":", 2)
    request_id = int(request_id_raw)
    request = await get_topup_request(request_id)
    if not request:
        await query.answer("Заявка не найдена.", show_alert=True)
        return

    base_text = topup_request_caption_from_row(request)
    if action == "approve":
        ok, status, amount, user_id, currency = await approve_topup_request(request_id, query.from_user.id)
        if not ok:
            await query.answer(f"Заявка уже обработана: {status}", show_alert=True)
            await edit_review_message(query.message, base_text + f"\n\nСтатус: <b>{html.escape(status)}</b>")
            return
        await query.answer("Баланс зачислен.", show_alert=True)
        await edit_review_message(query.message, base_text + f"\n\n<b>Одобрено</b>\nАдмин: <code>{query.from_user.id}</code>")
        await log_purchase("admin_action", action=f"Одобрена заявка пополнения #{request_id} на {fmt_money(amount)}", admin_id=query.from_user.id)
        new_balance = await get_balance(user_id)
        try:
            await send_payment_success(
                user_id,
                float(amount or 0),
                new_balance,
                provider=topup_method_title(str(request["method"])),
            )
        except Exception:
            logger.exception("Could not notify user %s about approved topup #%s", user_id, request_id)
        return

    if action == "reject":
        ok, status, amount, user_id, currency = await reject_topup_request(request_id, query.from_user.id)
        if not ok:
            await query.answer(f"Заявка уже обработана: {status}", show_alert=True)
            await edit_review_message(query.message, base_text + f"\n\nСтатус: <b>{html.escape(status)}</b>")
            return
        await query.answer("Заявка отклонена.", show_alert=True)
        await edit_review_message(query.message, base_text + f"\n\n<b>Отклонено</b>\nАдмин: <code>{query.from_user.id}</code>")
        await log_purchase("admin_action", action=f"Отклонена заявка пополнения #{request_id}", admin_id=query.from_user.id)
        try:
            await bot.send_message(
                user_id,
                f"{ICON_BLOCK} <b>Пополнение отклонено</b>\n\n"
                "Заявка не прошла проверку. "
                "Если вы считаете, что это ошибка, напишите в поддержку.",
                reply_markup=support_kb(),
            )
        except Exception:
            logger.exception("Could not notify user %s about rejected topup #%s", user_id, request_id)
        return

    await query.answer("Неизвестное действие.", show_alert=True)


@dp.callback_query(F.data == "drops_menu")
async def drops_menu(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id):
        await query.answer("Нет доступа.", show_alert=True)
        return
    await query.answer()
    await state.clear()
    await safe_edit(
        query.message,
        "<b>Доступ к заявкам</b>\n\n"
        "Эти пользователи могут одобрять и отклонять заявки на пополнение в чатах заявок.",
        drops_menu_kb(await build_drops_rows()),
    )


@dp.callback_query(F.data == "drops_add")
async def drops_add_start(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id):
        await query.answer("Нет доступа.", show_alert=True)
        return
    await query.answer()
    await state.set_state(AdminDropsStates.waiting_user_id)
    await safe_edit(query.message, "<b>Добавить доступ</b>\n\nОтправьте ID пользователя.", cancel_flow_kb("drops_menu"))


@dp.message(AdminDropsStates.waiting_user_id)
async def drops_add_finish(message: Message, state: FSMContext):
    await ensure_known_user(message)
    if not is_admin(message.from_user.id):
        return
    text = (message.text or "").strip()
    if not text.isdigit():
        await message.answer("Отправьте числовой ID.")
        return
    user_id = int(text)
    added = await add_topup_reviewer(user_id, message.from_user.id)
    await state.clear()
    if added:
        await message.answer(f"Доступ добавлен: <code>{user_id}</code>", reply_markup=drops_menu_kb(await build_drops_rows()))
    else:
        await message.answer(f"У пользователя уже есть доступ: <code>{user_id}</code>", reply_markup=drops_menu_kb(await build_drops_rows()))


@dp.callback_query(F.data.startswith("drops_user:"))
async def drops_user_view(query: CallbackQuery):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id):
        await query.answer("Нет доступа.", show_alert=True)
        return
    user_id = int(query.data.split(":", 1)[1])
    await query.answer()
    user = await get_user(user_id)
    label = user["username"] if user and user["username"] else None
    text = (
        "<b>Доступ к заявкам</b>\n\n"
        f"User ID: <code>{user_id}</code>\n"
        f"Username: @{html.escape(label) if label else '—'}"
    )
    await safe_edit(query.message, text, drop_manage_kb(user_id))


@dp.callback_query(F.data.startswith("drops_remove:"))
async def drops_remove(query: CallbackQuery):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id):
        await query.answer("Нет доступа.", show_alert=True)
        return
    user_id = int(query.data.split(":", 1)[1])
    removed = await remove_topup_reviewer(user_id)
    await query.answer("Доступ удален." if removed else "Доступ не найден.", show_alert=True)
    await safe_edit(
        query.message,
        "<b>Доступ к заявкам</b>\n\n"
        "Эти пользователи могут одобрять и отклонять заявки на пополнение в чатах заявок.",
        drops_menu_kb(await build_drops_rows()),
    )


@dp.callback_query(F.data == "menu_help")
async def menu_help(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    text = f"{ICON_HELP} <b>Помощь</b>\n\nМатериалы и поддержка:"
    await safe_edit(query.message, text, help_menu_kb(is_admin(query.from_user.id)))


@dp.callback_query(F.data == "menu_referral")
async def menu_referral(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    stats = await get_referral_stats(query.from_user.id)
    link = await referral_link_for_user(query.from_user.id)
    text = (
        "<b>Реферальная программа</b>\n\n"
        f"Получайте <b>{REFERRAL_PERCENT:g}%</b> с каждой успешной покупки аккаунта вашим приглашённым.\n\n"
        f"<b>Ваша ссылка:</b>\n<code>{html.escape(link)}</code>\n\n"
        f"<b>Приглашено:</b> {stats['referrals']}\n"
        f"<b>Доступно к выводу:</b> {fmt_money(float(stats['pending_amount']))}"
    )
    await safe_edit(query.message, text, referral_menu_kb(is_admin(query.from_user.id)))


@dp.callback_query(F.data == "referral_withdraw")
async def referral_withdraw(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    result = await create_referral_withdrawal(query.from_user.id)
    if not result.get("ok"):
        reason = result.get("reason")
        if reason == "already_pending":
            await query.answer("Заявка уже на проверке.", show_alert=True)
        elif reason == "no_funds":
            await query.answer("Пока нечего выводить.", show_alert=True)
        else:
            await query.answer("Не удалось создать заявку.", show_alert=True)
        return

    withdrawal_id = int(result["withdrawal_id"])
    await send_referral_withdrawal_log(withdrawal_id)
    await safe_edit(
        query.message,
        "<b>Заявка отправлена</b>\n\n"
        f"Сумма к выводу: <b>{fmt_money(float(result['amount']))}</b>\n"
        "После одобрения сумма поступит на ваш баланс.",
        referral_menu_kb(is_admin(query.from_user.id)),
    )


@dp.callback_query(F.data.startswith("ref_withdraw_approve:"))
async def referral_withdraw_approve(query: CallbackQuery):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id):
        await query.answer("Нет доступа.", show_alert=True)
        return
    withdrawal_id = int(query.data.split(":", 1)[1])
    data = await get_referral_withdrawal(withdrawal_id)
    if not data:
        await query.answer("Заявка не найдена.", show_alert=True)
        return
    await query.answer()
    text = referral_withdrawal_caption(data, data["rewards"]) + "\n\n<b>Подтвердить одобрение?</b>"
    await edit_review_message(query.message, text, referral_withdraw_confirm_kb("approve", withdrawal_id, data["withdrawal"]["username"]))


@dp.callback_query(F.data.startswith("ref_withdraw_reject:"))
async def referral_withdraw_reject(query: CallbackQuery):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id):
        await query.answer("Нет доступа.", show_alert=True)
        return
    withdrawal_id = int(query.data.split(":", 1)[1])
    data = await get_referral_withdrawal(withdrawal_id)
    if not data:
        await query.answer("Заявка не найдена.", show_alert=True)
        return
    await query.answer()
    text = referral_withdrawal_caption(data, data["rewards"]) + "\n\n<b>Отклонить заявку?</b>"
    await edit_review_message(query.message, text, referral_withdraw_confirm_kb("reject", withdrawal_id, data["withdrawal"]["username"]))


@dp.callback_query(F.data.startswith("ref_withdraw_cancel:"))
async def referral_withdraw_cancel(query: CallbackQuery):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id):
        await query.answer("Нет доступа.", show_alert=True)
        return
    withdrawal_id = int(query.data.split(":", 1)[1])
    data = await get_referral_withdrawal(withdrawal_id)
    if not data:
        await query.answer("Заявка не найдена.", show_alert=True)
        return
    await query.answer("Отменено.")
    await edit_review_message(query.message, referral_withdrawal_caption(data, data["rewards"]), referral_withdraw_review_kb(withdrawal_id, data["withdrawal"]["username"]))


@dp.callback_query(F.data.startswith("ref_withdraw_confirm:"))
async def referral_withdraw_confirm(query: CallbackQuery):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id):
        await query.answer("Нет доступа.", show_alert=True)
        return
    try:
        _, action, withdrawal_id_raw = query.data.split(":", 2)
        withdrawal_id = int(withdrawal_id_raw)
    except Exception:
        await query.answer("Некорректная заявка.", show_alert=True)
        return

    data_before = await get_referral_withdrawal(withdrawal_id)
    if not data_before:
        await query.answer("Заявка не найдена.", show_alert=True)
        return
    base_text = referral_withdrawal_caption(data_before, data_before["rewards"])

    if action == "approve":
        result = await approve_referral_withdrawal(withdrawal_id, query.from_user.id)
        if not result.get("ok"):
            await query.answer("Заявка уже обработана.", show_alert=True)
            data = await get_referral_withdrawal(withdrawal_id)
            if data:
                await edit_review_message(query.message, referral_withdrawal_caption(data, data["rewards"]))
            return
        await query.answer("Одобрено.", show_alert=True)
        await edit_review_message(query.message, base_text + f"\n\n<b>Одобрено</b>\nАдмин: <code>{query.from_user.id}</code>")
        try:
            await bot.send_message(
                int(result["user_id"]),
                f"{ICON_SUCCESS} <b>Реферальный вывод одобрен</b>\n\n"
                f"На баланс зачислено: <b>{fmt_money(float(result['amount']))}</b>\n"
                f"{ICON_COIN} <b>Текущий баланс:</b> {fmt_money(float(result['balance']))}",
                reply_markup=menu_only_kb(is_admin(int(result["user_id"]))),
            )
        except Exception:
            logger.exception("Could not notify user about referral withdrawal #%s", withdrawal_id)
        await log_purchase("admin_action", action=f"Одобрен вывод реферальных #{withdrawal_id} на {fmt_money(float(result['amount']))}", admin_id=query.from_user.id)
        return

    if action == "reject":
        result = await reject_referral_withdrawal(withdrawal_id, query.from_user.id)
        if not result.get("ok"):
            await query.answer("Заявка уже обработана.", show_alert=True)
            data = await get_referral_withdrawal(withdrawal_id)
            if data:
                await edit_review_message(query.message, referral_withdrawal_caption(data, data["rewards"]))
            return
        await query.answer("Отклонено.", show_alert=True)
        await edit_review_message(query.message, base_text + f"\n\n<b>Отклонено</b>\nАдмин: <code>{query.from_user.id}</code>")
        try:
            await bot.send_message(
                int(result["user_id"]),
                "<b>Заявка на вывод отклонена</b>\n\n"
                "Средства вернулись в раздел «Доступно к выводу».",
                reply_markup=menu_only_kb(is_admin(int(result["user_id"]))),
            )
        except Exception:
            logger.exception("Could not notify user about rejected referral withdrawal #%s", withdrawal_id)
        await log_purchase("admin_action", action=f"Отклонен вывод реферальных #{withdrawal_id}", admin_id=query.from_user.id)
        return

    await query.answer("Неизвестное действие.", show_alert=True)


async def render_cart(query: CallbackQuery, state: FSMContext | None = None) -> None:
    cart_back_callback = ""
    if state is not None:
        state_data = await state.get_data()
        cart_back_callback = str(state_data.get("cart_picker_back_callback") or "")
    items = await list_cart_items(query.from_user.id)
    if not items:
        await safe_edit(
            query.message,
            f"{ICON_CART_BUTTON} <b>Корзина</b>\n\nПока пусто.",
            cart_kb(can_checkout=False, back_callback=cart_back_callback or None),
        )
        return

    total = sum(float(item["price"]) for item in items if item["status"] == "available")
    unavailable_count = sum(1 for item in items if item["status"] != "available")
    lines = [
        f"{ICON_CART_BUTTON} <b>Корзина</b>",
        "",
        f"Товаров: <b>{len(items)}</b>",
        f"К оплате: <b>{fmt_money(total)}</b>",
        f"{ICON_COIN} Баланс: <b>{fmt_money(await get_balance(query.from_user.id))}</b>",
    ]
    if unavailable_count:
        lines.append(f"\n{ICON_NOTICE} Недоступных товаров: <b>{unavailable_count}</b>. Их нужно удалить из корзины.")
    lines.append("")
    grouped_items: dict[tuple[str, str, float, str], dict[str, object]] = {}
    for item in items:
        status = str(item["status"])
        key = (
            str(item["title"] or "Товар"),
            str(item["country"] or "—"),
            float(item["price"]),
            status,
        )
        bucket = grouped_items.setdefault(
            key,
            {
                "title": key[0],
                "country": key[1],
                "price": key[2],
                "status": status,
                "count": 0,
                "total": 0.0,
            },
        )
        bucket["count"] = int(bucket["count"]) + 1
        if status == "available":
            bucket["total"] = float(bucket["total"]) + float(item["price"])

    for idx, group in enumerate(grouped_items.values(), 1):
        status_note = "" if group["status"] == "available" else " недоступен"
        lines.append(
            f"{idx}. <b>{html.escape(str(group['title']))}</b> • "
            f"{html.escape(str(group['country']))} • "
            f"{int(group['count'])} шт • "
            f"{fmt_money(float(group['total']))}{status_note}"
        )

    await safe_edit(
        query.message,
        "\n".join(lines),
        cart_kb(
            can_checkout=any(item["status"] == "available" for item in items),
            can_clear=True,
            checkout_count=sum(1 for item in items if item["status"] == "available"),
            back_callback=cart_back_callback or None,
        ),
    )


async def refresh_cart_unavailable_items(user_id: int) -> tuple[list[int], list[int]]:
    """Replace stale cart rows with currently available accounts from the same department."""
    replaced: list[int] = []
    removed: list[int] = []
    for item in await list_cart_items(user_id):
        if item["status"] == "available":
            continue
        old_product_id = int(item["product_id"])
        await remove_product_from_cart(user_id, old_product_id)
        ok, _reason, new_product_id = await add_product_group_to_cart(user_id, old_product_id)
        if ok and new_product_id is not None:
            replaced.append(int(new_product_id))
        else:
            removed.append(old_product_id)
    return replaced, removed


@dp.callback_query(F.data == "menu_cart")
async def menu_cart(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer()
    await render_cart(query, state)


@dp.callback_query(F.data.startswith("cart_add:"))
async def cart_add(query: CallbackQuery):
    await ensure_known_user(query)
    try:
        product_id = int(query.data.split(":", 1)[1])
    except ValueError:
        await query.answer("Некорректный товар.", show_alert=True)
        return

    ok, reason = await add_product_to_cart(query.from_user.id, product_id)
    if ok:
        await query.answer("Добавлено в корзину.")
        return
    if reason == "already_in_cart":
        await query.answer("Этот товар уже в корзине.", show_alert=True)
        return
    if reason == "not_available":
        await query.answer("Товар уже недоступен.", show_alert=True)
        return
    await query.answer("Товар не найден.", show_alert=True)


@dp.callback_query(F.data.startswith("cart_add_group:"))
async def cart_add_group(query: CallbackQuery):
    await ensure_known_user(query)
    try:
        sample_product_id = int(query.data.split(":", 1)[1])
    except ValueError:
        await query.answer("Некорректный товар.", show_alert=True)
        return

    ok, reason, product_id = await add_product_group_to_cart(query.from_user.id, sample_product_id)
    if ok:
        await query.answer(f"Добавлено в корзину: #{product_id}.")
        return
    if reason == "already_in_cart":
        await query.answer("Все доступные аккаунты этого типа уже в корзине.", show_alert=True)
        return
    if reason == "not_available":
        await query.answer("Этот тип товара закончился.", show_alert=True)
        return
    await query.answer("Товар не найден.", show_alert=True)


async def add_product_group_quantity_to_cart(user_id: int, sample_product_id: int, quantity: int) -> tuple[int, str]:
    added = 0
    last_reason = "ok"
    for _ in range(max(0, quantity)):
        ok, reason, _product_id = await add_product_group_to_cart(user_id, sample_product_id)
        if not ok:
            last_reason = reason
            break
        added += 1
    return added, last_reason


@dp.callback_query(F.data.startswith("cart_add_group_qty:"))
async def cart_add_group_quantity(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    try:
        _, sample_id_raw, qty_raw = query.data.split(":", 2)
        sample_product_id = int(sample_id_raw)
        quantity = int(qty_raw)
    except ValueError:
        await query.answer("Некорректное количество.", show_alert=True)
        return
    if quantity <= 0:
        await query.answer("Количество должно быть больше 0.", show_alert=True)
        return
    stock_count, in_cart_count, available_to_add = await get_department_cart_capacity(query.from_user.id, sample_product_id)
    if stock_count <= 0:
        await query.answer("Все доступные аккаунты этого типа уже в корзине или закончились.", show_alert=True)
        return
    if available_to_add <= 0:
        await query.answer("Вы уже добавили всё текущее наличие этого типа в корзину.", show_alert=True)
        return
    if quantity > available_to_add:
        await query.answer(f"Нельзя добавить больше. В корзине: {in_cart_count}, можно добавить ещё: {available_to_add}.", show_alert=True)
        return
    data = await state.get_data()
    cart_back_callback = str(data.get("cart_picker_back_callback") or "")
    added, reason = await add_product_group_quantity_to_cart(query.from_user.id, sample_product_id, quantity)
    if added == quantity:
        await query.answer("Добавлено в корзину.")
        group = await get_product_department(sample_product_id)
        title = html.escape(group["title"] if group else "товар")
        await safe_edit(
            query.message,
            f"<b>Добавлено в корзину</b>\n\n"
            f"<b>{title}</b>\n"
            f"Количество: <b>{added}</b>\n\n"
            "Оплатить можно через корзину.",
            open_cart_kb(cart_back_callback or None),
        )
        return
    if added > 0:
        await query.answer(f"Добавлено только {added}: больше свободных нет.", show_alert=True)
        group = await get_product_department(sample_product_id)
        title = html.escape(group["title"] if group else "товар")
        await safe_edit(
            query.message,
            f"<b>Добавлено в корзину</b>\n\n"
            f"<b>{title}</b>\n"
            f"Количество: <b>{added}</b>\n\n"
            "Оплатить можно через корзину.",
            open_cart_kb(cart_back_callback or None),
        )
        return
    if reason == "already_in_cart":
        await query.answer("Все доступные аккаунты этого типа уже в корзине.", show_alert=True)
        return
    if reason == "not_available":
        await query.answer("Этот тип товара закончился.", show_alert=True)
        return
    await query.answer("Товар не найден.", show_alert=True)


@dp.callback_query(F.data.startswith("cart_add_group_manual:"))
async def cart_add_group_manual_start(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    try:
        sample_product_id = int(query.data.split(":", 1)[1])
    except ValueError:
        await query.answer("Некорректный товар.", show_alert=True)
        return
    group = await get_product_group(sample_product_id)
    if not group:
        await query.answer("Этот тип товара закончился.", show_alert=True)
        return
    stock_count, in_cart_count, available_to_add = await get_department_cart_capacity(query.from_user.id, sample_product_id)
    if stock_count <= 0:
        await query.answer("Все доступные аккаунты этого типа уже в корзине или закончились.", show_alert=True)
        return
    if available_to_add <= 0:
        await query.answer("Вы уже добавили всё текущее наличие этого типа в корзину.", show_alert=True)
        return
    data = await state.get_data()
    cart_back_callback = str(data.get("cart_picker_back_callback") or "")
    await query.answer()
    await state.update_data(cart_group_sample_id=sample_product_id, cart_group_max_qty=available_to_add, cart_group_back_callback=cart_back_callback)
    await state.set_state(UserCartStates.waiting_group_quantity)
    await safe_edit(
        query.message,
        f"<b>Сколько добавить?</b>\n\n"
        f"<b>{html.escape(group['title'])}</b>\n"
        f"<b>В наличии:</b> {stock_count}\n"
        f"<b>В корзине:</b> {in_cart_count}\n"
        f"<b>Можно добавить ещё:</b> {available_to_add}\n\n"
        "Отправьте количество числом.",
        cancel_flow_kb("menu_catalog"),
    )


@dp.message(UserCartStates.waiting_group_quantity)
async def cart_add_group_manual_finish(message: Message, state: FSMContext):
    text = (message.text or "").strip()
    if not text.isdigit():
        await message.answer("Отправьте количество числом.")
        return
    quantity = int(text)
    if quantity <= 0:
        await message.answer("Количество должно быть больше 0.")
        return
    data = await state.get_data()
    sample_product_id = int(data.get("cart_group_sample_id") or 0)
    max_qty = int(data.get("cart_group_max_qty") or 0)
    cart_back_callback = str(data.get("cart_group_back_callback") or "")
    stock_count, in_cart_count, available_to_add = await get_department_cart_capacity(message.from_user.id, sample_product_id)
    if max_qty > 0:
        available_to_add = min(available_to_add, max_qty)
    if stock_count <= 0:
        await state.clear()
        await message.answer("Все доступные аккаунты этого типа уже в корзине или закончились.", reply_markup=back_to_main_kb(is_admin(message.from_user.id)))
        return
    if available_to_add <= 0:
        await state.clear()
        await message.answer("Вы уже добавили всё текущее наличие этого типа в корзину.", reply_markup=open_cart_kb())
        return
    if quantity > available_to_add:
        await message.answer(f"Нельзя добавить больше. В корзине: <b>{in_cart_count}</b>, можно добавить ещё: <b>{available_to_add}</b>.")
        return
    await state.set_state(None)
    added, reason = await add_product_group_quantity_to_cart(message.from_user.id, sample_product_id, quantity)
    if added == quantity:
        group = await get_product_department(sample_product_id)
        title = html.escape(group["title"] if group else "товар")
        await message.answer(
            f"<b>Добавлено в корзину</b>\n\n"
            f"<b>{title}</b>\n"
            f"Количество: <b>{added}</b>\n\n"
            "Оплатить можно через корзину.",
            reply_markup=open_cart_kb(cart_back_callback or None),
        )
        return
    if added > 0:
        group = await get_product_department(sample_product_id)
        title = html.escape(group["title"] if group else "товар")
        await message.answer(
            f"<b>Добавлено в корзину</b>\n\n"
            f"<b>{title}</b>\n"
            f"Количество: <b>{added}</b>\n\n"
            "Оплатить можно через корзину.",
            reply_markup=open_cart_kb(cart_back_callback or None),
        )
        return
    if reason == "already_in_cart":
        await message.answer("Все доступные аккаунты этого типа уже в корзине.", reply_markup=back_to_main_kb(is_admin(message.from_user.id)))
        return
    if reason == "not_available":
        await message.answer("Этот тип товара закончился.", reply_markup=back_to_main_kb(is_admin(message.from_user.id)))
        return
    await message.answer("Товар не найден.", reply_markup=back_to_main_kb(is_admin(message.from_user.id)))


@dp.callback_query(F.data.startswith("cart_remove:"))
async def cart_remove(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    try:
        product_id = int(query.data.split(":", 1)[1])
    except ValueError:
        await query.answer("Некорректный товар.", show_alert=True)
        return
    removed = await remove_product_from_cart(query.from_user.id, product_id)
    await query.answer("Удалено." if removed else "Товара нет в корзине.")
    await render_cart(query, state)


@dp.callback_query(F.data == "cart_clear_ask")
async def cart_clear_ask(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    await safe_edit(
        query.message,
        f"{ICON_BLOCK} <b>Очистить корзину?</b>\n\nВсе товары будут убраны из корзины. Баланс не изменится.",
        InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Да, очистить", callback_data="cart_clear", icon_custom_emoji_id=BTN_ICON_CANCEL)],
            [InlineKeyboardButton(text="Нет", callback_data="menu_cart", icon_custom_emoji_id=BTN_ICON_BACK)],
        ]),
    )


@dp.callback_query(F.data == "cart_clear")
async def cart_clear_callback(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await clear_cart(query.from_user.id)
    await query.answer("Корзина очищена.")
    await render_cart(query, state)


@dp.callback_query(F.data == "cart_checkout")
async def cart_checkout(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer("Оформляю покупку...")
    replaced_unavailable, removed_unavailable = await refresh_cart_unavailable_items(query.from_user.id)
    cart_items = await list_cart_items(query.from_user.id)
    payable_items = [item for item in cart_items if item["status"] == "available"]
    payable_total = round(sum(float(item["price"]) for item in payable_items), 8)
    balance = await get_balance(query.from_user.id)
    if not payable_items:
        await render_cart(query, state)
        return
    if balance + MONEY_EPSILON < payable_total:
        await safe_edit(
            query.message,
            f"{ICON_BLOCK} <b>Недостаточно средств</b>\n\n"
            f"К оплате: <b>{fmt_money(payable_total)}</b>\n"
            f"Ваш баланс: <b>{fmt_money(balance)}</b>\n\n",
            back_to_main_kb(is_admin(query.from_user.id)),
        )
        return
    await safe_edit(
        query.message,
        f"{ICON_KEYBOARD} <b>Формируем заказ</b>\n\n"
        "Проверяю аккаунты перед выдачей. Обычно это занимает несколько секунд.",
    )
    removed_dead = []
    removed_dead_total = 0.0
    for item in cart_items:
        if item["status"] != "available":
            continue
        verification = await verify_product_alive_for_sale(item, context=f"Оплата корзины пользователем {query.from_user.id}")
        if verification == "retry":
            await safe_edit(query.message, "<b>Не удалось проверить аккаунт</b>\n\nВременная ошибка соединения. Попробуйте позже, деньги не списаны.", back_to_main_kb(is_admin(query.from_user.id)))
            return
        if verification == "dead":
            removed_dead.append(int(item["product_id"]))
            removed_dead_total += float(item["price"])
            await remove_product_from_cart(query.from_user.id, int(item["product_id"]))
    unavailable_after_check: list[int] = []
    result = await purchase_cart(query.from_user.id)
    if not result.ok:
        if result.reason == "cart_empty":
            if removed_dead or unavailable_after_check:
                await safe_edit(
                    query.message,
                    f"{ICON_BLOCK} <b>Живых аккаунтов не осталось</b>\n\n"
                    f"Мёртвых позиций: <b>{len(removed_dead)}</b>\n"
                    f"Недоступных позиций: <b>{len(unavailable_after_check)}</b>\n"
                    f"К возврату/не списано: <b>{fmt_money(removed_dead_total)}</b>\n\n"
                    "Деньги за них не списались. По мёртвым аккаунтам админы уже получили уведомление.",
                    back_to_main_kb(is_admin(query.from_user.id)),
                )
            else:
                await render_cart(query, state)
            return
        if result.reason == "not_available":
            ids = ", ".join(str(pid) for pid in (result.unavailable_ids or []))
            await safe_edit(
                query.message,
                f"{ICON_BLOCK} <b>Не удалось оплатить корзину</b>\n\nНедоступные товары: <code>{html.escape(ids)}</code>\nУдалите их из корзины и попробуйте снова.",
                cart_kb(can_checkout=False),
            )
            return
        if result.reason == "insufficient_funds":
            await safe_edit(
                query.message,
                f"{ICON_BLOCK} <b>Недостаточно средств</b>\n\n"
                f"К оплате: <b>{fmt_money(result.total)}</b>\n"
                f"Ваш баланс: <b>{fmt_money(result.balance)}</b>",
                back_to_main_kb(is_admin(query.from_user.id)),
            )
            return
        await safe_edit(query.message, f"{ICON_BLOCK} <b>Покупка не удалась</b>\n\nПопробуйте открыть корзину и повторить оплату.", back_to_main_kb(is_admin(query.from_user.id)))
        return

    for product in result.products or []:
        await process_referral_reward(int(product["product_id"]))
        await log_purchase(
            "purchase_successful",
            product_id=product["product_id"],
            product_title=product["title"],
            country=product["country"],
            phone=product["phone"],
            account_name=product["first_name"] or product["username"],
            username=product["username"],
            telegram_id=product["telegram_id"],
            user_id=query.from_user.id,
            price=float(product["price"]),
        )
    skipped_text = ""
    if removed_dead:
        skipped_text = (
            f"\nМёртвых не выдано: <b>{len(removed_dead)}</b>\n"
            f"За них вернулось/не списано: <b>{fmt_money(removed_dead_total)}</b>\n"
        )
    if unavailable_after_check:
        skipped_text += f"Недоступных пропущено: <b>{len(unavailable_after_check)}</b>\n"
    if replaced_unavailable:
        skipped_text += f"Заменено недоступных из корзины: <b>{len(replaced_unavailable)}</b>\n"
    if removed_unavailable:
        skipped_text += f"Не удалось заменить: <b>{len(removed_unavailable)}</b>\n"
    purchased_products = result.products or []
    if len(purchased_products) > 1 and result.batch_id:
        # A cart order is one purchase, not a stream of separate messages.
        # Open its account list immediately; the same view remains available
        # later in "Мои покупки".
        await render_purchase_batch_detail(
            query,
            batch_id=result.batch_id,
            page=0,
            purchase_summary=(
                f"{ICON_SUCCESS} <b>Корзина оплачена</b>\n\n"
                f"Выдано товаров: <b>{len(purchased_products)}</b>\n"
                f"Списано: <b>{fmt_money(result.total)}</b>\n"
                f"{skipped_text}"
                f"{ICON_COIN} Новый баланс: <b>{fmt_money(result.balance)}</b>\n\n"
                "Выберите аккаунт, чтобы открыть данные и файлы."
            ),
        )
        return

    await safe_edit(
        query.message,
        f"{ICON_SUCCESS} <b>Корзина оплачена</b>\n\n"
        f"Выдано товаров: <b>{len(purchased_products)}</b>\n"
        f"Списано: <b>{fmt_money(result.total)}</b>\n"
        f"{skipped_text}"
        f"{ICON_COIN} Новый баланс: <b>{fmt_money(result.balance)}</b>\n\n"
        "Данные товара отправляю ниже.",
        purchase_success_kb(is_admin(query.from_user.id)),
    )
    for product in purchased_products:
        await _send_purchase_delivery(query, product)


@dp.callback_query(F.data == "menu_purchases")
@dp.callback_query(F.data.startswith("menu_purchases:"))
async def menu_purchases(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    page = 0
    if ":" in query.data:
        try:
            page = max(0, int(query.data.split(":", 1)[1]))
        except ValueError:
            page = 0

    groups = await list_user_purchase_groups(query.from_user.id)
    if not groups:
        text = f"{ICON_SPARKLE} <b>Мои покупки</b>\n\nПока пусто."
        await safe_edit(query.message, text, menu_only_kb(is_admin(query.from_user.id)))
        return

    total = len(groups)
    total_pages = -(-total // PURCHASE_PAGE_SIZE)
    page = min(page, total_pages - 1)
    offset = page * PURCHASE_PAGE_SIZE
    page_items = groups[offset:offset + PURCHASE_PAGE_SIZE]
    rows = []
    for group in page_items:
        count = int(group["items_count"])
        title = group["first_title"] or "Аkkаунт"
        phone = group["first_phone"] or "—"
        if count > 1:
            label = f"{count} аккаунтов • {short_date(group['created_at'])} • {fmt_money(float(group['total_price']))}"
        else:
            label = f"{title} • {phone} • {short_date(group['created_at'])}"
        rows.append([
            InlineKeyboardButton(
                text=label,
                callback_data=f"purchase_batch:{group['group_id']}:{page}",
            )
        ])

    text = (
        f"{ICON_SPARKLE} <b>Мои покупки</b>\n\n"
        f"Всего заказов: <b>{total}</b>\n"
        "Выберите заказ, чтобы открыть детали."
    )
    await safe_edit(
        query.message,
        text,
        purchases_nav_kb(purchase_rows=rows, page=page, total_pages=total_pages),
    )


@dp.callback_query(F.data.startswith("purchase_batch:"))
async def purchase_batch_detail(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    try:
        _, batch_id, page_raw = query.data.split(":", 2)
        page = max(0, int(page_raw))
    except ValueError:
        await query.answer("Покупка не найдена.", show_alert=True)
        return

    await render_purchase_batch_detail(query, batch_id=batch_id, page=page)


async def render_purchase_batch_detail(
    query: CallbackQuery,
    *,
    batch_id: str,
    page: int,
    purchase_summary: str | None = None,
) -> None:
    """Render one cart order both after checkout and from purchase history."""
    purchases = await list_user_batch_purchases(query.from_user.id, batch_id)
    if not purchases:
        await query.answer("Покупка не найдена.", show_alert=True)
        return

    total = sum(float(item["price"]) for item in purchases)
    date = short_date(purchases[0]["created_at"])
    rows = []
    for idx, item in enumerate(purchases, 1):
        code_received = bool(item["product_code_fetched_at"])
        rows.append([
            InlineKeyboardButton(
                text=f"{idx}. {item['title']} • {item['phone'] or '—'}",
                callback_data=f"my_purchase:{item['purchase_id']}:{page}:{batch_id}",
                icon_custom_emoji_id=BTN_ICON_CODE_READY if code_received else None,
            )
        ])
    downloadable = sum(1 for item in purchases if product_session_file(item))
    text = purchase_summary or (
        f"{ICON_SPARKLE} <b>Заказ</b>\n\n"
        f"Дата: <b>{date}</b>\n"
        f"Аккаунтов: <b>{len(purchases)}</b>\n"
        f"Сумма: <b>{fmt_money(total)}</b>\n\n"
        "Выберите аккаунт:"
    )
    await safe_edit(
        query.message,
        text,
        purchase_batch_kb(
            batch_id=batch_id,
            page=page,
            account_rows=rows,
            can_bulk_download=downloadable > 0,
        ),
    )


@dp.callback_query(F.data.startswith("my_purchase:"))
async def my_purchase_detail(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    try:
        parts = query.data.split(":")
        purchase_id = int(parts[1])
        page = max(0, int(parts[2]))
        batch_id = parts[3] if len(parts) > 3 else ""
    except (IndexError, ValueError):
        await query.answer("Покупка не найдена.", show_alert=True)
        return

    purchases = await list_user_purchases(query.from_user.id)
    purchase = next((item for item in purchases if int(item["purchase_id"]) == purchase_id), None)
    if not purchase:
        await query.answer("Покупка не найдена.", show_alert=True)
        return

    account_name = purchase["first_name"] or purchase["username"] or "—"
    text = (
        f"{ICON_SPARKLE} <b>Покупка</b>\n\n"
        f"<b>Ник:</b> {html.escape(str(account_name))}\n"
        f"<b>Номер:</b> <code>{html.escape(purchase['phone'] or '—')}</code>\n"
        f"<b>Облачный пароль:</b> <code>{html.escape(purchase['twofa_password'] or 'нет')}</code>\n"
        f"<b>Заметка:</b> <code>{html.escape(purchase['extra_code'] or 'нет')}</code>\n"
        f"<b>Дата:</b> {short_date(purchase['created_at'])}\n"
        f"<b>Сумма:</b> {fmt_money(float(purchase['price']))}"
    )
    previous_purchase_id, next_purchase_id = await batch_purchase_neighbors(
        query.from_user.id,
        batch_id or None,
        int(purchase["purchase_id"]),
    )
    await safe_edit(
        query.message,
        text,
        purchase_history_detail_kb(
            page,
            int(purchase["product_id"]),
            batch_id or None,
            previous_purchase_id=previous_purchase_id,
            next_purchase_id=next_purchase_id,
        ),
    )


async def _render_product_list(query: CallbackQuery, *, country_id: int | None, page: int, back_callback: str | None = None, country_back_mode: str = "c") -> None:
    country = None
    country_icon_html = ""
    active_country_names: set[str] | None = None
    if country_id is not None:
        country_row = await get_catalog_country(country_id)
        if not country_row:
            await query.answer("Кнопка страны не найдена.", show_alert=True)
            return
        country = country_row["name"]
        country_icon_id = str(country_row["icon_custom_emoji_id"] or "").strip()
        if country_icon_id.isdigit():
            country_icon_html = f' <tg-emoji emoji-id="{country_icon_id}">🏳️</tg-emoji>'
    else:
        active_country_names = {row["name"] for row in await list_catalog_countries()}
    offset = page * PAGE_SIZE
    if active_country_names is None:
        items = await list_product_departments(country=country, offset=offset, limit=PAGE_SIZE, available_only=True)
        total = await count_product_departments(country=country, available_only=True)
    else:
        all_items = [item for item in await list_product_departments(limit=1000, available_only=True) if item["country"] in active_country_names]
        total = len(all_items)
        items = all_items[offset:offset + PAGE_SIZE]
    total_pages = -(-total // PAGE_SIZE) if total > 0 else 1
    rows = []
    scope = "all" if country_id is None else f"c{country_id}"
    group_page_token = str(page) if country_id is None else f"{page}:{'m' if country_back_mode == 'm' else 'c'}"
    for item in items:
        rows.append([
            InlineKeyboardButton(
                text=f"{item['title']} • {fmt_money_compact(float(item['price']))} ({int(item['stock_count'] or 0)})",
                callback_data=f"product_group:{item['sample_product_id']}:{scope}:{group_page_token}",
            )
        ])
    if country:
        text = f"{ICON_COUNTRY} <b>Страна:</b> {html.escape(country)}{country_icon_html}"
    else:
        text = "<b>Все товары</b>"
    if country_id is None:
        prefix = "catalog_all"
        resolved_back_callback = back_callback or "catalog_accounts"
    else:
        mode = "m" if country_back_mode == "m" else "c"
        prefix = f"catalog_country_list:{country_id}:{mode}:"
        resolved_back_callback = back_callback or catalog_country_list_back_callback(mode)
    await safe_edit(query.message, text, product_list_kb(prefix=prefix, product_rows=rows, page=page, total_pages=total_pages, back_callback=resolved_back_callback))


async def _render_product_group_detail(
    query: CallbackQuery,
    state: FSMContext,
    *,
    sample_product_id: int,
    scope: str,
    page_raw: str,
    back_callback: str,
    group_back_mode: str = "c",
) -> None:
    group = await get_product_department(sample_product_id)
    if not group:
        await query.answer("Товар не найден.", show_alert=True)
        return
    mode_suffix = f":{group_back_mode if group_back_mode in {'m', 'h', 's'} else 'c'}" if scope.startswith("c") else ""
    await state.update_data(cart_picker_back_callback=f"product_group:{sample_product_id}:{scope}:{page_raw}{mode_suffix}")
    _stock_count, in_cart_count, available_to_add = await get_department_cart_capacity(query.from_user.id, int(group["sample_product_id"]))
    await safe_edit(
        query.message,
        await product_group_public_text(group, in_cart_count=in_cart_count, available_to_add=available_to_add),
        product_group_detail_kb(
            int(group["sample_product_id"]),
            can_buy=available_to_add > 0,
            back_callback=back_callback,
        ),
    )


@dp.callback_query(F.data.startswith("catalog_country:"))
async def catalog_country(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer()
    _, country_id_raw, page_raw = query.data.split(":", 2)
    country_id = int(country_id_raw)
    page = int(page_raw)
    if page == 0:
        country_row = await get_catalog_country(country_id)
        if not country_row:
            await query.answer("Кнопка страны не найдена.", show_alert=True)
            return
        departments = await list_product_departments(country=country_row["name"], limit=2, available_only=True)
        if len(departments) == 1:
            await _render_product_group_detail(
                query,
                state,
                sample_product_id=int(departments[0]["sample_product_id"]),
                scope=f"c{country_id}",
                page_raw="0",
                back_callback="catalog_accounts",
                group_back_mode="s",
            )
            return
    await _render_product_list(query, country_id=country_id, page=page, back_callback="catalog_accounts", country_back_mode="c")


@dp.callback_query(F.data.startswith("catalog_country_list:"))
async def catalog_country_list(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    try:
        parts = query.data.split(":")
        country_id = int(parts[1])
        if len(parts) >= 4:
            back_mode = parts[2]
            page = max(0, int(parts[3]))
        else:
            back_mode = "c"
            page = max(0, int(parts[2]))
    except (ValueError, IndexError):
        await query.answer("Страна не найдена.", show_alert=True)
        return
    mode = "m" if back_mode == "m" else "c"
    await _render_product_list(
        query,
        country_id=country_id,
        page=page,
        back_callback=catalog_country_list_back_callback(mode),
        country_back_mode=mode,
    )


@dp.callback_query(F.data.startswith("catalog_all_"))
async def catalog_all(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    await _render_product_list(query, country_id=None, page=int(query.data.rsplit("_", 1)[1]))


@dp.callback_query(F.data.startswith("product_group:"))
async def product_group_view(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer()
    try:
        parts = query.data.split(":")
        sample_product_id = int(parts[1])
        scope = parts[2]
        page_raw = parts[3]
        back_mode = parts[4] if len(parts) > 4 else "c"
    except (ValueError, IndexError):
        await query.answer("Товар не найден.", show_alert=True)
        return
    group = await get_product_department(sample_product_id)
    if not group:
        await query.answer("Товар не найден.", show_alert=True)
        return
    if scope == "all":
        back_callback = f"catalog_all_{page_raw}"
    elif scope.startswith("c") and scope[1:].isdigit():
        country_id = int(scope[1:])
        mode = "m" if back_mode == "m" else "c"
        if back_mode == "h":
            back_callback = "menu_home"
        elif back_mode == "s":
            back_callback = "catalog_accounts"
        else:
            back_callback = catalog_country_list_callback(country_id, int(page_raw), mode)
    else:
        back_callback = "catalog_accounts"
    await _render_product_group_detail(
        query,
        state,
        sample_product_id=sample_product_id,
        scope=scope,
        page_raw=page_raw,
        back_callback=back_callback,
        group_back_mode=back_mode,
    )


@dp.callback_query(F.data.startswith("cart_picker_open:"))
@dp.callback_query(F.data.startswith("cart_picker:"))
async def cart_picker_update(query: CallbackQuery, state: FSMContext):
    try:
        await ensure_known_user(query)
        parts = (query.data or "").split(":")
        sample_product_id = int(parts[1])
        selected_qty = int(parts[2])
    except (ValueError, IndexError):
        await query.answer("Некорректное количество.", show_alert=True)
        return

    await query.answer()
    try:
        await render_group_cart_picker(query, state, sample_product_id, selected_qty)
    except Exception as exc:
        logger.exception("Cart picker failed: data=%s user=%s", query.data, query.from_user.id)
        await query.message.answer(
            f"{ICON_BLOCK} <b>Не удалось открыть выбор количества</b>\n\n"
            f"<code>{html.escape(str(exc) or type(exc).__name__)}</code>"
        )


async def render_group_cart_picker(
    query: CallbackQuery,
    state: FSMContext,
    sample_product_id: int,
    selected_qty: int,
    *,
    back_callback: str | None = None,
) -> None:
    group = await get_product_department(sample_product_id)
    if not group:
        await query.answer("Товар не найден.", show_alert=True)
        return
    stock_count, in_cart_count, available_to_add = await get_department_cart_capacity(query.from_user.id, sample_product_id)
    if back_callback is None:
        data = await state.get_data()
        back_callback = data.get("cart_picker_back_callback") or "catalog_accounts"
    if available_to_add <= 0:
        await safe_edit(
            query.message,
            (await product_group_public_text(group)) + "\n\nВсе доступные аккаунты уже в корзине или закончились.",
            product_group_detail_kb(sample_product_id, can_buy=False, back_callback=back_callback),
        )
        return
    selected_qty = max(1, min(selected_qty, available_to_add))
    text = (
        f"<b>Добавить в корзину</b>\n\n"
        f"<b>{html.escape(group['title'])}</b>\n"
        f"<b>Страна:</b> {html.escape(group['country'])}\n"
        f"<b>В наличии:</b> {stock_count}\n"
        f"<b>В корзине:</b> {in_cart_count}\n"
        f"<b>Можно добавить ещё:</b> {available_to_add}\n"
        f"<b>Цена за 1:</b> {fmt_money(float(group['price']))}\n"
        f"<b>Итого:</b> {fmt_money(float(group['price']) * selected_qty)}"
    )
    markup = product_group_cart_kb(
        sample_product_id,
        selected_qty=selected_qty,
        max_qty=available_to_add,
        back_callback=back_callback,
    )
    await safe_edit(
        query.message,
        text,
        markup,
    )


@dp.callback_query(F.data.startswith("product_"))
async def product_view(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    body = query.data[len("product_"):]
    product_id_raw, scope, page_raw = body.split(":", 2)
    product = await get_product(int(product_id_raw))
    if not product:
        await query.answer("Товар не найден.", show_alert=True)
        return
    if scope == "all":
        back_callback = f"catalog_all_{page_raw}"
    elif scope.startswith("c") and scope[1:].isdigit():
        back_callback = catalog_country_list_callback(int(scope[1:]), int(page_raw), "c")
    else:
        back_callback = "catalog_accounts"
    await safe_edit(
        query.message,
        product_public_text(product),
        product_detail_kb(
            product['product_id'],
            can_buy=product['status'] == 'available',
            can_claim=is_admin(query.from_user.id) and product['status'] in {'available', 'waiting_code'},
            back_callback=back_callback,
        ),
    )


async def _send_purchase_delivery(target: Message | CallbackQuery, product) -> None:
    """Отправляет пользователю информацию о купленном товаре с инструкциями."""
    caption = purchase_delivery_text(product)
    message = target.message if isinstance(target, CallbackQuery) else target
    await message.answer(caption, reply_markup=purchase_waiting_kb(product['product_id'], "menu_catalog"))


def purchase_delivery_text(product) -> str:
    return (
        f"{ICON_PARTY} <b>Покупка оформлена</b>\n\n"
        f"{ICON_PURCHASE_TAG} Товар: <code>{html.escape(product['title'])}</code>\n"
        f"Телефон: <code>{html.escape(product['phone'] or '—')}</code>\n"
        f"Облачный пароль: <code>{html.escape(product['twofa_password'] or 'нет')}</code>\n"
        f"Заметка: <code>{html.escape(product['extra_code'] or 'нет')}</code>\n\n"
        "Сначала запросите вход по номеру в Telegram, затем нажмите кнопку получения кода. "
        "Доступ к коду также останется в истории покупок."
    )


@dp.callback_query(F.data.startswith("purchase_waiting:"))
async def purchase_waiting_back(query: CallbackQuery):
    await ensure_known_user(query)
    product_id = int(query.data.split(":", 1)[1])
    product = await get_product(product_id)
    if not product or product["sold_to"] != query.from_user.id:
        await query.answer("Товар не найден.", show_alert=True)
        return
    await query.answer()
    await safe_edit(query.message, purchase_delivery_text(product), purchase_waiting_kb(product_id, "menu_catalog"))


@dp.callback_query(F.data.startswith("request_code:"))
async def request_code(query: CallbackQuery):
    await ensure_known_user(query)
    parts = query.data.split(":")
    try:
        product_id = int(parts[1])
        batch_id = parts[2] if len(parts) > 2 and parts[2] else None
        page = max(0, int(parts[3])) if len(parts) > 3 else 0
    except (IndexError, ValueError):
        await query.answer("Покупка не найдена.", show_alert=True)
        return
    user_id = query.from_user.id
    
    product = await get_owned_sold_product(user_id, product_id)
    if not product:
        await query.answer("Покупка не найдена.", show_alert=True)
        return
    if product["shop_session_terminated_at"]:
        await query.answer("Сессия шопа уже завершена.", show_alert=True)
        return

    # Preserve the place in a multi-account order after a code request.
    # The result card keeps arrow-only navigation to adjacent accounts.
    if batch_id:
        previous_purchase_id, next_purchase_id = await batch_purchase_neighbors(
            user_id,
            batch_id,
            int(product["purchase_id"]),
        )
    else:
        previous_purchase_id = next_purchase_id = None
    
    await query.answer("Получаю к0D...")
    status_msg = await query.message.edit_text(f"{ICON_KEYBOARD} Получаю к0D...")
    
    try:
        code = await session_manager.fetch_code_from_telegram(product_id)
        await update_code_fetched_at(product_id)
        
        # Логируем отправку кода
        await log_purchase("code_sent",
            product_id=product_id,
            product_title=product["title"],
            country=product["country"],
            phone=product["phone"],
            account_name=product["first_name"] or product["username"],
            username=product["username"],
            telegram_id=product["telegram_id"],
            user_id=user_id
        )
        
        # Формируем сообщение с кодом и облачным паролем
        twofa_password = product["twofa_password"] if product["twofa_password"] else None
        twofa_text = f"\nОблачный пароль: <code>{html.escape(twofa_password)}</code>" if twofa_password else ""
        
        await status_msg.edit_text(
            f"{ICON_CHECK} <b>К0d получен</b>\n\n"
            f"{ICON_PURCHASE_TAG} <b>Товар:</b> {html.escape(product['title'])}\n"
            f"Телефон: <code>{html.escape(product['phone'] or '—')}</code>\n"
            f"К0d: <code>{code}</code>{twofa_text}\n\n"
            "Используйте эти данные для входа.",
            reply_markup=code_received_kb(
                product_id,
                batch_id=batch_id,
                page=page,
                previous_purchase_id=previous_purchase_id,
                next_purchase_id=next_purchase_id,
            ),
        )
        
    except Exception as e:
        # Логируем ошибку
        await log_purchase("purchase_error",
            product_id=product_id,
            product_title=product["title"],
            country=product["country"],
            phone=product["phone"],
            account_name=product["first_name"] or product["username"],
            username=product["username"],
            telegram_id=product["telegram_id"],
            user_id=user_id,
            error=str(e)
        )
        
        twofa_text = (
            f"<b>0блачный пароль:</b> <code>{html.escape(product['twofa_password'])}</code>\n"
            if product["twofa_password"]
            else ""
        )
        await status_msg.edit_text(
            f"{ICON_BLOCK} <b>Не удалось получить к0d</b>\n\n"
            f"{ICON_PURCHASE_TAG} <b>Товар:</b> {html.escape(product['title'])}\n"
            f"<b>Телефон:</b> <code>{html.escape(product['phone'] or '—')}</code>\n"
            f"{twofa_text}\n"
            f"<b>Ошибка:</b> {html.escape(str(e))}\n\n"
            "Попробуйте запросить к0d немного позже. Если проблема повторится, напишите в поддержку.",
            reply_markup=code_received_kb(
                product_id,
                batch_id=batch_id,
                page=page,
                previous_purchase_id=previous_purchase_id,
                next_purchase_id=next_purchase_id,
            ),
        )


@dp.callback_query(F.data.startswith("user_download_session:"))
async def user_download_session(query: CallbackQuery):
    await ensure_known_user(query)
    if not settings.delivery_session_enabled:
        await query.answer("Выдача .session сейчас отключена.", show_alert=True)
        return
    try:
        product_id = int(query.data.split(":", 1)[1])
    except ValueError:
        await query.answer("Некорректный товар.", show_alert=True)
        return

    product = await get_owned_sold_product(query.from_user.id, product_id)
    if not product:
        await query.answer("Покупка не найдена.", show_alert=True)
        return

    if product["shop_session_terminated_at"]:
        await query.answer("Сессия шопа уже завершена.", show_alert=True)
        return

    session_file = product_session_file(product)
    if not session_file:
        logger.warning("Session file missing for product #%s", product_id)
        await query.answer("Файл .session не найден.", show_alert=True)
        return

    await query.answer("Готовлю session+json...")
    with tempfile.TemporaryDirectory(prefix=f"session_json_{product_id}_") as tmp:
        tmp_dir = Path(tmp)
        try:
            archive_path = await build_session_json_archive(product, tmp_dir)
        except Exception as exc:
            logger.exception("Could not build session+json for product #%s", product_id)
            await query.message.answer(f"{ICON_BLOCK} <b>Не удалось подготовить session+json</b>\n\n<code>{html.escape(str(exc))}</code>")
            return
        await mark_handed_off(session_file)
        await query.message.answer_document(
            FSInputFile(archive_path, filename=archive_path.name),
            caption=(
                f"{ICON_PURCHASE_TAG} <b>{html.escape(product['title'])}</b>\n"
                f"Телефон: <code>{html.escape(product['phone'] or '—')}</code>\n"
                "Архив session+json"
            ),
        )
    await mark_purchase_session_downloaded(query.from_user.id, product_id)
    await log_purchase(
        "admin_action",
        action=f"Покупатель скачал session+json товара #{product_id}",
        user_id=query.from_user.id,
        product_id=product_id,
        product_title=product["title"],
        phone=product["phone"],
        username=product["username"],
        telegram_id=product["telegram_id"],
    )


@dp.callback_query(F.data.startswith("user_download_tdata:"))
async def user_download_tdata(query: CallbackQuery):
    await ensure_known_user(query)
    if not settings.delivery_tdata_enabled:
        await query.answer("Выдача tdata сейчас отключена.", show_alert=True)
        return
    try:
        product_id = int(query.data.split(":", 1)[1])
    except ValueError:
        await query.answer("Некорректный товар.", show_alert=True)
        return

    product = await get_owned_sold_product(query.from_user.id, product_id)
    if not product:
        await query.answer("Покупка не найдена.", show_alert=True)
        return

    if product["shop_session_terminated_at"]:
        await query.answer("Сессия шопа уже завершена.", show_alert=True)
        return

    session_file = product_session_file(product)
    if not session_file:
        logger.warning("Session file missing for tdata product #%s", product_id)
        await query.answer("Файл .session не найден.", show_alert=True)
        return

    await query.answer("Готовлю tdata...")
    progress = await query.message.answer(
        f"{ICON_FOLDER} <b>Готовлю tdata</b>\n\n"
        f"{ICON_PURCHASE_TAG} <b>Товар:</b> {html.escape(product['title'])}\n"
        f"Телефон: <code>{html.escape(product['phone'] or '—')}</code>"
    )

    with tempfile.TemporaryDirectory(prefix=f"tdata_{product_id}_") as tmp:
        tmp_dir = Path(tmp)
        try:
            archive_path = await build_tdata_archive(product, tmp_dir)
        except Exception as exc:
            logger.exception("Could not build tdata for product #%s", product_id)
            await progress.edit_text(
                f"{ICON_BLOCK} <b>Не удалось подготовить tdata</b>\n\n"
                f"<code>{html.escape(str(exc) or type(exc).__name__)}</code>"
            )
            return

        await mark_handed_off(session_file)
        await progress.delete()
        await query.message.answer_document(
            FSInputFile(archive_path, filename=archive_path.name),
            caption=(
                f"{ICON_PURCHASE_TAG} <b>{html.escape(product['title'])}</b>\n"
                f"Телефон: <code>{html.escape(product['phone'] or '—')}</code>\n"
                "Архив tdata"
            ),
        )
    await mark_purchase_tdata_downloaded(query.from_user.id, product_id)
    await log_purchase(
        "admin_action",
        action=f"Покупатель скачал tdata товара #{product_id}",
        user_id=query.from_user.id,
        product_id=product_id,
        product_title=product["title"],
        phone=product["phone"],
        username=product["username"],
        telegram_id=product["telegram_id"],
    )


@dp.callback_query(F.data.startswith("batch_download_ask:"))
async def batch_download_ask(query: CallbackQuery):
    await ensure_known_user(query)
    try:
        _, file_type, batch_id, page_raw = query.data.split(":", 3)
        page = max(0, int(page_raw))
    except ValueError:
        await query.answer("Покупка не найдена.", show_alert=True)
        return
    if file_type not in {"session", "tdata"}:
        await query.answer("Неверный формат.", show_alert=True)
        return
    if file_type == "session" and not settings.delivery_session_enabled:
        await query.answer("Выдача .session сейчас отключена.", show_alert=True)
        return
    if file_type == "tdata" and not settings.delivery_tdata_enabled:
        await query.answer("Выдача tdata сейчас отключена.", show_alert=True)
        return

    purchases = await list_user_batch_purchases(query.from_user.id, batch_id)
    downloadable = [item for item in purchases if not item["shop_session_terminated_at"] and product_session_file(item)]
    if not downloadable:
        await query.answer("Нет доступных session-файлов.", show_alert=True)
        return

    fmt = ".session" if file_type == "session" else "tdata"
    text = (
        f"{ICON_FOLDER} <b>Скачать аккаунты?</b>\n\n"
        f"Формат: <b>{html.escape(fmt)}</b>\n"
        f"Аккаунтов: <b>{len(downloadable)}</b>\n\n"
        "Бот отправит один ZIP-архив."
    )
    await query.answer()
    await safe_edit(query.message, text, batch_download_confirm_kb(batch_id, page, file_type))


@dp.callback_query(F.data.startswith("batch_download:"))
async def batch_download(query: CallbackQuery):
    await ensure_known_user(query)
    try:
        _, file_type, batch_id, page_raw = query.data.split(":", 3)
        page = max(0, int(page_raw))
    except ValueError:
        await query.answer("Покупка не найдена.", show_alert=True)
        return
    if file_type not in {"session", "tdata"}:
        await query.answer("Неверный формат.", show_alert=True)
        return
    if file_type == "session" and not settings.delivery_session_enabled:
        await query.answer("Выдача .session сейчас отключена.", show_alert=True)
        return
    if file_type == "tdata" and not settings.delivery_tdata_enabled:
        await query.answer("Выдача tdata сейчас отключена.", show_alert=True)
        return

    purchases = await list_user_batch_purchases(query.from_user.id, batch_id)
    downloadable = [item for item in purchases if not item["shop_session_terminated_at"] and product_session_file(item)]
    if not downloadable:
        await query.answer("Нет доступных session-файлов.", show_alert=True)
        return

    await query.answer("Отправляю файлы...")
    await safe_edit(
        query.message,
        f"{ICON_FOLDER} <b>Отправляю файлы</b>\n\n"
        f"Формат: <b>{html.escape('.session' if file_type == 'session' else 'tdata')}</b>\n"
        f"Аккаунтов: <b>{len(downloadable)}</b>",
        purchase_batch_kb(batch_id=batch_id, page=page, can_bulk_download=True),
    )

    if file_type == "session":
        with tempfile.TemporaryDirectory(prefix=f"batch_session_json_{safe_filename_part(batch_id, 'batch')}_") as tmp:
            tmp_dir = Path(tmp)
            archive_path, warnings, included = await build_batch_session_json_archive(downloadable, tmp_dir, batch_id)
            added = len(included)
            if added <= 0:
                await query.answer("Не удалось добавить ни одного аккаунта.", show_alert=True)
                return
            for item in included:
                await mark_handed_off(item["session_path"])
            await query.message.answer_document(
                FSInputFile(archive_path, filename=archive_path.name),
                caption=f"Session+json ZIP • аккаунтов: <b>{added}</b>" + (f"\nПредупреждений: <b>{len(warnings)}</b>" if warnings else ""),
            )
            for item in included:
                await mark_purchase_session_downloaded(query.from_user.id, int(item["product_id"]))
        return

    with tempfile.TemporaryDirectory(prefix=f"batch_tdata_{safe_filename_part(batch_id, 'batch')}_") as tmp:
        tmp_dir = Path(tmp)
        batch_archive = tmp_dir / f"batch_{safe_filename_part(batch_id, 'batch')}_tdata.zip"
        added = 0
        included = []
        warnings = []
        with zipfile.ZipFile(batch_archive, "w", zipfile.ZIP_DEFLATED) as batch_zip:
            for item in downloadable:
                try:
                    item_dir = tmp_dir / f"item_{item['product_id']}"
                    item_dir.mkdir(parents=True, exist_ok=True)
                    archive_path = await build_tdata_archive(item, item_dir)
                    folder = f"account_{item['product_id']}/"
                    with zipfile.ZipFile(archive_path) as item_zip:
                        for entry in item_zip.infolist():
                            if entry.is_dir():
                                continue
                            batch_zip.writestr(folder + entry.filename, item_zip.read(entry))
                    added += 1
                    included.append(item)
                except Exception as exc:
                    logger.exception("Could not build batch tdata for product #%s", item["product_id"])
                    warnings.append(f"#{item['product_id']}: {exc}")
        if added <= 0:
            await query.answer("Не удалось подготовить tdata.", show_alert=True)
            return
        for item in included:
            await mark_handed_off(item["session_path"])
        await query.message.answer_document(
            FSInputFile(batch_archive, filename=batch_archive.name),
            caption=f"tdata ZIP • аккаунтов: <b>{added}</b>" + (f"\nПредупреждений: <b>{len(warnings)}</b>" if warnings else ""),
        )
        for item in included:
            await mark_purchase_tdata_downloaded(query.from_user.id, int(item["product_id"]))


@dp.callback_query(F.data.startswith("check_verification:"))
async def check_verification(query: CallbackQuery, state: FSMContext):
    """Показывает подтверждение входа перед завершением покупки."""
    await ensure_known_user(query)
    product_id = int(query.data.split(":")[1])
    user_id = query.from_user.id
    
    product = await get_product(product_id)
    if not product or product["sold_to"] != user_id:
        await query.answer("Товар не найден.", show_alert=True)
        return
    
    if product["status"] == "sold":
        await query.message.edit_text(
            "✅ Аkkаунт уже подтвержден.",
            reply_markup=back_to_main_kb(is_admin(user_id))
        )
        return
    
    if product["status"] != "waiting_code":
        await query.answer("Статус не позволяет подтвердить вход.", show_alert=True)
        return

    await query.answer()
    text = (
        f"{ICON_SUCCESS} <b>Подтвердите вход</b>\n\n"
        f"{ICON_PURCHASE_TAG} <b>Товар:</b> {html.escape(product['title'])}\n"
        f"<b>Телефон:</b> <code>{html.escape(product['phone'] or '—')}</code>\n\n"
        "Нажимайте подтверждение только если вы уже вошли в аккаунт. После этого покупка будет завершена."
    )
    await safe_edit(query.message, text, verification_confirm_kb(product_id))


@dp.callback_query(F.data.startswith("check_verification_confirm:"))
async def check_verification_confirm(query: CallbackQuery, state: FSMContext):
    """Пользователь повторно подтвердил вход - отмечаем товар как sold."""
    await ensure_known_user(query)
    product_id = int(query.data.split(":")[1])
    user_id = query.from_user.id

    product = await get_product(product_id)
    if not product or product["sold_to"] != user_id:
        await query.answer("Товар не найден.", show_alert=True)
        return

    if product["status"] == "sold":
        await safe_edit(
            query.message,
            f"{ICON_SUCCESS} <b>Аккаунт уже подтвержден.</b>",
            back_to_main_kb(is_admin(user_id)),
        )
        return

    if product["status"] != "waiting_code":
        await query.answer("Статус не позволяет подтвердить вход.", show_alert=True)
        return
    
    # Пользователь нажал "Я вошел" - сразу отмечаем как sold
    await update_product_status(product_id, "sold")
    await state.clear()
    
    # Логируем успешную покупку
    await log_purchase("purchase_successful",
        product_id=product_id,
        product_title=product["title"],
        country=product["country"],
        phone=product["phone"],
        account_name=product["first_name"] or product["username"],
        username=product["username"],
        telegram_id=product["telegram_id"],
        user_id=user_id,
        price=float(product["price"])
    )
    
    logger.info(f"[product={product_id}] ✅ Товар отмечен как SOLD по подтверждению пользователя")
    
    await query.answer("Готово.")
    await query.message.edit_text(
        f"{ICON_SUCCESS} <b>Аkkаунт передан</b>\n\n"
        f"Спасибо за покупку. {ICON_HEART}",
        reply_markup=purchase_success_kb(is_admin(user_id))
    )


@dp.callback_query(F.data.startswith("buy_group:"))
async def product_group_buy(query: CallbackQuery):
    await ensure_known_user(query)
    try:
        sample_product_id = int(query.data.split(":", 1)[1])
    except Exception:
        await query.answer("Некорректный товар.", show_alert=True)
        return

    await query.answer("Проверяю аккаунт...")
    candidates = await list_available_products_in_department(sample_product_id, limit=1000)
    if not candidates:
        await safe_edit(query.message, f"{OUT_OF_STOCK_LABEL}", back_to_main_kb(is_admin(query.from_user.id)))
        return

    await safe_edit(
        query.message,
        f"{ICON_KEYBOARD} <b>Формируем заказ</b>\n\n"
        "Проверяю аккаунт перед выдачей. Обычно это занимает несколько секунд.",
    )

    result = None
    product = None
    for candidate in candidates:
        verification = await verify_product_alive_for_sale(candidate, context=f"Покупка из отдела пользователем {query.from_user.id}")
        if verification == "retry":
            await safe_edit(query.message, "<b>Не удалось проверить аккаунт</b>\n\nВременная ошибка соединения. Попробуйте позже, деньги не списаны.", back_to_main_kb(is_admin(query.from_user.id)))
            return
        if verification == "dead":
            continue
        try:
            current_result = await purchase_product(query.from_user.id, int(candidate["product_id"]))
        except Exception as exc:
            logger.exception("Group purchase failed for user=%s product=%s", query.from_user.id, candidate["product_id"])
            await safe_edit(query.message, f"❌ <b>Ошибка покупки</b>\n\n{html.escape(str(exc))}", back_to_main_kb(is_admin(query.from_user.id)))
            return
        if current_result.ok:
            result = current_result
            product = await get_product(int(current_result.product_id))
            break
        if current_result.reason == "insufficient_funds":
            text = (
                f"❌ <b>Недостаточно средств</b>\n\n"
                f"<b>Цена товара:</b> {fmt_money(float(candidate['price']))}\n"
                f"{ICON_COIN} <b>Ваш баланс:</b> {fmt_money(current_result.balance)}\n\n"
                f"Пополните {ICON_COIN} баланс и попробуйте снова."
            )
            await safe_edit(query.message, text, back_to_main_kb(is_admin(query.from_user.id)))
            return
        if current_result.reason == "not_available":
            continue

    if not result or not product:
        await safe_edit(
            query.message,
            f"{ICON_BLOCK} <b>Нет живых аккаунтов</b>\n\n"
            "Я проверил доступные аккаунты этого отдела, но живых для выдачи сейчас нет. Админы уже получили уведомления по проблемным аккаунтам.",
            back_to_main_kb(is_admin(query.from_user.id)),
        )
        return

    await process_referral_reward(int(product["product_id"]))
    await log_purchase("purchase_successful",
        product_id=product["product_id"],
        product_title=product["title"],
        country=product["country"],
        phone=product["phone"],
        account_name=product["first_name"] or product["username"],
        username=product["username"],
        telegram_id=product["telegram_id"],
        price=float(product["price"]),
        user_id=query.from_user.id
    )

    await _send_purchase_delivery(query, product)
    await safe_edit(
        query.message,
        product_public_text(product) + f"\n\n{ICON_SUCCESS} Покупка оформлена.\n{ICON_COIN} <b>Новый баланс:</b> {fmt_money(result.balance)}",
        back_to_main_kb(is_admin(query.from_user.id)),
    )


@dp.callback_query(F.data.startswith("buy_"))
async def product_buy(query: CallbackQuery):
    await ensure_known_user(query)
    try:
        product_id = int(query.data.split("_", 1)[1])
    except Exception:
        await query.answer("Некорректный товар.", show_alert=True)
        return

    await query.answer("Оформляю покупку...")
    candidate = await get_product(product_id)
    if not candidate:
        await safe_edit(query.message, f"{ICON_BLOCK} <b>Товар не найден.</b>", back_to_main_kb(is_admin(query.from_user.id)))
        return
    if candidate["status"] != "available":
        await safe_edit(query.message, f"{ICON_BLOCK} <b>Товар уже недоступен.</b>", back_to_main_kb(is_admin(query.from_user.id)))
        return
    await safe_edit(
        query.message,
        f"{ICON_KEYBOARD} <b>Формируем заказ</b>\n\n"
        "Проверяю аккаунт перед выдачей. Обычно это занимает несколько секунд.",
    )
    verification = await verify_product_alive_for_sale(candidate, context=f"Покупка конкретного товара пользователем {query.from_user.id}")
    if verification == "retry":
        await safe_edit(query.message, "<b>Не удалось проверить аккаунт</b>\n\nВременная ошибка соединения. Попробуйте позже, деньги не списаны.", back_to_main_kb(is_admin(query.from_user.id)))
        return
    if verification == "dead":
        await safe_edit(
            query.message,
            f"{ICON_BLOCK} <b>Аккаунт снят с продажи</b>\n\n"
            "Перед выдачей проверил аккаунт, он оказался мёртвым. Админы уже получили уведомление, деньги не списаны.",
            back_to_main_kb(is_admin(query.from_user.id)),
        )
        return
    try:
        result = await purchase_product(query.from_user.id, product_id)
    except Exception as exc:
        logger.exception("Purchase failed for user=%s product=%s", query.from_user.id, product_id)
        await safe_edit(query.message, f"❌ <b>Ошибка покупки</b>\n\n{html.escape(str(exc))}", back_to_main_kb(is_admin(query.from_user.id)))
        return

    if not result.ok:
        if result.reason == "insufficient_funds":
            product = await get_product(product_id)
            price = fmt_money(float(product["price"])) if product else "—"
            text = (
                f"❌ <b>Недостаточно средств</b>\n\n"
                f"<b>Цена товара:</b> {price}\n"
                f"{ICON_COIN} <b>Ваш баланс:</b> {fmt_money(result.balance)}\n\n"
                f"Пополните {ICON_COIN} баланс и попробуйте снова."
            )
            await safe_edit(query.message, text, back_to_main_kb(is_admin(query.from_user.id)))
            return
        if result.reason == "not_available":
            await safe_edit(query.message, f"{ICON_BLOCK} <b>Товар уже недоступен.</b>", back_to_main_kb(is_admin(query.from_user.id)))
            return
        await safe_edit(query.message, f"{ICON_BLOCK} <b>Покупка не удалась.</b>", back_to_main_kb(is_admin(query.from_user.id)))
        return

    product = await get_product(product_id)
    if not product:
        await safe_edit(query.message, "✅ Покупка оформлена, но карточка товара не найдена.", back_to_main_kb(is_admin(query.from_user.id)))
        return
    
    await process_referral_reward(product_id)
    await log_purchase("purchase_successful",
        product_id=product["product_id"],
        product_title=product["title"],
        country=product["country"],
        phone=product["phone"],
        account_name=product["first_name"] or product["username"],
        username=product["username"],
        telegram_id=product["telegram_id"],
        price=float(product["price"]),
        user_id=query.from_user.id
    )
    
    await _send_purchase_delivery(query, product)
    await safe_edit(
        query.message,
        product_public_text(product) + f"\n\n{ICON_SUCCESS} Покупка оформлена.\n{ICON_COIN} <b>Новый баланс:</b> {fmt_money(result.balance)}",
        back_to_main_kb(is_admin(query.from_user.id)),
    )


@dp.callback_query(F.data.startswith("admin_verify_account:"))
async def admin_verify_account(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    
    try:
        product_id = int(query.data.split(":", 1)[1])
    except Exception:
        await query.answer("Некорректный товар.", show_alert=True)
        return
    
    product = await get_product(product_id)
    if not product:
        await query.answer("Товар не найден.", show_alert=True)
        return
    
    await query.answer("Проверяю аkkаунт...")
    
    try:
        result = await session_manager.verify_account_alive(product_id)
        
        if result["alive"]:
            twofa = result.get("twofa_enabled")
            twofa_status = "не проверялась" if twofa is None else "включена" if twofa else "не включена"
            status_text = (
                f"<b>Аккаунт живой</b>\n\n"
                f"User ID: <code>{result['user_id']}</code>\n"
                f"Телефон: <code>{result['phone']}</code>\n"
                f"Username: <b>{result['username']}</b>\n"
                f"2FA: <b>{twofa_status}</b>\n"
                "Заморозка Telegram: <b>не обнаружена</b>"
            )
        else:
            status_text = f"<b>Аккаунт не прошел проверку</b>\n\n{result['error']}"
        
        await safe_edit(query.message, status_text, admin_product_detail_kb(product_id))
    
    except Exception as e:
        logger.exception("Ошибка при проверке аккаунта")
        await query.answer(f"Ошибка: {str(e)}", show_alert=True)


async def scan_scope_title(data: dict) -> tuple[str, int | None]:
    country_id = data.get("scan_country_id")
    country = await get_catalog_country(int(country_id)) if country_id else None
    if country_id and not country:
        raise ValueError("Выбранная страна больше недоступна. Выберите область заново.")
    sample_id = data.get("scan_sample_product_id")
    if sample_id:
        group = await get_product_department(int(sample_id))
        if not group or (country and group["country"] != country["name"]):
            raise ValueError("Выбранный отдел больше недоступен. Выберите область заново.")
        return f"Отдел: {group['title']} · {group['country']}", country_id
    return (f"Страна: {country['name']}" if country else
            f"Страна: {data['scan_country']}" if data.get("scan_country") else "Весь склад"), country_id


async def render_scan_settings(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    interval = max(20, min(600, int(data.get("scan_interval") or 60)))
    valid = True
    try:
        scope, country_id = await scan_scope_title(data)
    except ValueError as exc:
        scope, country_id, valid = str(exc), None, False
    text = (
        "<b>Глубокая проверка аккаунтов</b>\n\n"
        "Проверяет авторизацию и заморозку Telegram. Подтверждённо невалидные и замороженные товары снимаются с продажи.\n\n"
        f"<b>Область:</b> {html.escape(scope)}\n"
        f"<b>Интервал:</b> {interval} сек\n"
        "<b>Количество:</b> все аккаунты выбранной области\n\n"
        "Выберите весь склад, страну или отдельный отдел страны."
    )
    await safe_edit(message, text, admin_scan_settings_kb(interval, country_id=country_id, can_start=valid))


def scan_picker_rows(items: list, page: int, prefix: str) -> list:
    page = max(0, min(page, max(0, (len(items) - 1) // 8)))
    rows = items[page * 8:(page + 1) * 8]
    navigation = []
    if page:
        navigation.append(InlineKeyboardButton(text="←", callback_data=f"{prefix}:{page - 1}"))
    if (page + 1) * 8 < len(items):
        navigation.append(InlineKeyboardButton(text="→", callback_data=f"{prefix}:{page + 1}"))
    return rows + ([navigation] if navigation else [])


@dp.callback_query(F.data.startswith("admin_scan_countries:"))
async def admin_scan_countries(query: CallbackQuery):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id):
        await query.answer()
        return
    try:
        page = int(query.data.rsplit(":", 1)[1])
    except ValueError:
        await query.answer("Некорректная страница.", show_alert=True)
        return
    countries = await list_catalog_countries()
    items = [[InlineKeyboardButton(text=str(c["name"])[:100],
                                   callback_data=f"admin_scan_departments:{c['country_id']}:0")] for c in countries]
    rows = scan_picker_rows(items, page, "admin_scan_countries")
    rows.append([InlineKeyboardButton(text="Весь склад", callback_data="admin_scan_all")])
    rows.append([InlineKeyboardButton(text="К настройкам скана", callback_data="admin_scan_accounts")])
    await query.answer()
    await safe_edit(query.message, "<b>Выберите страну для проверки</b>\n\n"
                    + ("Затем выберите всю страну или один её отдел." if items else "В каталоге пока нет стран."),
                    InlineKeyboardMarkup(inline_keyboard=rows))


@dp.callback_query(F.data.startswith("admin_scan_departments:"))
async def admin_scan_departments(query: CallbackQuery):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id):
        await query.answer()
        return
    try:
        _, country_id, page = query.data.split(":")
        country_id, page = int(country_id), int(page)
    except ValueError:
        await query.answer("Некорректная область.", show_alert=True)
        return
    country = await get_catalog_country(country_id)
    if not country:
        await query.answer("Страна больше недоступна.", show_alert=True)
        return
    groups = await list_product_departments(country=country["name"], limit=-1, available_only=True)
    items = [[InlineKeyboardButton(text=f"{g['title']} · {g['stock_count']} шт · {fmt_money(g['price'])}"[:100],
                                   callback_data=f"admin_scan_group:{g['sample_product_id']}:{country_id}")] for g in groups]
    rows = [[InlineKeyboardButton(text="Вся страна", callback_data=f"admin_scan_country:{country_id}")]]
    rows.extend(scan_picker_rows(items, page, f"admin_scan_departments:{country_id}"))
    rows.append([InlineKeyboardButton(text="Выбрать другую страну", callback_data="admin_scan_countries:0")])
    rows.append([InlineKeyboardButton(text="К настройкам скана", callback_data="admin_scan_accounts")])
    await query.answer()
    await safe_edit(query.message, f"<b>Проверка: {html.escape(country['name'])}</b>\n\n"
                    + ("Выберите всю страну или отдельный отдел." if items else "В отделах нет аккаунтов в наличии."),
                    InlineKeyboardMarkup(inline_keyboard=rows))


@dp.callback_query(F.data.startswith("admin_scan_country:"))
async def admin_scan_country(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id):
        return
    try:
        country_id = int(query.data.split(":", 1)[1])
    except ValueError:
        await query.answer("Некорректная страна.", show_alert=True)
        return
    country = await get_catalog_country(country_id)
    if not country:
        await query.answer("Страна не найдена.", show_alert=True)
        return
    await state.update_data(scan_country=country["name"], scan_country_id=country_id, scan_sample_product_id=None)
    await admin_scan_accounts(query, state)


@dp.callback_query(F.data.startswith("admin_scan_group:"))
async def admin_scan_group(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id):
        return
    try:
        parts = query.data.split(":")
        sample_product_id = int(parts[1])
        country_id = int(parts[2]) if len(parts) > 2 else None
    except ValueError:
        await query.answer("Некорректный отдел.", show_alert=True)
        return
    group = await get_product_department(sample_product_id)
    if not group:
        await query.answer("Отдел не найден.", show_alert=True)
        return
    await state.update_data(scan_country=group["country"], scan_country_id=country_id, scan_sample_product_id=sample_product_id)
    await admin_scan_accounts(query, state)


@dp.callback_query(F.data == "admin_scan_accounts")
async def admin_scan_accounts(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id): return
    await query.answer()
    await render_scan_settings(query.message, state)


@dp.callback_query(F.data == "admin_scan_all")
async def admin_scan_all(query: CallbackQuery, state: FSMContext):
    if not is_admin(query.from_user.id):
        await query.answer()
        return
    await state.update_data(scan_country=None, scan_country_id=None, scan_sample_product_id=None)
    await admin_scan_accounts(query, state)


@dp.callback_query(F.data.startswith("admin_scan_interval:"))
async def admin_scan_interval(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id): return
    interval = int(query.data.split(":", 1)[1])
    await state.update_data(scan_interval=interval)
    await admin_scan_accounts(query, state)


@dp.callback_query(F.data == "admin_scan_interval_custom")
async def admin_scan_interval_custom(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id): return
    await query.answer()
    await state.set_state(AdminScanStates.waiting_interval)
    await safe_edit(
        query.message,
        "<b>Интервал проверки</b>\n\nВведите задержку между аккаунтами в секундах.\nМинимум: <b>20</b>, максимум: <b>600</b>.",
        cancel_flow_kb("admin_scan_accounts"),
    )


@dp.message(AdminScanStates.waiting_interval)
async def admin_scan_interval_message(message: Message, state: FSMContext):
    await ensure_known_user(message)
    if not is_admin(message.from_user.id): return
    try:
        interval = int((message.text or "").strip())
    except ValueError:
        await message.answer("Введите число секунд.")
        return
    if interval < 20 or interval > 600:
        await message.answer("Интервал должен быть от 20 до 600 секунд.")
        return
    await state.update_data(scan_interval=interval)
    await state.set_state(None)
    sent = await message.answer("Интервал сохранён.")
    await render_scan_settings(sent, state)


@dp.callback_query(F.data == "admin_scan_confirm")
async def admin_scan_confirm(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id): return
    data = await state.get_data()
    interval = max(20, min(600, int(data.get("scan_interval") or 60)))
    try:
        scope, _ = await scan_scope_title(data)
    except ValueError as exc:
        await query.answer(str(exc), show_alert=True)
        return
    await query.answer()
    await safe_edit(
        query.message,
        "<b>Подтвердите глубокую проверку</b>\n\n"
        f"<b>Область:</b> {html.escape(scope)}\n"
        f"<b>Интервал:</b> {interval} сек\n"
        "<b>Количество:</b> все аккаунты выбранной области\n\n"
        "Бот подключится к каждому выбранному аккаунту, проверит авторизацию и заморозку Telegram.\n"
        "Неавторизованные и замороженные товары будут сняты с продажи.",
        admin_scan_confirm_kb(),
    )


@dp.callback_query(F.data == "admin_scan_start")
async def admin_scan_start(query: CallbackQuery, state: FSMContext):
    if not is_admin(query.from_user.id):
        await query.answer()
        return
    if admin_scan_lock.locked():
        await query.answer("Проверка уже выполняется. Дождитесь завершения.", show_alert=True)
        return
    data = await state.get_data()
    try:
        await scan_scope_title(data)
    except ValueError as exc:
        await query.answer(str(exc), show_alert=True)
        return
    if data.get("scan_country_id"):
        country = await get_catalog_country(int(data["scan_country_id"]))
        await state.update_data(scan_country=country["name"])
    async with admin_scan_lock:
        await run_admin_scan(query, state)


async def run_admin_scan(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id): return
    data = await state.get_data()
    interval = max(20, min(600, int(data.get("scan_interval") or 60)))
    limit = -1
    await query.answer("Запускаю осторожную проверку.")
    status_msg = query.message
    await safe_edit(
        status_msg,
        "<b>Глубокая проверка аккаунтов</b>\n\n"
        "Запускаю осторожную проверку. Не закрывайте бот до завершения.",
    )

    scan_country = data.get("scan_country")
    scan_sample = data.get("scan_sample_product_id")
    if scan_sample:
        products = await list_products_in_department(int(scan_sample), limit=-1)
        products = [p for p in products if p["status"] == "available"]
    else:
        products = await list_products(country=scan_country, status="available", limit=-1)
    total = len(products)
    scope_label = f"отдел #{scan_sample}" if scan_sample else (f"страна: {scan_country}" if scan_country else "весь склад")
    success = 0
    failed_data = {}
    
    for idx, p in enumerate(products, 1):
        if idx > 1:
            await asyncio.sleep(interval)
        await safe_edit(
            status_msg,
            f"<b>Глубокая проверка аккаунтов</b>\n\n"
            f"Проверяю: <b>{idx}/{total}</b>\n"
            f"Товар: <code>#{p['product_id']}</code>\n"
            f"Успешно: <b>{success}</b>\n"
            f"Ошибок: <b>{len(failed_data)}</b>\n\n"
            f"Область: <b>{html.escape(scope_label)}</b>",
        )
        try:
            res = await session_manager.verify_account_alive(p["product_id"])
        except SessionHandedOffError:
            failed_data[p["product_id"]] = "Авторизация передана покупателю; проверка пропущена."
            continue
        if res.get("alive") and not res.get("frozen"):
            await update_product_info(p["product_id"], 
                phone=res["phone"],
                telegram_id=res["user_id"],
                username=res["username"],
                first_name=res["first_name"]
            )
            success += 1
        else:
            error = res.get("error", "Аккаунт заморожен или сессия не авторизована")
            failed_data[p["product_id"]] = error
            if res.get("dead") or res.get("frozen"):
                await mark_available_product_dead(p["product_id"], checked_at=res.get("checked_at"))
    await state.update_data(last_scan_errors=failed_data)
    
    kb = []
    if failed_data:
        kb.append([InlineKeyboardButton(text="Посмотреть ошибки", callback_data="admin_scan_failed_list")])
    kb.append([InlineKeyboardButton(text="В админку", callback_data="admin_home", icon_custom_emoji_id=BTN_ICON_ADMIN)])
    
    await status_msg.edit_text(
        f"<b>Сканирование завершено</b>\n\n"
        f"Проверено: <b>{total}</b>\n"
        f"Успешно: <b>{success}</b>\n"
        f"Ошибок: <b>{len(failed_data)}</b>\n\n"
        "Замороженные и неавторизованные аккаунты сняты с продажи. При ошибке соединения товар остаётся в наличии.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=kb)
    )

@dp.callback_query(F.data == "admin_scan_failed_list")
async def admin_scan_failed_list(query: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    errors = data.get("last_scan_errors", {})
    if not errors:
        await query.answer("Ошибок не найдено.", show_alert=True)
        return
    
    rows = []
    for pid in errors.keys():
        rows.append([InlineKeyboardButton(text=f"Товар #{pid}", callback_data=f"scan_err_det:{pid}")])
    
    rows.append([InlineKeyboardButton(text="Назад", callback_data="admin_home", icon_custom_emoji_id=BTN_ICON_BACK)])
    await safe_edit(query.message, "<b>Ошибки сканирования</b>\n\nВыберите товар:", InlineKeyboardMarkup(inline_keyboard=rows))

@dp.callback_query(F.data.startswith("scan_err_det:"))
async def admin_scan_failed_detail(query: CallbackQuery, state: FSMContext):
    pid = int(query.data.split(":")[1])
    data = await state.get_data()
    errors = data.get("last_scan_errors", {})
    err_text = errors.get(pid, "No error saved")
    
    product = await get_product(pid)
    if not product:
        await query.answer("Товар не найден.")
        return
        
    text = (
        f"<b>Ошибка сканирования товара #{pid}</b>\n\n"
        f"Ошибка: <code>{html.escape(err_text)}</code>\n\n"
        + f"{product_admin_text(product)}"
    )
    
    await safe_edit(
        query.message,
        text,
        admin_product_detail_kb(
            pid,
            back_callback="admin_scan_failed_list",
            can_terminate_sessions=has_server_session(product),
            can_delete_permanently=True,
        ),
    )


@dp.message(AdminSearchUserStates.waiting_user_query)
async def admin_user_search_process(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    query_text = (message.text or "").strip()
    if len(query_text) < 2:
        await message.answer("Введите ID, @username или имя пользователя.")
        return
    users = await search_users(query_text, limit=20)
    if not users:
        await state.clear()
        await message.answer("Пользователь не найден.")
        return
    await state.clear()
    user = users[0]
    if len(users) == 1:
        text = f"<b>Пользователь</b>\n\nID: <code>{user['user_id']}</code>\n<b>Ник:</b> @{html.escape(user['username'] or '—')}\n<b>Имя:</b> {html.escape(user['first_name'] or '—')}\n{ICON_COIN} <b>Баланс:</b> {fmt_money(float(user['balance']))}"
        await message.answer(text, reply_markup=admin_user_manage_kb(int(user['user_id'])))
        return
    rows = [[InlineKeyboardButton(text=f"{u['user_id']} • @{u['username'] or '—'} • {fmt_money(float(u['balance']))}", callback_data=f"admin_user_topup:{u['user_id']}")] for u in users]
    await message.answer(f"<b>Найдено пользователей:</b> {len(users)}\n\nВыберите пользователя:", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))

@dp.callback_query(F.data == "admin_product_search")
async def admin_product_search_start(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    await state.set_state(AdminSearchProductStates.waiting_product_query)
    await safe_edit(
        query.message,
        "<b>Поиск товара</b>\n\n"
        "Отправьте номер телефона аkkаунта или ID товара.",
        cancel_flow_kb("admin_home"),
    )


@dp.message(AdminSearchProductStates.waiting_product_query)
async def admin_product_search_process(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    query_text = (message.text or "").strip()
    if len(query_text) < 2:
        await message.answer("Отправьте номер телефона или ID товара.")
        return
    products = await search_products(query_text, limit=20)
    if not products:
        await message.answer("Товар не найден.", reply_markup=admin_home_kb())
        await state.clear()
        return
    await state.clear()
    if len(products) == 1:
        product = products[0]
        has_session = has_server_session(product)
        can_fetch_code = has_session and product["status"] in {"waiting_code", "verifying", "sold"}
        await message.answer(
            product_admin_text(product),
            reply_markup=admin_product_detail_kb(
                int(product["product_id"]),
                back_callback="admin_product_search",
                can_terminate_sessions=has_session,
                can_fetch_code=can_fetch_code,
                can_delete_permanently=True,
            ),
        )
        return

    rows = []
    for product in products:
        rows.append([
            InlineKeyboardButton(
                text=f"#{product['product_id']} {product['phone'] or '—'} • {product['title']}",
                callback_data=f"admin_stock_product:{product['product_id']}:search",
            )
        ])
    await message.answer(
        f"<b>Найдено товаров:</b> {len(products)}\n\nВыберите нужный:",
        reply_markup=admin_product_search_results_kb(rows),
    )


@dp.callback_query(F.data.startswith("admin_user_purchases:"))
async def admin_user_purchases_view(query: CallbackQuery):
    if not is_admin(query.from_user.id): return
    target_id = int(query.data.split(":")[1])
    purchases = await list_user_purchases(target_id)
    if not purchases:
        await query.answer("У этого пользователя нет покупок.", show_alert=True)
        return
    
    lines = [f"<b>История покупок пользователя</b> <code>{target_id}</code>\n"]
    lines.append(f"Всего покупок: <b>{len(purchases)}</b>\n")
    
    for idx, p in enumerate(purchases[:20], 1):
        product_id = p['product_id']
        title = p['title']
        country = p['country']
        price = fmt_money(float(p['price']))
        date = p['created_at'][:10] if p['created_at'] else "—"
        account_name = p['first_name'] or p['username'] or '—'
        lines.append(f"{idx}. <b>{account_name}</b> | {title} ({country}) - {price} [{date}]")
        lines.append(f"   ID товара: <code>{product_id}</code>")
    
    text = "\n".join(lines)
    
    # Добавляем кнопки для каждого товара
    kb = InlineKeyboardMarkup(inline_keyboard=[])
    for idx, p in enumerate(purchases[:5], 1):
        kb.inline_keyboard.append([
            InlineKeyboardButton(
                text=f"Детали товара #{idx}: {p['title'][:20]}",
                callback_data=f"admin_purchase_detail:{target_id}:{p['product_id']}"
            )
        ])
    
    kb.inline_keyboard.append([InlineKeyboardButton(text="Назад", callback_data=f"admin_home", icon_custom_emoji_id=BTN_ICON_BACK)])
    
    await query.message.answer(text, reply_markup=kb)
    await query.answer()


@dp.callback_query(F.data.startswith("admin_purchase_detail:"))
async def admin_purchase_detail_view(query: CallbackQuery):
    """Показывает полную информацию о товаре из истории покупок админу (с session и tdata)"""
    if not is_admin(query.from_user.id): return
    
    parts = query.data.split(":")
    if len(parts) >= 3:
        target_id = int(parts[1])
        product_id = int(parts[2])
    else:
        target_id = 0
        product_id = int(parts[1])
    product = await get_product(product_id)
    
    if not product:
        await query.answer("Товар не найден.", show_alert=True)
        return
    
    # Читаем session файл если существует
    session_info = "—"
    if product['session_path']:
        try:
            session_file = Path(product['session_path'])
            if session_file.exists():
                session_info = f"Существует\n{product['session_path']}"
            else:
                session_info = "Файл не найден"
        except:
            session_info = "Ошибка чтения"
    
    # Читаем tdata если существует
    tdata_info = "—"
    if product['session_path']:
        try:
            session_file = Path(product['session_path'])
            tdata_path = session_file.parent / "tdata"
            if tdata_path.exists():
                tdata_info = f"Существует\n{tdata_path}"
            else:
                tdata_info = "Папка не найдена"
        except:
            tdata_info = "Ошибка чтения"
    
    text = (
        "<b>Полная информация о товаре</b>\n\n"
        f"<b>Основная информация:</b>\n"
        f"<b>Товар:</b> {html.escape(product['title'])}\n"
        f"🆔 <b>ID:</b> <code>{product['product_id']}</code>\n"
        f"{ICON_COUNTRY} <b>Страна:</b> {html.escape(product['country'])}\n"
        f"<b>Цена:</b> {fmt_money(float(product['price']))}\n"
        f"<b>Статус:</b> {html.escape(product['status'])}\n\n"
        
        f"<b>Данные аkkаунта:</b>\n"
        f"<b>Телефон:</b> <code>{html.escape(product['phone'] or '—')}</code>\n"
        f"<b>Username:</b> {html.escape(product['username'] or '—')}\n"
        f"<b>Имя:</b> {html.escape(product['first_name'] or '—')}\n"
        f"🔐 <b>2FA пароль:</b> {html.escape(product['twofa_password'] or 'нет')}\n"
        f"<b>К0d/заметка:</b> {html.escape(product['extra_code'] or 'нет')}\n"
        f"<b>Описание:</b> {render_description_html(product['description']) or '—'}\n\n"
        
        f"<b>Файлы сессии:</b>\n"
        f"Session: {session_info}\n"
        f"tdata: {tdata_info}\n\n"
        
        f"<b>История продажи:</b>\n"
        f"Покупатель: <code>{product['sold_to'] or '—'}</code>\n"
        f"Дата продажи: <b>{product['sold_at'][:10] if product['sold_at'] else '—'}</b>\n"
        f"Цена продажи: <b>{fmt_money(float(product['sold_price'])) if product['sold_price'] else '—'}</b>"
    )
    
    await query.message.answer(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="session+json ZIP", callback_data=f"admin_download_session:{product_id}"),
            InlineKeyboardButton(text="tdata ZIP", callback_data=f"admin_download_tdata:{product_id}"),
        ],
        [InlineKeyboardButton(text="Назад к покупкам", callback_data=f"admin_user_purchases:{target_id}" if target_id else "admin_home", icon_custom_emoji_id=BTN_ICON_BACK)]
    ]))
    await query.answer()


@dp.callback_query(F.data.startswith("admin_user_topup:"))
async def admin_user_topup_btn(query: CallbackQuery, state: FSMContext):
    if not is_admin(query.from_user.id): return
    target_id = int(query.data.split(":")[1])
    await state.update_data(target_user_id=target_id, balance_multiplier=1)
    await state.set_state(AdminTopUpStates.waiting_amount)
    await safe_edit(query.message, f"<b>{ICON_COIN} Выдача баланса</b>\n\nПользователь: <code>{target_id}</code>\nВведите сумму:", cancel_flow_kb("admin_home"))
    await query.answer()


@dp.callback_query(F.data.startswith("admin_user_charge:"))
async def admin_user_charge_btn(query: CallbackQuery, state: FSMContext):
    if not is_admin(query.from_user.id): return
    target_id = int(query.data.split(":")[1])
    await state.update_data(target_user_id=target_id, balance_multiplier=-1)
    await state.set_state(AdminTopUpStates.waiting_amount)
    await safe_edit(query.message, f"<b>Списание баланса</b>\n\nПользователь: <code>{target_id}</code>\nВведите сумму:", cancel_flow_kb("admin_home"))
    await query.answer()

@dp.callback_query(F.data.startswith("admin_user_reset:"))
async def admin_user_reset_btn(query: CallbackQuery):
    if not is_admin(query.from_user.id):
        return
    target_id = int(query.data.split(":")[1])
    user = await get_user(target_id)
    username = user["username"] if user and user["username"] else "—"
    balance = await get_balance(target_id)
    text = (
        f"{ICON_BLOCK} <b>Обнулить баланс?</b>\n\n"
        f"Пользователь: <code>{target_id}</code>\n"
        f"Ник: @{html.escape(username)}\n"
        f"Текущий баланс: <b>{fmt_money(balance)}</b>\n\n"
        "Действие изменит баланс пользователя на 0."
    )
    await safe_edit(
        query.message,
        text,
        InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Да, обнулить", callback_data=f"admin_user_reset_confirm:{target_id}", icon_custom_emoji_id=BTN_ICON_CANCEL)],
            [InlineKeyboardButton(text="Нет", callback_data=f"admin_user_purchases:{target_id}", icon_custom_emoji_id=BTN_ICON_BACK)],
            [InlineKeyboardButton(text="В админку", callback_data="admin_home", icon_custom_emoji_id=BTN_ICON_ADMIN)],
        ]),
    )
    await query.answer()


@dp.callback_query(F.data.startswith("admin_user_reset_confirm:"))
async def admin_user_reset_confirm(query: CallbackQuery):
    if not is_admin(query.from_user.id):
        return
    target_id = int(query.data.split(":")[1])
    await add_balance(
        target_id,
        -await get_balance(target_id),
        "admin_reset",
        f"Баланс обнулён администратором {query.from_user.id}",
    )
    user = await get_user(target_id)
    username = user["username"] if user and user["username"] else "—"
    text = (
        f"<b>Пользователь</b>\n\n"
        f"ID: <code>{target_id}</code>\n"
        f"<b>Ник:</b> @{html.escape(username)}\n"
        f"{ICON_COIN} <b>Баланс:</b> {fmt_money(0)} (обнулен)\n"
    )
    await safe_edit(query.message, text, admin_user_manage_kb(target_id))
    await query.answer("Баланс обнулен.", show_alert=True)
    try:
        await bot.send_message(target_id, f"{ICON_COIN} Ваш баланс был обнулен администратором.")
    except Exception:
        pass

@dp.callback_query(F.data.startswith("admin_claim_ask:"))
async def admin_claim_ask(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not await require_admin(query):
        return
    try:
        product_id = int(query.data.split(":", 1)[1])
    except Exception:
        await query.answer("Некорректный товар.", show_alert=True)
        return
    product = await get_product(product_id)
    if not product:
        await query.answer("Товар не найден.", show_alert=True)
        return
    if product["status"] not in {"available", "waiting_code"}:
        await query.answer("Этот аккаунт уже не в наличии.", show_alert=True)
        return
    back_callback = "admin_home" if query.data.endswith(":admin") else "admin_stock_product:%s" % product_id
    text = (
        "<b>Подтвердите действие</b>\n\n"
        f"Забрать аkkаунт со склада?\n\n"
        f"{ICON_PURCHASE_TAG} <b>Товар:</b> {html.escape(product['title'])}\n"
        f"<b>Телефон:</b> <code>{html.escape(product['phone'] or '—')}</code>"
    )
    await safe_edit(query.message, text, admin_claim_confirm_kb(product_id, back_callback))


@dp.callback_query(F.data.startswith("admin_claim:"))
async def admin_claim_product(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not await require_admin(query):
        return
    try:
        parts = query.data.split(":", 2)
        product_id = int(parts[1])
        back_callback = parts[2] if len(parts) > 2 else "admin_home"
    except Exception:
        await query.answer("Некорректный товар.", show_alert=True)
        return
    product = await get_product(product_id)
    if not product:
        await query.answer("Товар не найден.", show_alert=True)
        return
    if product["status"] not in {"available", "waiting_code"}:
        await query.answer("Этот аккаунт уже не в наличии.", show_alert=True)
        return
    if not await claim_product_for_admin(query.from_user.id, product_id):
        await query.answer("Не удалось забрать аккаунт.", show_alert=True)
        return
    product = await get_product(product_id)
    await log_purchase("admin_action", action=f"Админ забрал аккаунт #{product_id} ({product['phone']})", admin_id=query.from_user.id)
    await safe_edit(query.message, "Аккаунт забран со склада.\n\n" + product_admin_text(product), back_to_main_kb(True))

@dp.callback_query(F.data == "admin_home")
async def admin_home(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        await query.answer("Нет доступа.", show_alert=True)
        return
    await safe_edit(query.message, "<b>Админка</b>", admin_home_kb())


async def run_broadcast(
    admin_id: int,
    *,
    source_chat_id: int | None = None,
    source_message_id: int | None = None,
    html_text: str = "",
) -> None:
    """Broadcast a copied Telegram message or legacy HTML text.

    Copying is deliberate: it retains all native Telegram entities, including
    Premium custom emoji, formatting, links, photos and their captions.
    """
    user_ids = await list_all_user_ids()
    rendered_text = render_description_html(html_text)
    use_message_copy = bool(source_chat_id and source_message_id)
    sent = 0
    blocked = 0
    failed = 0

    async def send_to(user_id: int) -> None:
        if use_message_copy:
            await bot.copy_message(
                chat_id=user_id,
                from_chat_id=int(source_chat_id),
                message_id=int(source_message_id),
            )
        else:
            await bot.send_message(user_id, rendered_text)

    for user_id in user_ids:
        try:
            await send_to(user_id)
            sent += 1
            await asyncio.sleep(0.05)
        except TelegramRetryAfter as exc:
            await asyncio.sleep(float(exc.retry_after) + 1)
            try:
                await send_to(user_id)
                sent += 1
            except TelegramForbiddenError:
                blocked += 1
            except TelegramAPIError:
                failed += 1
        except TelegramForbiddenError:
            blocked += 1
        except TelegramAPIError:
            failed += 1

    await log_purchase(
        "admin_action",
        action=f"Рассылка завершена: отправлено {sent}, недоступно {blocked}, ошибок {failed}",
        admin_id=admin_id,
    )
    try:
        await bot.send_message(
            admin_id,
            "<b>Рассылка завершена</b>\n\n"
            f"<b>Всего пользователей:</b> {len(user_ids)}\n"
            f"<b>Отправлено:</b> {sent}\n"
            f"<b>Недоступно/заблокировали:</b> {blocked}\n"
            f"<b>Ошибок:</b> {failed}",
            reply_markup=admin_home_kb(),
        )
    except TelegramAPIError:
        logger.warning("Could not send broadcast report to admin %s", admin_id)


@dp.callback_query(F.data == "admin_broadcast")
async def admin_broadcast_start(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        await query.answer("Нет доступа.", show_alert=True)
        return
    await state.set_state(AdminBroadcastStates.waiting_text)
    await safe_edit(
        query.message,
        "<b>Рассылка</b>\n\n"
        "Отправьте готовое сообщение или фото с подписью одним сообщением.\n\n"
        "Форматирование, ссылки и Premium-эмодзи сохранятся как в вашем сообщении.\n"
        "HTML Premium-эмодзи тоже поддерживается: "
        "<code>&lt;tg-emoji emoji-id=\"...\"&gt;⭐️&lt;/tg-emoji&gt;</code>.",
        cancel_flow_kb("admin_home"),
    )


@dp.message(AdminBroadcastStates.waiting_text)
async def admin_broadcast_text(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    source_text = (message.text or message.caption or "").strip()
    has_photo = bool(message.photo)
    if not source_text and not has_photo:
        await message.answer("Отправьте текст или фото с подписью.")
        return
    if len(source_text) > 4000:
        await message.answer("Текст слишком длинный.")
        return
    # Raw tg-emoji HTML is not a Telegram entity in an incoming message.
    # Keep the previous renderer for that optional input form; every native
    # Telegram message is copied verbatim so all its entities survive.
    use_html_fallback = bool(source_text and "<tg-emoji" in source_text.lower() and not has_photo)
    await state.update_data(
        broadcast_source_chat_id=message.chat.id,
        broadcast_source_message_id=message.message_id,
        broadcast_html_text=message_text_with_custom_emoji(message).strip() if use_html_fallback else "",
        broadcast_uses_copy=not use_html_fallback,
    )
    await message.answer(
        "<b>Предпросмотр рассылки</b>\n\n"
        + ("Фото и подпись выше будут отправлены всем." if has_photo else "Сообщение выше будет отправлено всем."),
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="Отправить всем", callback_data="broadcast_confirm", icon_custom_emoji_id=BTN_ICON_CHECK)],
                [InlineKeyboardButton(text="Отменить", callback_data="cancel_flow:admin_home", icon_custom_emoji_id=BTN_ICON_CANCEL)],
            ]
        ),
    )


@dp.callback_query(F.data == "broadcast_confirm")
async def admin_broadcast_confirm(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        await query.answer("Нет доступа.", show_alert=True)
        return
    data = await state.get_data()
    source_chat_id = data.get("broadcast_source_chat_id")
    source_message_id = data.get("broadcast_source_message_id")
    html_text = str(data.get("broadcast_html_text") or "").strip()
    uses_copy = bool(data.get("broadcast_uses_copy"))
    await state.clear()
    if not html_text and not (uses_copy and source_chat_id and source_message_id):
        await safe_edit(query.message, "Текст рассылки не найден.", admin_home_kb())
        return
    total = len(await list_all_user_ids())
    await safe_edit(
        query.message,
        "<b>Рассылка запущена</b>\n\n"
        f"Получателей в базе: <b>{total}</b>\n"
        "По завершении пришлю отчёт.",
        admin_home_kb(),
    )
    asyncio.create_task(
        run_broadcast(
            query.from_user.id,
            source_chat_id=int(source_chat_id) if uses_copy else None,
            source_message_id=int(source_message_id) if uses_copy else None,
            html_text=html_text,
        )
    )


@dp.callback_query(F.data.startswith("admin_stats:"))
@dp.callback_query(F.data == "admin_stats")
async def admin_stats(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    from .sales_stats import PERIODS, get_sales_report, render_sales_report

    period = query.data.partition(":")[2] or "today"
    if period not in PERIODS:
        period = "today"
    report = await get_sales_report(period, excluded_account_buyers=settings.admin_ids)
    await safe_edit(query.message, render_sales_report(report), admin_stats_kb(period))


@dp.callback_query(F.data == "admin_export_database")
async def admin_export_database(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    
    await query.message.edit_text("Создаю Excel файл...")
    
    try:
        filepath = await create_full_database_excel()
        if filepath:
            await query.message.answer_document(
                FSInputFile(filepath),
                caption="<b>Экспорт базы данных</b>\n\nПользователи, покупки и товары.",
                parse_mode=ParseMode.HTML
            )
            await query.message.edit_text("Excel файл отправлен.")
        else:
            await query.message.edit_text("Не удалось создать Excel файл.")
    except Exception as e:
        logger.error(f"Ошибка при создании Excel: {e}")
        await query.message.edit_text(f"Ошибка: {html.escape(str(e))}")


@dp.callback_query(F.data == "admin_reset_stats")
async def admin_reset_stats(query: CallbackQuery):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id):
        return
    
    # Подтверждение перед сбросом
    confirm_kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="Да, сбросить", callback_data="admin_reset_stats_confirm"),
            InlineKeyboardButton(text="Отменить", callback_data="admin_stats", icon_custom_emoji_id=BTN_ICON_CANCEL),
        ]
    ])
    
    await query.answer()
    await safe_edit(query.message, "<b>Подтвердите сброс</b>\n\nИстория покупок и балансы будут очищены. Товары сохранятся.", confirm_kb)


@dp.callback_query(F.data == "admin_reset_revenue")
async def admin_reset_revenue(query: CallbackQuery):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id):
        return
    confirm_kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="Да, сбросить", callback_data="admin_reset_revenue_confirm"),
            InlineKeyboardButton(text="Отменить", callback_data="admin_stats", icon_custom_emoji_id=BTN_ICON_CANCEL),
        ]
    ])
    await query.answer()
    await safe_edit(
        query.message,
        "<b>Сбросить выручку?</b>\n\nИстория продаж сохранится, но сумма выручки в статистике начнет считаться заново.",
        confirm_kb,
    )


@dp.callback_query(F.data == "admin_reset_revenue_confirm")
async def admin_reset_revenue_confirm(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    reset_at = await reset_revenue_stats()
    await log_purchase("admin_action", action="Сброшена выручка в статистике", admin_id=query.from_user.id)
    stats = await get_stats()
    text = (
        "<b>Выручка сброшена</b>\n\n"
        f"<b>Сумма склада:</b> {fmt_money(stats['stock_value'])}\n"
        f"Выручка: <b>{fmt_money(stats['revenue'])}</b>\n"
        f"Аккаунты: <b>{fmt_money(stats.get('accounts_revenue', 0))}</b>\n"
        f"Услуги: <b>{fmt_money(stats.get('services_revenue', 0))}</b>\n"
        f"Считается с: <code>{html.escape(reset_at[:19])}</code>"
    )
    await safe_edit(query.message, text, admin_stats_kb())


@dp.callback_query(F.data == "admin_reset_stats_confirm")
async def admin_reset_stats_confirm(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    
    try:
        await reset_stats()
        await log_purchase("admin_action", action="Сброс статистики и балансов", admin_id=query.from_user.id)
        await query.message.edit_text(
            "<b>Статистика сброшена</b>\n\n"
            "Товары сохранены.\n"
            "История покупок очищена.\n"
            "Балансы очищены.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="В админку", callback_data="admin_home", icon_custom_emoji_id=BTN_ICON_ADMIN)]
            ])
        )
    except Exception as e:
        logger.error(f"Ошибка при сбросе статистики: {e}")
        await query.message.edit_text(
            f"<b>Ошибка при сбросе статистики</b>\n\n"
            f"<code>{str(e)[:100]}</code>\n\n"
            "Попробуйте позже.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="В админку", callback_data="admin_home", icon_custom_emoji_id=BTN_ICON_ADMIN)]
            ])
        )




@dp.callback_query(F.data == "admin_catalog")
async def admin_catalog(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    text = (
        "<b>Страны каталога</b>\n\n"
        "Эти страны показываются в каталоге отдельными кнопками. "
        "При добавлении аккаунта товар можно положить в одну из них."
    )
    await safe_edit(query.message, text, admin_catalog_kb(await build_admin_country_rows()))


async def render_admin_country(message: Message, country_id: int) -> None:
    country = await get_catalog_country(country_id)
    if not country:
        await safe_edit(message, "Кнопка страны не найдена.", admin_catalog_kb(await build_admin_country_rows()))
        return
    total = await count_products(country=country["name"])
    groups = await list_product_departments(country=country["name"], limit=20)
    group_rows = []
    for group in groups:
        stock_count = int(group["stock_count"] or 0)
        stock_text = f"{stock_count} шт" if stock_count else "нет в наличии"
        group_rows.append([
            InlineKeyboardButton(
                text=f"{group['title']} • {fmt_money(float(group['price']))} • {stock_text}",
                callback_data=f"admin_product_group:{group['sample_product_id']}:{country_id}",
            )
        ])
    text = (
        "<b>Страна каталога</b>\n\n"
        f"Название: <b>{html.escape(country['name'])}</b>\n"
        f"<b>Premium-флаг:</b> <code>{html.escape(country['icon_custom_emoji_id'] or 'не задан')}</code>\n"
        f"<b>Прокси:</b> {'свой' if await get_catalog_country_proxy(country_id) else 'общий'}\n"
        f"<b>В наличии:</b> {total}\n"
        f"<b>Типов товара:</b> {len(groups)}"
    )
    await safe_edit(message, text, admin_country_kb(country_id, group_rows))


@dp.callback_query(F.data.startswith("admin_country:"))
async def admin_country_view(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    country_id = int(query.data.rsplit(":", 1)[1])
    await render_admin_country(query.message, country_id)


@dp.callback_query(F.data.startswith("admin_department_create:"))
async def admin_department_create_start(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    try:
        country_id = int(query.data.split(":", 1)[1])
    except ValueError:
        await query.answer("Страна не найдена.", show_alert=True)
        return
    country = await get_catalog_country(country_id)
    if not country:
        await query.answer("Кнопка страны не найдена.", show_alert=True)
        return
    await state.update_data(department_country_id=country_id, department_country_name=country["name"])
    await state.set_state(AdminCatalogStates.waiting_department_title)
    await safe_edit(
        query.message,
        "<b>Создать отдел</b>\n\n"
        f"{ICON_COUNTRY} <b>Страна:</b> {html.escape(country['name'])}\n\n"
        "Отправьте название отдела, например <code>+7 RU | Рег имо</code>.",
        cancel_flow_kb(f"admin_country:{country_id}"),
    )


@dp.message(AdminCatalogStates.waiting_department_title)
async def admin_department_create_title(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    title = " ".join(message_text_with_custom_emoji(message).strip().split())
    if len(title) < 3:
        await message.answer("Название отдела слишком короткое.")
        return
    await state.update_data(department_title=title)
    await state.set_state(AdminCatalogStates.waiting_department_price)
    await message.answer(
        f"Название отдела: <b>{html.escape(title)}</b>\n\n"
        f"Теперь отправьте цену в {html.escape(settings.currency)}. Пример: <code>25</code>.",
        reply_markup=cancel_flow_kb(f"admin_country:{(await state.get_data()).get('department_country_id', 0)}"),
    )


@dp.message(AdminCatalogStates.waiting_department_price)
async def admin_department_create_price(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    price = parse_float(message.text or "")
    if price is None or price < 0:
        await message.answer("Нужна корректная цена от 0.")
        return
    await state.update_data(department_price=price)
    await state.set_state(AdminCatalogStates.waiting_department_description)
    await message.answer(
        "Отправьте описание для карточки отдела. Форматирование и премиум-эмодзи сохраняются. Если не нужно — отправьте <code>-</code>.",
        reply_markup=cancel_flow_kb(f"admin_country:{(await state.get_data()).get('department_country_id', 0)}"),
    )


@dp.message(AdminCatalogStates.waiting_department_description)
async def admin_department_create_description(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    await state.update_data(department_description=description_from_message(message))
    await state.set_state(AdminCatalogStates.waiting_department_extra_code)
    await message.answer(
        "Отправьте заметку после покупки. Если не нужно — отправьте <code>-</code>.",
        reply_markup=cancel_flow_kb(f"admin_country:{(await state.get_data()).get('department_country_id', 0)}"),
    )


@dp.message(AdminCatalogStates.waiting_department_extra_code)
async def admin_department_create_finish(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    data = await state.get_data()
    country_id = int(data.get("department_country_id") or 0)
    title = str(data.get("department_title") or "")
    price = float(data.get("department_price") or 0)
    description = str(data.get("department_description") or "")
    extra_code_raw = (message.text or "").strip()
    extra_code = "" if extra_code_raw == "-" else extra_code_raw
    try:
        department_id = await create_catalog_department(
            country_id=country_id,
            title=title,
            price=price,
            description=description,
            extra_code=extra_code,
            created_by=message.from_user.id,
        )
    except Exception as exc:
        await message.answer(f"Не удалось создать отдел: {html.escape(str(exc))}")
        return
    await state.clear()
    country_name = data.get("department_country_name") or ""
    await log_purchase(
        "admin_action",
        action=f"Создан отдел #{department_id}: {country_name} / {title} / {fmt_money(price)}",
        admin_id=message.from_user.id,
    )
    await message.answer(
        f"{ICON_SUCCESS} <b>Отдел создан</b>\n\n"
        f"<b>Название:</b> {html.escape(title)}\n"
        f"{ICON_COUNTRY} <b>Страна:</b> {html.escape(str(country_name))}\n"
        f"<b>Цена:</b> {fmt_money(price)}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="К стране", callback_data=f"admin_country:{country_id}", icon_custom_emoji_id=BTN_ICON_BACK)],
        ]),
    )


@dp.callback_query(F.data.startswith("admin_product_group:"))
async def admin_product_group_view(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    try:
        parts = query.data.split(":")
        sample_product_id = int(parts[1])
        country_id = int(parts[2])
        page = max(0, int(parts[3])) if len(parts) > 3 else 0
        stock_page = max(0, int(parts[4][1:])) if len(parts) > 4 and parts[4].startswith("s") else None
    except (ValueError, IndexError):
        await query.answer("Тип товара не найден.", show_alert=True)
        return
    group = await get_product_department(sample_product_id)
    if not group:
        await query.answer("Этот тип товара закончился.", show_alert=True)
        return
    available_products = [product for product in await list_products_in_department(sample_product_id, limit=100_000) if product["status"] == "available"]
    total_accounts = len(available_products)
    total_pages = -(-total_accounts // PAGE_SIZE) if total_accounts else 1
    page = min(page, total_pages - 1)
    page_products = available_products[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]
    account_rows = [
        [InlineKeyboardButton(
            text=product["phone"] or "—",
            callback_data=f"admin_stock_product:{product['product_id']}:group:{sample_product_id}:{country_id}:{page}" + (f":s{stock_page}" if stock_page is not None else ""),
        )]
        for product in page_products
    ]
    await safe_edit(
        query.message,
        product_group_admin_text(group),
        admin_product_group_kb(
            int(group["sample_product_id"]),
            country_id,
            account_rows=account_rows,
            page=page,
            total_pages=total_pages,
            stock_page=stock_page,
        ),
    )

@dp.callback_query(F.data.startswith("admin_group_sessions_zip:"))
async def admin_group_sessions_zip(query: CallbackQuery):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id):
        return
    try:
        _, sample_id_raw, _country_id_raw = query.data.split(":", 2)
        sample_product_id = int(sample_id_raw)
    except (ValueError, IndexError):
        await query.answer("Department not found.", show_alert=True)
        return

    group = await get_product_department(sample_product_id)
    if not group:
        await query.answer("Department not found.", show_alert=True)
        return
    products = [product for product in await list_products_in_department(sample_product_id, limit=100_000) if product["status"] == "available"]
    session_files = []
    for product in products:
        session_file = product_session_file(product)
        if session_file:
            session_files.append((product, session_file))
    if not session_files:
        await query.answer("No available session files in this department.", show_alert=True)
        return

    await query.answer("Building ZIP archive...")
    safe_group_name = safe_filename_part(group["title"], f"department_{abs(sample_product_id)}")
    with tempfile.TemporaryDirectory(prefix="group_sessions_") as tmp:
        archive_path = Path(tmp) / f"sessions_{safe_group_name}.zip"
        with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
            for product, session_file in session_files:
                file_label = safe_filename_part(product["phone"] or product["product_id"], str(product["product_id"]))
                archive.write(session_file, arcname=f"account_{file_label}.session")
        await query.message.answer_document(
            FSInputFile(archive_path, filename=archive_path.name),
            caption=(
                f"{ICON_FOLDER} <b>Department sessions</b>\n\n"
                f"<b>Department:</b> {html.escape(group['title'])}\n"
                f"<b>Files in archive:</b> {len(session_files)}"
            ),
        )
    await log_purchase(
        "admin_action",
        action=f"Downloaded department sessions ZIP: {group['country']} / {group['title']}; files: {len(session_files)}",
        admin_id=query.from_user.id,
    )

@dp.callback_query(F.data.startswith("admin_edit_group:"))
async def admin_edit_group_choice(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    try:
        _, sample_id_raw, country_id_raw = query.data.split(":", 2)
        sample_product_id = int(sample_id_raw)
        country_id = int(country_id_raw)
    except (ValueError, IndexError):
        await query.answer("Тип товара не найден.", show_alert=True)
        return
    group = await get_product_department(sample_product_id)
    if not group:
        await query.answer("Этот тип товара закончился.", show_alert=True)
        return
    await state.update_data(edit_group_sample_id=sample_product_id, edit_group_country_id=country_id)
    await safe_edit(
        query.message,
        product_group_admin_text(group) + "\n\nЧто редачим?",
        InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Название", callback_data="edit_group_field:title")],
            [InlineKeyboardButton(text="Цена", callback_data="edit_group_field:price")],
            [InlineKeyboardButton(text="Описание", callback_data="edit_group_field:description")],
            [InlineKeyboardButton(text="Заметка после покупки", callback_data="edit_group_field:extra_code")],
            [InlineKeyboardButton(text="Отменить", callback_data=f"admin_product_group:{sample_product_id}:{country_id}", icon_custom_emoji_id=BTN_ICON_CANCEL)],
        ]),
    )


@dp.callback_query(F.data.startswith("admin_remove_group_ask:"))
async def admin_remove_group_ask(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    try:
        _, sample_id_raw, country_id_raw = query.data.split(":", 2)
        sample_product_id = int(sample_id_raw)
        country_id = int(country_id_raw)
    except (ValueError, IndexError):
        await query.answer("Отдел не найден.", show_alert=True)
        return
    group = await get_product_department(sample_product_id)
    if not group:
        await query.answer("Отдел не найден.", show_alert=True)
        return
    text = (
        "<b>Удалить отдел полностью?</b>\n\n"
        f"<b>Название:</b> {html.escape(group['title'])}\n"
        f"{ICON_COUNTRY} <b>Страна:</b> {html.escape(group['country'])}\n"
        f"<b>В наличии:</b> {int(group['stock_count'] or 0)}\n"
        f"<b>Всего аккаунтов:</b> {int(group['total_count'] or 0)}\n\n"
        "Будут безвозвратно удалены все аккаунты отдела, их записи и session-файлы на сервере."
    )
    await safe_edit(query.message, text, admin_product_group_remove_confirm_kb(sample_product_id, country_id))

@dp.callback_query(F.data.startswith("admin_remove_group:"))
async def admin_remove_group(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    try:
        _, sample_id_raw, country_id_raw = query.data.split(":", 2)
        sample_product_id = int(sample_id_raw)
        country_id = int(country_id_raw)
    except (ValueError, IndexError):
        await query.answer("Отдел не найден.", show_alert=True)
        return

    products = await list_all_products_in_department(sample_product_id)
    removed_session_files = 0
    for product in products:
        session_path = str(product["session_path"] or "")
        if not session_path or session_path == "pending":
            continue
        candidates = related_session_files(session_path)
        existing_before = sum(1 for path in candidates if path.exists())
        try:
            await session_manager.logout_and_delete_product_session(int(product["product_id"]))
        except Exception:
            logger.exception("Could not clean session for department product #%s", product["product_id"])
        removed_session_files += existing_before - sum(1 for path in candidates if path.exists())

    result = await delete_product_department_permanently(sample_product_id)
    if not result.get("ok"):
        await query.answer("Отдел не найден.", show_alert=True)
        return
    await log_purchase(
        "admin_action",
        action=(
            f"Отдел удалён полностью: {result['country']} / {result['title']}; "
            f"аккаунтов: {result['total']}; session-файлов: {removed_session_files}"
        ),
        admin_id=query.from_user.id,
    )
    text = (
        f"{ICON_SUCCESS} <b>Отдел удалён полностью</b>\n\n"
        f"<b>Название:</b> {html.escape(str(result['title']))}\n"
        f"{ICON_COUNTRY} <b>Страна:</b> {html.escape(str(result['country']))}\n"
        f"<b>Удалено аккаунтов:</b> {int(result['total'])}\n"
        f"<b>Удалено session-файлов:</b> {removed_session_files}"
    )
    await safe_edit(
        query.message,
        text,
        InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="К стране", callback_data=f"admin_country:{country_id}", icon_custom_emoji_id=BTN_ICON_BACK)]]),
    )

@dp.callback_query(F.data.startswith("edit_group_field:"))
async def admin_edit_group_field(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    field = query.data.split(":", 1)[1]
    prompts = {
        "title": "Введите новое название кнопки товара:",
        "price": "Введите новую цену:",
        "description": "Отправьте новое описание с форматированием и премиум-эмодзи (или - для удаления):",
        "extra_code": "Введите заметку после покупки (или - для удаления):",
    }
    if field not in prompts:
        await query.answer("Поле не найдено.", show_alert=True)
        return
    await state.update_data(edit_group_field=field)
    await state.set_state(AdminEditProductGroupStates.waiting_new_value)
    data = await state.get_data()
    country_id = int(data.get("edit_group_country_id") or 0)
    await safe_edit(query.message, prompts[field], cancel_flow_kb(f"admin_country:{country_id}"))


@dp.message(AdminEditProductGroupStates.waiting_new_value)
async def admin_edit_group_new_value(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    data = await state.get_data()
    sample_product_id = int(data.get("edit_group_sample_id") or 0)
    country_id = int(data.get("edit_group_country_id") or 0)
    field = data.get("edit_group_field")
    raw_value = message_text_with_custom_emoji(message).strip()
    if field == "price":
        value = parse_float(raw_value)
        if value is None or value < 0:
            await message.answer("Цена должна быть числом от 0.")
            return
    elif field == "description":
        value = description_from_message(message)
    elif field == "extra_code":
        value = "" if raw_value == "-" else raw_value
    elif field == "title":
        value = " ".join(raw_value.split())
        if len(value) < 3:
            await message.answer("Название слишком короткое.")
            return
    else:
        await message.answer("Поле не найдено.")
        await state.clear()
        return

    changed = await update_product_group_info(sample_product_id, **{field: value})
    await state.clear()
    if changed <= 0:
        await message.answer("Тип товара не найден или уже закончился.", reply_markup=admin_catalog_kb(await build_admin_country_rows()))
        return
    group = await get_product_department(sample_product_id)
    await log_purchase("admin_action", action=f"Обновлен тип товара sample #{sample_product_id}, поле {field}, товаров: {changed}", admin_id=message.from_user.id)
    if group:
        await message.answer(
            f"Обновлено аккаунтов: <b>{changed}</b>\n\n" + product_group_admin_text(group),
            reply_markup=admin_product_group_kb(int(group["sample_product_id"]), country_id),
        )
    else:
        await message.answer(
            f"Обновлено аккаунтов: <b>{changed}</b>",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="К стране", callback_data=f"admin_country:{country_id}")]]),
        )


@dp.callback_query(F.data == "admin_country_add")
async def admin_country_add_start(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    await state.set_state(AdminCatalogStates.waiting_country_name)
    await safe_edit(
        query.message,
        "<b>Новая страна</b>\n\nОтправьте название без флага, например <code>Узбекистан</code>.",
        cancel_flow_kb("admin_catalog"),
    )


@dp.message(AdminCatalogStates.waiting_country_name)
async def admin_country_add_name(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    name = " ".join((message.text or "").strip().split())
    if len(name) < 2:
        await message.answer("Название страны слишком короткое.")
        return
    await state.update_data(country_name=name)
    await state.set_state(AdminCatalogStates.waiting_country_icon)
    await message.answer(
        "<b>Premium-флаг</b>\n\n"
        "Отправьте premium emoji флага одним сообщением, HTML вида "
        "<code>&lt;tg-emoji emoji-id=\"...\"&gt;🇺🇿&lt;/tg-emoji&gt;</code> "
        "или сам ID.\n\n"
        "Если флаг не нужен, отправьте <code>-</code>.",
        reply_markup=cancel_flow_kb("admin_catalog"),
    )


@dp.message(AdminCatalogStates.waiting_country_icon)
async def admin_country_add_icon(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    data = await state.get_data()
    name = data.get("country_name") or ""
    raw_text = (message.text or "").strip()
    icon_id = None if raw_text == "-" else extract_custom_emoji_id(message)
    if raw_text != "-" and not icon_id:
        await message.answer("Не вижу premium emoji ID. Отправьте premium emoji, HTML с <code>emoji-id</code>, сам ID или <code>-</code>.")
        return
    try:
        country_id = await add_catalog_country(name, icon_id)
    except Exception as exc:
        await message.answer(f"Не удалось добавить страну: {html.escape(str(exc))}")
        return
    await state.clear()
    country = await get_catalog_country(country_id)
    await log_purchase("admin_action", action=f"Добавлена страна: {country['name']}", admin_id=message.from_user.id)
    await message.answer(
        f"Страна добавлена: <b>{html.escape(country['name'])}</b>",
        reply_markup=admin_catalog_kb(await build_admin_country_rows()),
    )


@dp.callback_query(F.data.startswith("admin_country_rename:"))
async def admin_country_rename_start(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    country_id = int(query.data.split(":", 1)[1])
    country = await get_catalog_country(country_id)
    if not country:
        await query.answer("Кнопка страны не найдена.", show_alert=True)
        return
    await state.update_data(
        rename_country_id=country_id,
        rename_country_old_name=country["name"],
        rename_country_old_icon=country["icon_custom_emoji_id"],
    )
    await state.set_state(AdminCatalogStates.waiting_country_rename)
    await safe_edit(
        query.message,
        "<b>Переименовать страну</b>\n\n"
        f"Сейчас: <b>{html.escape(country['name'])}</b>\n"
        "Отправьте новое название без флага.",
        cancel_flow_kb("admin_catalog"),
    )


@dp.message(AdminCatalogStates.waiting_country_rename)
async def admin_country_rename_name(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    data = await state.get_data()
    new_name = " ".join((message.text or "").strip().split())
    if len(new_name) < 2:
        await message.answer("Название страны слишком короткое.")
        return
    await state.update_data(rename_country_new_name=new_name)
    await state.set_state(AdminCatalogStates.waiting_country_rename_icon)
    current_icon = data.get("rename_country_old_icon") or "не задан"
    await message.answer(
        "<b>Premium-флаг</b>\n\n"
        f"Текущий ID: <code>{html.escape(current_icon)}</code>\n\n"
        "Отправьте новый premium emoji, HTML с <code>emoji-id</code>, сам ID.\n"
        "Чтобы оставить текущий флаг, отправьте <code>-</code>.",
        reply_markup=cancel_flow_kb("admin_catalog"),
    )


@dp.message(AdminCatalogStates.waiting_country_rename_icon)
async def admin_country_rename_finish(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    data = await state.get_data()
    country_id = int(data.get("rename_country_id") or 0)
    old_name = data.get("rename_country_old_name") or ""
    new_name = data.get("rename_country_new_name") or ""
    raw_text = (message.text or "").strip()
    keep_icon = raw_text == "-"
    icon_id = None if keep_icon else extract_custom_emoji_id(message)
    if not keep_icon and not icon_id:
        await message.answer("Не вижу premium emoji ID. Отправьте premium emoji, HTML с <code>emoji-id</code>, сам ID или <code>-</code>.")
        return
    try:
        ok = await rename_catalog_country(country_id, new_name, icon_id, keep_icon=keep_icon)
    except Exception as exc:
        await message.answer(f"Не удалось переименовать страну: {html.escape(str(exc))}")
        return
    await state.clear()
    if not ok:
        await message.answer("Кнопка страны не найдена.", reply_markup=admin_catalog_kb(await build_admin_country_rows()))
        return
    await log_purchase("admin_action", action=f"Переименована страна: {old_name} -> {new_name}", admin_id=message.from_user.id)
    await message.answer(
        f"Страна переименована: <b>{html.escape(old_name)}</b> → <b>{html.escape(new_name)}</b>",
        reply_markup=admin_catalog_kb(await build_admin_country_rows()),
    )


@dp.callback_query(F.data.startswith("admin_country_remove_ask:"))
async def admin_country_remove_ask(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    country_id = int(query.data.split(":", 1)[1])
    country = await get_catalog_country(country_id)
    if not country:
        await query.answer("Кнопка страны не найдена.", show_alert=True)
        return
    total = await count_products(country=country["name"])
    if total > 0:
        text = (
            "<b>Страну нельзя удалить</b>\n\n"
            f"{ICON_COUNTRY} <b>Страна:</b> {html.escape(country['name'])}\n"
            f"<b>В наличии:</b> {total}\n\n"
            "Сначала продайте, перенесите или снимите с продажи все аккаунты этой страны."
        )
        await safe_edit(query.message, text, admin_country_kb(country_id))
        return
    text = (
        "<b>Удалить страну из каталога?</b>\n\n"
        f"{ICON_COUNTRY} <b>Страна:</b> {html.escape(country['name'])}\n"
        f"<b>Товаров в наличии:</b> {total}\n\n"
        "Товары не удалятся, кнопка просто пропадет из каталога."
    )
    await safe_edit(query.message, text, admin_country_remove_confirm_kb(country_id))


@dp.callback_query(F.data.startswith("admin_country_remove:"))
async def admin_country_remove(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    country_id = int(query.data.split(":", 1)[1])
    country = await get_catalog_country(country_id)
    if country:
        total = await count_products(country=country["name"])
        if total > 0:
            await query.answer("Нельзя удалить страну, пока в ней есть аккаунты в наличии.", show_alert=True)
            await admin_country_view(query)
            return
    if await remove_catalog_country(country_id):
        await query.answer("Кнопка убрана из каталога.")
    else:
        await query.answer("Не удалось убрать кнопку.", show_alert=True)
    await safe_edit(query.message, "<b>Страны каталога</b>", admin_catalog_kb(await build_admin_country_rows()))


@dp.callback_query(F.data == "admin_proxy")
async def admin_proxy_menu(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    await safe_edit(query.message, build_proxy_text(), proxy_menu_kb(bool(load_global_proxy())))


@dp.callback_query(F.data == "admin_proxy_check")
async def admin_proxy_check(query: CallbackQuery):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id):
        await query.answer()
        return
    proxy = load_global_proxy()
    if not proxy:
        await query.answer("Сначала установите прокси.", show_alert=True)
        return
    await query.answer("Проверяю соединение с Telegram…")
    await safe_edit(query.message, "<b>Проверяю прокси через Telegram API…</b>")
    try:
        result = await check_proxy_connectivity(
            settings.api_id,
            settings.api_hash,
            proxy,
            device_model=settings.device_model,
            system_version=settings.system_version,
            app_version=settings.app_version,
            lang_code=settings.lang_code,
            system_lang_code=settings.system_lang_code,
        )
    except Exception as exc:
        await safe_edit(query.message, build_proxy_check_text(proxy, error=exc), proxy_menu_kb(True))
        return
    await safe_edit(query.message, build_proxy_check_text(proxy, result), proxy_menu_kb(True))


@dp.callback_query(F.data.startswith("admin_country_proxy:"))
async def admin_country_proxy_menu(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    try:
        country_id = int(query.data.rsplit(":", 1)[1])
    except ValueError:
        await query.answer("Страна не найдена.", show_alert=True)
        return
    country = await get_catalog_country(country_id)
    if not country:
        await query.answer("Страна не найдена.", show_alert=True)
        return
    proxy = await get_catalog_country_proxy(country_id)
    await safe_edit(
        query.message,
        build_country_proxy_text(country, proxy),
        country_proxy_menu_kb(country_id, bool(proxy)),
    )


@dp.callback_query(F.data.startswith("admin_country_proxy_check:"))
async def admin_country_proxy_check(query: CallbackQuery):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id):
        await query.answer()
        return
    try:
        country_id = int(query.data.rsplit(":", 1)[1])
    except ValueError:
        await query.answer("Страна не найдена.", show_alert=True)
        return
    country = await get_catalog_country(country_id)
    proxy = await get_catalog_country_proxy(country_id) if country else None
    if not country or not proxy:
        await query.answer("Прокси страны не задан.", show_alert=True)
        return
    await query.answer("Проверяю соединение с Telegram…")
    await safe_edit(query.message, "<b>Проверяю прокси страны через Telegram API…</b>")
    try:
        result = await check_proxy_connectivity(
            settings.api_id,
            settings.api_hash,
            proxy,
            device_model=settings.device_model,
            system_version=settings.system_version,
            app_version=settings.app_version,
            lang_code=settings.lang_code,
            system_lang_code=settings.system_lang_code,
        )
    except Exception as exc:
        await safe_edit(
            query.message,
            build_proxy_check_text(proxy, error=exc),
            country_proxy_menu_kb(country_id, True),
        )
        return
    await safe_edit(
        query.message,
        build_proxy_check_text(proxy, result),
        country_proxy_menu_kb(country_id, True),
    )


@dp.callback_query(F.data.startswith("admin_country_proxy_set:"))
async def admin_country_proxy_set(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    try:
        country_id = int(query.data.rsplit(":", 1)[1])
    except ValueError:
        await query.answer("Страна не найдена.", show_alert=True)
        return
    country = await get_catalog_country(country_id)
    if not country:
        await query.answer("Страна не найдена.", show_alert=True)
        return
    await state.update_data(country_proxy_country_id=country_id)
    await state.set_state(AdminProxyStates.waiting_proxy_input)
    await safe_edit(
        query.message,
        f"🌐 <b>Прокси страны: {html.escape(country['name'])}</b>\n\n"
        "Отправь прокси тем же форматом, что и общий:\n"
        "• <code>host:port</code>\n"
        "• <code>host:port:login:password</code>\n"
        "• <code>host:port:secret</code>\n"
        "• ссылка <code>t.me/proxy</code> или <code>tg://proxy</code>",
        cancel_flow_kb(f"admin_country_proxy:{country_id}"),
    )


@dp.callback_query(F.data.startswith("admin_country_proxy_clear:"))
async def admin_country_proxy_clear(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    try:
        country_id = int(query.data.rsplit(":", 1)[1])
    except ValueError:
        await query.answer("Страна не найдена.", show_alert=True)
        return
    country = await get_catalog_country(country_id)
    if not country:
        await query.answer("Страна не найдена.", show_alert=True)
        return
    await set_catalog_country_proxy(country_id, None)
    await log_purchase(
        "admin_action",
        action=f"Удалён прокси страны {country['name']}",
        admin_id=query.from_user.id,
    )
    await safe_edit(query.message, build_country_proxy_text(country, None), country_proxy_menu_kb(country_id, False))


@dp.callback_query(F.data == "admin_proxy_set")
async def admin_proxy_set(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    await state.set_state(AdminProxyStates.waiting_proxy_input)
    await safe_edit(
        query.message,
        "🌐 <b>Установка общего прокси</b>\n\n"
        "Отправь прокси одним сообщением. Поддерживаются:\n"
        "• <code>host:port</code>\n"
        "• <code>host:port:login:password</code>\n"
        "• <code>host:port:secret</code>\n"
        "• ссылка <code>t.me/proxy</code> или <code>tg://proxy</code>",
        cancel_flow_kb("admin_proxy"),
    )


@dp.callback_query(F.data == "admin_proxy_clear")
async def admin_proxy_clear(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    save_global_proxy(None)
    await log_purchase("admin_action", action="Удален общий прокси", admin_id=query.from_user.id)
    await safe_edit(query.message, build_proxy_text(), proxy_menu_kb(False))


@dp.message(AdminProxyStates.waiting_proxy_input)
async def admin_proxy_input(message: Message, state: FSMContext):
    data = await state.get_data()
    country_id = data.get("country_proxy_country_id")
    try:
        proxy_settings = parse_proxy_input(message.text or "")
    except Exception as exc:
        await message.answer(f"Не удалось распознать прокси: {html.escape(str(exc))}")
        return
    progress = await message.answer("Проверяю прокси...")
    try:
        proxy_check = await check_proxy_connectivity(
            settings.api_id,
            settings.api_hash,
            proxy_settings,
            device_model=settings.device_model,
            system_version=settings.system_version,
            app_version=settings.app_version,
            lang_code=settings.lang_code,
            system_lang_code=settings.system_lang_code,
        )
    except Exception as exc:
        await progress.edit_text(
            "Прокси не прошел проверку и не был сохранен.\n\n"
            f"<code>{html.escape(format_proxy_summary(proxy_settings))}</code>\n\n"
            f"Ошибка: <code>{html.escape(str(exc) or type(exc).__name__)}</code>"
        )
        return
    diagnostics = f"\nTelegram DC: <b>{proxy_check.get('nearest_dc') or '—'}</b>"
    if proxy_check.get("country"):
        diagnostics += f" · {html.escape(str(proxy_check['country']))}"
    diagnostics += f"\nЗадержка: <b>{proxy_check.get('latency_ms', 0)} мс</b>"
    await state.clear()
    if country_id:
        country = await get_catalog_country(int(country_id))
        if not country:
            await progress.edit_text("Страна уже удалена. Прокси не сохранён.", reply_markup=admin_home_kb())
            return
        await set_catalog_country_proxy(int(country_id), proxy_settings)
        await log_purchase(
            "admin_action",
            action=f"Обновлён прокси страны {country['name']}",
            admin_id=message.from_user.id,
        )
        await progress.edit_text(
            "Прокси страны сохранён и прошёл проверку Telegram.\n\n"
            + f"<code>{html.escape(format_proxy_summary(proxy_settings))}</code>"
            + diagnostics,
            reply_markup=country_proxy_menu_kb(int(country_id), True),
        )
        return
    save_global_proxy(proxy_settings)
    await log_purchase("admin_action", action="Обновлен общий прокси", admin_id=message.from_user.id)
    await progress.edit_text(
        "Прокси сохранён и прошёл проверку Telegram.\n\n"
        + f"<code>{html.escape(format_proxy_summary(proxy_settings))}</code>"
        + diagnostics,
        reply_markup=admin_home_kb(),
    )


@dp.callback_query(F.data == "admin_stock")
@dp.callback_query(F.data == "admin_stock_catalog")
async def admin_stock_catalog(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    
    # Показываем только доступные страны (с available товарами)
    countries = await get_available_countries()
    
    rows = []
    for country_row in countries:
        country = country_row["country"]
        count = country_row["count"]
        rows.append([InlineKeyboardButton(text=f"{country} ({count})", callback_data=f"admin_stock_country:{country}")])
    
    if not rows:
        rows = [[InlineKeyboardButton(text="Нет товаров в наличии", callback_data="noop")]]
    
    text = "<b>Товары по странам</b>\n\nВыберите страну:"
    await safe_edit(query.message, text, admin_countries_available_kb(rows))


@dp.callback_query(F.data.startswith("admin_stock_country_id:"))
async def admin_stock_country_by_id(query: CallbackQuery):
    if not is_admin(query.from_user.id):
        await query.answer()
        return
    try:
        _, country_id, page = query.data.split(":", 2)
        country = await get_catalog_country(int(country_id))
        page = max(0, int(page))
    except (ValueError, IndexError):
        country = None
    if not country:
        await query.answer("Страна не найдена.", show_alert=True)
        return
    await admin_stock_country(query.model_copy(update={"data": f"admin_stock_country:{country['name']}:{page}"}))


@dp.callback_query(F.data.startswith("admin_stock_country:"))
async def admin_stock_country(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    
    parts = query.data.split(":")
    country = parts[1]
    page = int(parts[2]) if len(parts) > 2 else 0

    catalog_countries = await list_catalog_countries()
    catalog_country = next((item for item in catalog_countries if item["name"] == country), None)
    if catalog_country:
        country_id = int(catalog_country["country_id"])
        groups = await list_product_departments(country=country, limit=100000, available_only=True)
        total_pages = max(1, -(-len(groups) // PAGE_SIZE))
        page = min(max(0, page), total_pages - 1)
        rows = [[InlineKeyboardButton(
            text=f"{group['title']} • {fmt_money(float(group['price']))} ({group['stock_count']})",
            callback_data=f"admin_product_group:{group['sample_product_id']}:{country_id}:0:s{page}",
        )] for group in groups[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]]
        if not rows:
            rows = [[InlineKeyboardButton(text="Нет товаров", callback_data="noop")]]
        total = await count_products(country=country, status="available")
        await safe_edit(query.message, f"<b>{html.escape(country)}</b>\n\nВ наличии: <b>{total}</b>\nВыберите отдел:",
                        admin_products_by_country_kb(rows, country=country, page=page, total_pages=total_pages))
        return
    
    offset = page * PAGE_SIZE
    products = await list_products(country=country, offset=offset, limit=PAGE_SIZE, status="available")
    total = await count_products(country=country, status="available")
    total_pages = -(-total // PAGE_SIZE) if total > 0 else 1
    
    rows = []
    for product in products:
        rows.append([InlineKeyboardButton(
            text=f"{product['title']} • {product['phone'] or '—'} • {fmt_money(float(product['price']))}",
            callback_data=f"admin_stock_product:{product['product_id']}:country:{country}:{page}"
        )])
    
    if not rows:
        rows = [[InlineKeyboardButton(text="Нет товаров", callback_data="noop")]]
    
    text = f"<b>{country}</b>\n\nТовары в наличии: <b>{total}</b>"
    await safe_edit(query.message, text, admin_products_by_country_kb(rows, country=country, page=page, total_pages=total_pages))


@dp.callback_query(F.data == "admin_stock_sold_list")
@dp.callback_query(F.data.startswith("admin_stock_sold_list:"))
async def admin_stock_sold_list(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return

    page = 0
    if ":" in query.data:
        try:
            page = max(0, int(query.data.split(":", 1)[1]))
        except ValueError:
            page = 0

    total = await count_products(status="sold")
    total_pages = -(-total // ADMIN_SOLD_PAGE_SIZE) if total > 0 else 1
    page = min(page, total_pages - 1)
    offset = page * ADMIN_SOLD_PAGE_SIZE
    products = await list_products(status="sold", limit=ADMIN_SOLD_PAGE_SIZE, offset=offset)
    rows = []
    for p in products:
        title = p["title"] or f"Товар #{p['product_id']}"
        phone = p["phone"] or "—"
        rows.append([InlineKeyboardButton(
            text=f"#{p['product_id']} {title} • {phone}",
            callback_data=f"admin_stock_product:{p['product_id']}:sold:{page}",
        )])

    if not rows:
        rows = [[InlineKeyboardButton(text="Нет проданных товаров", callback_data="noop")]]

    text = (
        "<b>История продаж</b>\n\n"
        f"Продано аkkаунтов: <b>{total}</b>\n"
        f"На странице: <b>{len(products)}</b>"
    )
    await safe_edit(
        query.message,
        text,
        admin_sold_history_kb(product_rows=rows, page=page, total_pages=total_pages),
    )


@dp.callback_query(F.data.startswith("admin_edit_product:"))
async def admin_edit_product_choice(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id): return
    product_id = int(query.data.split(":")[1])
    await state.update_data(edit_product_id=product_id)
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Название", callback_data="edit_field:title")],
        [InlineKeyboardButton(text="Цена", callback_data="edit_field:price")],
        [InlineKeyboardButton(text="Описание", callback_data="edit_field:description")],
        [InlineKeyboardButton(text="Доп. к0d/заметка", callback_data="edit_field:extra_code")],
        [InlineKeyboardButton(text="Отменить", callback_data=f"admin_stock_product:{product_id}", icon_custom_emoji_id=BTN_ICON_CANCEL)]
    ])
    await safe_edit(query.message, "<b>Что редактируем?</b>", kb)


@dp.callback_query(F.data.startswith("edit_field:"))
async def admin_edit_field_start(query: CallbackQuery, state: FSMContext):
    field = query.data.split(":")[1]
    await state.update_data(edit_field=field)
    await state.set_state(AdminEditProductStates.waiting_new_value)
    
    prompts = {
        "title": "Введите новое название:",
        "price": "Введите новую цену:",
        "description": "Отправьте новое описание с форматированием и премиум-эмодзи (или - для удаления):",
        "extra_code": "Введите новую заметку/к0d (или - для удаления):"
    }
    await safe_edit(query.message, prompts[field], cancel_flow_kb("admin_home"))


@dp.message(AdminEditProductStates.waiting_new_value)
async def admin_edit_field_finish(message: Message, state: FSMContext):
    data = await state.get_data()
    product_id = data["edit_product_id"]
    field = data["edit_field"]
    val = message_text_with_custom_emoji(message).strip()
    
    update_data = {}
    if field == "price":
        f_val = parse_float(val)
        if f_val is None:
            await message.answer("Введите число.")
            return
        update_data["price"] = f_val
    elif field == "description":
        update_data[field] = description_from_message(message)
    else:
        update_data[field] = "" if val == "-" else val

    await update_product_info(product_id, **update_data)
    await state.clear()
    product = await get_product(product_id)
    await message.answer("Данные обновлены.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="К товару", callback_data=f"admin_stock_product:{product_id}")]]))


@dp.callback_query(F.data.startswith("admin_download_session:"))
async def admin_download_session(query: CallbackQuery):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id): return
    product_id = int(query.data.split(":")[1])
    product = await get_product(product_id)
    
    session_file = product_session_file(product) if product else None
    if not session_file:
        await query.answer("Файл .session не найден.", show_alert=True)
        return

    await query.answer("Готовлю session+json...")
    with tempfile.TemporaryDirectory(prefix=f"admin_session_json_{product_id}_") as tmp:
        try:
            archive_path = await build_session_json_archive(product, Path(tmp))
        except Exception as exc:
            logger.exception("Could not build admin session+json for product #%s", product_id)
            await query.message.answer(
                f"{ICON_BLOCK} <b>Не удалось подготовить session+json</b>\n\n"
                f"<code>{html.escape(str(exc) or type(exc).__name__)}</code>"
            )
            return
        await query.message.answer_document(
            FSInputFile(archive_path, filename=archive_path.name),
            caption=(
                f"session+json ZIP для аккаунта "
                f"<code>{html.escape(product['phone'] or str(product_id))}</code>"
            ),
        )


@dp.callback_query(F.data.startswith("admin_download_tdata:"))
async def admin_download_tdata(query: CallbackQuery):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id):
        return
    try:
        product_id = int(query.data.split(":", 1)[1])
    except ValueError:
        await query.answer("Некорректный товар.", show_alert=True)
        return
    product = await get_product(product_id)
    session_file = product_session_file(product) if product else None
    if not session_file:
        await query.answer("Файл .session не найден.", show_alert=True)
        return

    await query.answer("Готовлю tdata...")
    progress = await query.message.answer(f"{ICON_FOLDER} <b>Готовлю tdata</b>\n\nТовар: <code>{html.escape(product['title'])}</code>")
    with tempfile.TemporaryDirectory(prefix=f"admin_tdata_{product_id}_") as tmp:
        try:
            archive_path = await build_tdata_archive(product, Path(tmp))
        except Exception as exc:
            logger.exception("Could not build admin tdata for product #%s", product_id)
            await progress.edit_text(f"{ICON_BLOCK} <b>Не удалось подготовить tdata</b>\n\n<code>{html.escape(str(exc) or type(exc).__name__)}</code>")
            return
        await progress.delete()
        await query.message.answer_document(
            FSInputFile(archive_path, filename=archive_path.name),
            caption=f"tdata для аккаунта <code>{html.escape(product['phone'] or str(product_id))}</code>",
        )


@dp.callback_query(F.data.startswith("admin_stock_product:"))
async def admin_stock_product_detail(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return

    parts = query.data.split(":")
    try:
        product_id = int(parts[1])
    except (IndexError, ValueError):
        await query.answer("Товар не найден.", show_alert=True)
        return

    back_callback = "admin_stock_catalog"
    if len(parts) >= 4 and parts[2] == "sold":
        try:
            sold_page = max(0, int(parts[3]))
        except ValueError:
            sold_page = 0
        back_callback = f"admin_stock_sold_list:{sold_page}"
    elif len(parts) >= 3 and parts[2] == "search":
        back_callback = "admin_product_search"
    elif len(parts) >= 5 and parts[2] == "country":
        country = parts[3]
        try:
            country_page = max(0, int(parts[4]))
        except ValueError:
            country_page = 0
        back_callback = f"admin_stock_country:{country}:{country_page}"
    elif len(parts) >= 6 and parts[2] == "group":
        try:
            sample_product_id = int(parts[3])
            country_id = int(parts[4])
            group_page = max(0, int(parts[5]))
            back_callback = f"admin_product_group:{sample_product_id}:{country_id}:{group_page}"
            if len(parts) > 6 and parts[6].startswith("s") and parts[6][1:].isdigit():
                back_callback += f":{parts[6]}"
        except ValueError:
            back_callback = "admin_stock_catalog"

    product = await get_product(product_id)

    if not product:
        await query.answer("Товар не найден.", show_alert=True)
        return

    if back_callback == "admin_stock_catalog":
        back_callback = f"admin_stock_country:{product['country']}:0"

    has_session = has_server_session(product)
    can_fetch_code = has_session and product["status"] in {"waiting_code", "verifying", "sold"}
    await safe_edit(
        query.message,
        product_admin_text(product),
        admin_product_detail_kb(
            product_id,
            back_callback=back_callback,
            can_terminate_sessions=has_session,
            can_fetch_code=can_fetch_code,
            can_delete_permanently=True,
        ),
    )


@dp.callback_query(F.data.startswith("admin_get_code:"))
async def admin_get_code(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer("Получаю к0d...")
    if not is_admin(query.from_user.id):
        return
    product_id = int(query.data.split(":", 1)[1])
    product = await get_product(product_id)
    if not product:
        await query.answer("Товар не найден.", show_alert=True)
        return
    if not product["session_path"]:
        await query.answer("У товара нет серверной сессии.", show_alert=True)
        return

    await safe_edit(
        query.message,
        "<b>Получаю секретное число</b>\n\n"
        f"{ICON_PURCHASE_TAG} <b>Товар:</b> {html.escape(product['title'])}\n"
        f"<b>Телефон:</b> <code>{html.escape(product['phone'] or '—')}</code>\n\n"
        "Получаю секретное слово",
    )
    try:
        code = await session_manager.fetch_code_from_telegram(product_id)
        await update_code_fetched_at(product_id)
    except Exception as exc:
        logger.exception("Admin code fetch failed for product #%s", product_id)
        await safe_edit(
            query.message,
            f"{ICON_BLOCK} <b>Не удалось получить к0d</b>\n\n"
            f"{ICON_PURCHASE_TAG} <b>Товар:</b> {html.escape(product['title'])}\n"
            f"<b>Телефон:</b> <code>{html.escape(product['phone'] or '—')}</code>\n\n"
            f"<b>Ошибка:</b> {html.escape(str(exc))}",
            admin_product_detail_kb(
                product_id,
                back_callback=f"admin_stock_product:{product_id}",
                can_terminate_sessions=has_server_session(product),
                can_fetch_code=has_server_session(product),
            ),
        )
        return

    twofa_text = (
        f"\n<b>Облачный пароль:</b> <code>{html.escape(product['twofa_password'])}</code>"
        if product["twofa_password"]
        else ""
    )
    await log_purchase("admin_action", action=f"Админ получил к0D товара #{product_id}", admin_id=query.from_user.id)
    await safe_edit(
        query.message,
        f"{ICON_CHECK} <b>К0D получен</b>\n\n"
        f"{ICON_PURCHASE_TAG} <b>Товар:</b> {html.escape(product['title'])}\n"
        f"<b>Телефон:</b> <code>{html.escape(product['phone'] or '—')}</code>\n"
        f"<b>К0D:</b> <code>{html.escape(str(code))}</code>{twofa_text}",
        admin_product_detail_kb(
            product_id,
            back_callback=f"admin_stock_product:{product_id}",
            can_terminate_sessions=has_server_session(product),
            can_fetch_code=has_server_session(product),
        ),
    )


@dp.callback_query(F.data.startswith("admin_terminate_sessions_ask:"))
async def admin_terminate_sessions_ask(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    product_id = int(query.data.split(":", 1)[1])
    product = await get_product(product_id)
    if not product:
        await query.answer("Товар не найден.", show_alert=True)
        return
    if not has_server_session(product):
        await query.answer("У товара нет серверной сессии.", show_alert=True)
        return
    text = (
        "<b>Завершить с3ccuu?</b>\n\n"
        f"{ICON_PURCHASE_TAG} <b>Товар:</b> {html.escape(product['title'])}\n"
        f"<b>Телефон:</b> <code>{html.escape(product['phone'] or '—')}</code>\n\n"
        "Бот завершит все активные с3ccuu аккаунта, кроме своей серверной с3ccuu.\n\n"
        f"{ICON_NOTICE} Это действие нельзя отменить."
    )
    await safe_edit(query.message, text, admin_terminate_sessions_step1_kb(product_id))


@dp.callback_query(F.data.startswith("admin_terminate_sessions_step2:"))
async def admin_terminate_sessions_step2(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    product_id = int(query.data.split(":", 1)[1])
    product = await get_product(product_id)
    if not product:
        await query.answer("Товар не найден.", show_alert=True)
        return
    text = (
        "<b>Финальное подтверждение</b>\n\n"
        f"Вы точно хотите завершить все чужие сессии у товара <code>#{product_id}</code>?\n\n"
        f"{ICON_NOTICE} Бот сохранит свою сессию и не будет удалять её автоочисткой."
    )
    await safe_edit(query.message, text, admin_terminate_sessions_step2_kb(product_id))


@dp.callback_query(F.data.startswith("admin_terminate_sessions_confirm:"))
async def admin_terminate_sessions_confirm(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer("Завершаю сессии...")
    if not is_admin(query.from_user.id):
        return
    product_id = int(query.data.split(":", 1)[1])
    product = await get_product(product_id)
    if not product:
        await query.answer("Товар не найден.", show_alert=True)
        return
    if not has_server_session(product):
        await query.answer("У товара нет серверной сессии.", show_alert=True)
        return

    await safe_edit(
        query.message,
        "<b>Завершение с3cсий</b>\n\n"
        "Подключаюсь к серверной сессии и закрываю остальные авторизации...",
    )
    result = await session_manager.terminate_other_sessions(product_id)
    if not result.get("ok"):
        await safe_edit(
            query.message,
            f"{ICON_BLOCK} <b>Не удалось завершить сессии</b>\n\n"
            f"<code>{html.escape(str(result.get('error') or 'Unknown error'))}</code>",
            admin_product_detail_kb(
                product_id,
                back_callback=f"admin_stock_product:{product_id}",
                can_terminate_sessions=has_server_session(product),
                can_fetch_code=has_server_session(product),
            ),
        )
        return

    await mark_product_session_cleanup_disabled(product_id)
    terminated_marked = await mark_purchase_shop_session_terminated(product_id)
    await log_purchase(
        "admin_action",
        action=(
            f"Завершены все сторонние сессии товара #{product_id} | "
            f"закрыто: {result.get('terminated', 0)}, ошибок: {result.get('failed', 0)}"
        ),
        admin_id=query.from_user.id,
    )
    product = await get_product(product_id)
    text = (
        f"{ICON_SUCCESS} <b>Сессии завершены</b>\n\n"
        f"<b>Всего с3ссuй:</b> {result.get('total', 0)}\n"
        f"<b>Серверная с3ссuя:</b> сохранена\n"
        f"<b>Завершено:</b> {result.get('terminated', 0)}\n"
        f"<b>Ошибок:</b> {result.get('failed', 0)}\n\n"
        "Авто-выход и удаление серверной с3ссuu для этого товара отключены.\n"
        + ("Выдача покупателю заблокирована.\n\n" if terminated_marked else "Покупатель ещё не получал код/session/tdata, блокировка покупки не поставлена.\n\n")
        + f"{product_admin_text(product)}"
    )
    await safe_edit(
        query.message,
        text,
        admin_product_detail_kb(
            product_id,
            back_callback=f"admin_stock_product:{product_id}",
            can_terminate_sessions=has_server_session(product),
            can_fetch_code=has_server_session(product) and product["status"] in {"waiting_code", "verifying", "sold"},
        ),
    )


@dp.callback_query(F.data.startswith("admin_clean_chats_ask:"))
async def admin_clean_chats_ask(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    product_id = int(query.data.split(":", 1)[1])
    product = await get_product(product_id)
    if not product:
        await query.answer("Товар не найден.", show_alert=True)
        return
    if not has_server_session(product):
        await query.answer("У товара нет серверной сессии.", show_alert=True)
        return

    text = (
        "<b>Очистить чаты аккаунта?</b>\n\n"
        f"{ICON_PURCHASE_TAG} <b>Товар:</b> {html.escape(product['title'])}\n"
        f"<b>ID:</b> <code>#{product_id}</code>\n"
        f"<b>Телефон:</b> <code>{html.escape(product['phone'] or '—')}</code>\n\n"
        "Бот аккуратно удалит диалоги из списка чатов через серверную сессию.\n"
        "За один запуск: до <b>40</b> диалогов, с паузой между действиями.\n\n"
        f"{ICON_NOTICE} Если чатов много, чистите пачками. Для 2400+ чатов это долго, "
        "зато намного спокойнее для аккаунта."
    )
    await safe_edit(query.message, text, admin_clean_chats_step1_kb(product_id))


@dp.callback_query(F.data.startswith("admin_clean_chats_step2:"))
async def admin_clean_chats_step2(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    product_id = int(query.data.split(":", 1)[1])
    product = await get_product(product_id)
    if not product:
        await query.answer("Товар не найден.", show_alert=True)
        return

    text = (
        "<b>Финальное подтверждение</b>\n\n"
        f"Очистить чаты у товара <code>#{product_id}</code>?\n\n"
        "Действие необратимое. Я не буду удалять служебный чат Telegram и остановлюсь при сильном FloodWait."
    )
    await safe_edit(query.message, text, admin_clean_chats_step2_kb(product_id))


@dp.callback_query(F.data.startswith("admin_clean_chats_confirm:"))
async def admin_clean_chats_confirm(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer("Очищаю чаты...")
    if not is_admin(query.from_user.id):
        return
    product_id = int(query.data.split(":", 1)[1])
    product = await get_product(product_id)
    if not product:
        await query.answer("Товар не найден.", show_alert=True)
        return
    if not has_server_session(product):
        await query.answer("У товара нет серверной сессии.", show_alert=True)
        return

    await safe_edit(
        query.message,
        "<b>Очистка чатов</b>\n\n"
        "Подключаюсь к серверной сессии и удаляю диалоги с паузами. Это может занять пару минут...",
    )
    result = await session_manager.clean_product_dialogs(product_id)
    if not result.get("ok"):
        await safe_edit(
            query.message,
            f"{ICON_BLOCK} <b>Не удалось очистить чаты</b>\n\n"
            f"<code>{html.escape(str(result.get('error') or 'Unknown error'))}</code>",
            admin_product_detail_kb(
                product_id,
                back_callback=f"admin_stock_product:{product_id}",
                can_terminate_sessions=has_server_session(product),
                can_fetch_code=has_server_session(product) and product["status"] in {"waiting_code", "verifying", "sold"},
            ),
        )
        return

    await log_purchase(
        "admin_action",
        action=(
            f"Очищены чаты товара #{product_id} | "
            f"просмотрено: {result.get('scanned', 0)}, удалено: {result.get('deleted', 0)}, "
            f"пропущено: {result.get('skipped', 0)}, ошибок: {result.get('failed', 0)}, "
            f"FloodWait: {result.get('flood_wait', 0)}"
        ),
        admin_id=query.from_user.id,
    )
    product = await get_product(product_id)
    text = (
        f"{ICON_SUCCESS} <b>Очистка завершена</b>\n\n"
        f"<b>Просмотрено:</b> {result.get('scanned', 0)}\n"
        f"<b>Удалено:</b> {result.get('deleted', 0)}\n"
        f"<b>Пропущено:</b> {result.get('skipped', 0)}\n"
        f"<b>Ошибок:</b> {result.get('failed', 0)}\n"
        f"<b>FloodWait:</b> {result.get('flood_wait', 0)} сек.\n\n"
        "Если чаты ещё остались, можно запустить следующую пачку. "
        "При большом количестве чатов лучше делать паузы между пачками.\n\n"
        + f"{product_admin_text(product)}"
    )
    await safe_edit(
        query.message,
        text,
        admin_clean_chats_result_kb(product_id),
    )


@dp.callback_query(F.data == "admin_stuck_products")
async def admin_stuck_products(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id): return
    products = await get_stuck_products()
    rows = [[InlineKeyboardButton(text=f"{p['phone'] or '—'} • {p['title']}", callback_data=f"admin_stuck_detail:{p['product_id']}")] for p in products]
    if not rows: rows = [[InlineKeyboardButton(text="Снятых с продажи товаров нет", callback_data="noop")]]
    await safe_edit(query.message, f"<b>Снятые с продажи</b>\n\nАккаунтов: <b>{len(products)}</b>", InlineKeyboardMarkup(inline_keyboard=rows + [[InlineKeyboardButton(text="Очистить склад с сервера", callback_data="admin_removed_clean_ask", style="danger")], [InlineKeyboardButton(text="Назад", callback_data="admin_home", icon_custom_emoji_id=BTN_ICON_BACK)]]))


@dp.callback_query(F.data.startswith("admin_stuck_detail:"))
async def admin_stuck_detail(query: CallbackQuery):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id): return
    product_id = int(query.data.split(":", 1)[1])
    product = await get_product(product_id)
    if not product or product["status"] != "removed":
        await query.answer("Товар не найден.", show_alert=True); return
    await query.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Вернуть в каталог", callback_data=f"admin_restore_start:{product_id}")],
        [InlineKeyboardButton(text="Назад", callback_data="admin_stuck_products", icon_custom_emoji_id=BTN_ICON_BACK)],
    ])
    await safe_edit(query.message, product_admin_text(product), kb)


@dp.callback_query(F.data.startswith("admin_restore_start:"))
async def admin_restore_start(query: CallbackQuery):
    if not is_admin(query.from_user.id): return
    product_id = int(query.data.split(":",1)[1])
    rows = [[InlineKeyboardButton(text=c['name'], callback_data=f"admin_restore_country:{product_id}:{c['country_id']}")] for c in await list_catalog_countries()]
    await query.answer()
    await safe_edit(query.message, "<b>Вернуть в каталог</b>\n\nВыберите страну:", InlineKeyboardMarkup(inline_keyboard=rows + [[InlineKeyboardButton(text="Назад", callback_data=f"admin_stuck_detail:{product_id}")]]))


@dp.callback_query(F.data.startswith("admin_restore_country:"))
async def admin_restore_country(query: CallbackQuery):
    if not is_admin(query.from_user.id): return
    _, product_raw, country_raw = query.data.split(":",2)
    product_id, country_id = int(product_raw), int(country_raw)
    country = await get_catalog_country(country_id)
    groups = await list_product_departments(country=country['name'], limit=100)
    rows = [[InlineKeyboardButton(text=f"{g['title']} • {fmt_money(float(g['price']))}", callback_data=f"admin_restore_department:{product_id}:{g['sample_product_id']}")] for g in groups]
    await query.answer()
    await safe_edit(query.message, f"<b>Страна:</b> {html.escape(country['name'])}\n\nВыберите отдел:", InlineKeyboardMarkup(inline_keyboard=rows + [[InlineKeyboardButton(text="Назад", callback_data=f"admin_restore_start:{product_id}")]]))


@dp.callback_query(F.data.startswith("admin_restore_department:"))
async def admin_restore_department(query: CallbackQuery):
    if not is_admin(query.from_user.id): return
    _, product_raw, sample_raw = query.data.split(":",2)
    product_id, sample_id = int(product_raw), int(sample_raw)
    group = await get_product_department(sample_id)
    product = await get_product(product_id)
    if not group or not product or product['status'] != 'removed':
        await query.answer("Товар или отдел не найден.", show_alert=True); return
    await update_product_info(product_id, country=group['country'], title=group['title'], price=float(group['price']), description=group['description'], extra_code=group['extra_code'], sold_to=None, sold_at=None, sold_price=None, purchase_started_at=None)
    await update_product_status(product_id, 'available')
    await query.answer("Товар возвращён в каталог.")
    await safe_edit(query.message, f"{ICON_SUCCESS} <b>Товар возвращён</b>\n\n{html.escape(group['country'])} • {html.escape(group['title'])}", InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="К снятым товарам", callback_data="admin_stuck_products")]]))

@dp.callback_query(F.data == "admin_removed_clean_ask")
async def admin_removed_clean_ask(query: CallbackQuery):
    if not is_admin(query.from_user.id): return
    products = await get_stuck_products()
    await query.answer()
    await safe_edit(query.message, f"<b>Очистить снятые товары?</b>\n\nБудут безвозвратно удалены {len(products)} аккаунтов и их session-файлы с сервера.", InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Удалить навсегда", callback_data="admin_removed_clean_confirm", style="danger")], [InlineKeyboardButton(text="Назад", callback_data="admin_stuck_products")]]))


@dp.callback_query(F.data == "admin_removed_clean_confirm")
async def admin_removed_clean_confirm(query: CallbackQuery):
    if not is_admin(query.from_user.id): return
    products = await get_stuck_products()
    files = 0
    for row in products:
        product = await get_product(int(row["product_id"]))
        if not product: continue
        path = str(product["session_path"] or "")
        if path and path != "pending":
            candidates = related_session_files(path)
            before = sum(1 for item in candidates if item.exists())
            await session_manager.logout_and_delete_product_session(int(product["product_id"]))
            files += before - sum(1 for item in candidates if item.exists())
        await delete_product_permanently(int(product["product_id"]))
    await query.answer("Склад очищен.")
    await safe_edit(query.message, f"{ICON_SUCCESS} <b>Склад очищен</b>\n\nУдалено аккаунтов: {len(products)}\nУдалено session-файлов: {files}", InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="К снятым товарам", callback_data="admin_stuck_products")]]))

@dp.callback_query(F.data.startswith("admin_stuck_return_ask:"))
async def admin_stuck_return_ask(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    product_id = int(query.data.split(":", 1)[1])
    product = await get_product(product_id)
    if not product:
        await query.answer("Товар не найден.", show_alert=True)
        return
    refund_amount = float(product["sold_price"] or product["price"] or 0)
    text = (
        f"{ICON_NOTICE} <b>Вернуть товар в каталог?</b>\n\n"
        f"<b>ID:</b> <code>{product_id}</code>\n"
        f"<b>Товар:</b> {html.escape(product['title'])}\n"
        f"<b>Покупатель:</b> <code>{product['sold_to'] or '—'}</code>\n"
        f"<b>Возврат:</b> {fmt_money(refund_amount)}\n\n"
        "Покупателю вернутся средства, товар снова появится в каталоге."
    )
    await safe_edit(query.message, text, InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Да, вернуть", callback_data=f"admin_stuck_return:{product_id}", icon_custom_emoji_id=BTN_ICON_CHECK)],
        [InlineKeyboardButton(text="Нет", callback_data=f"admin_stuck_detail:{product_id}", icon_custom_emoji_id=BTN_ICON_BACK)],
    ]))


@dp.callback_query(F.data.startswith("admin_stuck_remove_ask:"))
async def admin_stuck_remove_ask(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    product_id = int(query.data.split(":", 1)[1])
    product = await get_product(product_id)
    if not product:
        await query.answer("Товар не найден.", show_alert=True)
        return
    text = (
        f"{ICON_BLOCK} <b>Удалить без возврата?</b>\n\n"
        f"<b>ID:</b> <code>{product_id}</code>\n"
        f"<b>Товар:</b> {html.escape(product['title'])}\n"
        f"<b>Покупатель:</b> <code>{product['sold_to'] or '—'}</code>\n\n"
        "Средства покупателю не вернутся. Действие нужно только если выдача уже решена вручную."
    )
    await safe_edit(query.message, text, InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Да, удалить", callback_data=f"admin_stuck_remove:{product_id}", icon_custom_emoji_id=BTN_ICON_CANCEL)],
        [InlineKeyboardButton(text="Нет", callback_data=f"admin_stuck_detail:{product_id}", icon_custom_emoji_id=BTN_ICON_BACK)],
    ]))

@dp.callback_query(F.data.startswith("admin_stuck_return:"))
async def admin_stuck_return(query: CallbackQuery):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id):
        return
    product_id = int(query.data.split(":", 1)[1])
    product = await get_product(product_id)
    buyer_id = int(product["sold_to"]) if product and product["sold_to"] else None
    refund_amount = float((product["sold_price"] or product["price"] or 0)) if product else 0
    if await return_product_to_catalog(product_id):
        await log_purchase("admin_action", action=f"Застрявший товар #{product_id} возвращен в каталог с возвратом средств", admin_id=query.from_user.id)
        if buyer_id and refund_amount > 0:
            try:
                await bot.send_message(
                    buyer_id,
                    f"{ICON_NOTICE} <b>Покупка отменена</b>\n\n"
                    f"{ICON_PURCHASE_TAG} <b>Товар:</b> {html.escape(product['title'])}\n"
                    f"{ICON_COIN} <b>Возврат:</b> {fmt_money(refund_amount)}\n\n"
                    "Товар вернулся в каталог, средства возвращены на баланс.",
                    reply_markup=support_kb(),
                )
            except Exception:
                logger.exception("Could not notify user %s about admin refund for product #%s", buyer_id, product_id)
        await query.answer("Товар вернулся в каталог, деньги возвращены.")
    else:
        await query.answer("Не удалось вернуть товар.", show_alert=True)
    await admin_stuck_products(query)


@dp.callback_query(F.data.startswith("admin_stuck_remove:"))
async def admin_stuck_remove(query: CallbackQuery):
    await ensure_known_user(query)
    if not is_admin(query.from_user.id):
        return
    product_id = int(query.data.split(":", 1)[1])
    if await force_remove_product(product_id):
        await log_purchase("admin_action", action=f"Застрявший товар #{product_id} удален без возврата средств", admin_id=query.from_user.id)
        await query.answer("Товар удален без возврата средств.")
    else:
        await query.answer("Не удалось удалить товар.", show_alert=True)
    await admin_stuck_products(query)


@dp.callback_query(F.data.startswith("admin_hard_delete_ask:"))
async def admin_hard_delete_ask(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    try:
        product_id = int(query.data.rsplit(":", 1)[1])
    except ValueError:
        await query.answer("Некорректный товар.", show_alert=True)
        return
    product = await get_product(product_id)
    if not product:
        await query.answer("Товар не найден.", show_alert=True)
        return
    await safe_edit(
        query.message,
        f"{ICON_BLOCK} <b>Полное удаление товара</b>\n\n"
        f"<b>ID:</b> <code>{product_id}</code>\n"
        f"<b>Товар:</b> {html.escape(product['title'])}\n"
        f"<b>Телефон:</b> <code>{html.escape(product['phone'] or '—')}</code>\n"
        f"<b>Статус:</b> <code>{html.escape(product['status'])}</code>\n\n"
        "Будут удалены запись товара, его история покупок, нахождение в корзинах "
        "и локальные session-файлы на сервере.\n\n"
        "<b>Возврат средств не выполняется.</b>",
        admin_hard_delete_step1_kb(product_id),
    )


@dp.callback_query(F.data.startswith("admin_hard_delete_step2:"))
async def admin_hard_delete_step2(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    try:
        product_id = int(query.data.rsplit(":", 1)[1])
    except ValueError:
        await query.answer("Некорректный товар.", show_alert=True)
        return
    product = await get_product(product_id)
    if not product:
        await query.answer("Товар уже удалён.", show_alert=True)
        return
    await safe_edit(
        query.message,
        f"{ICON_BLOCK} <b>Подтвердите удаление навсегда</b>\n\n"
        f"Товар <b>#{product_id}</b>\n"
        f"Телефон: <code>{html.escape(product['phone'] or '—')}</code>\n\n"
        "После подтверждения восстановить товар через бота будет невозможно.",
        admin_hard_delete_step2_kb(product_id),
    )


@dp.callback_query(F.data.startswith("admin_hard_delete_confirm:"))
async def admin_hard_delete_confirm(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer("Удаляю товар...")
    if not is_admin(query.from_user.id):
        return
    try:
        product_id = int(query.data.rsplit(":", 1)[1])
    except ValueError:
        await query.answer("Некорректный товар.", show_alert=True)
        return

    product_row = await get_product(product_id)
    if not product_row:
        await query.answer("Товар уже удалён.", show_alert=True)
        await safe_edit(query.message, "<b>Товар не найден</b>", admin_home_kb())
        return

    session_path = str(product_row["session_path"] or "")
    removed_session_files = 0
    logged_out = False
    if session_path and session_path != "pending":
        candidates = related_session_files(session_path)
        existing_before = sum(1 for path in candidates if path.exists())
        logout_result = await session_manager.logout_and_delete_product_session(product_id)
        logged_out = bool(logout_result.get("logged_out"))
        existing_after = sum(1 for path in candidates if path.exists())
        removed_session_files = existing_before - existing_after

    product = await delete_product_permanently(product_id)
    if not product:
        await query.answer("Товар уже удалён.", show_alert=True)
        await safe_edit(query.message, "<b>Товар не найден</b>", admin_home_kb())
        return

    await log_purchase(
        "admin_action",
        action=(
            f"Товар #{product_id} полностью удалён из БД и сервера | "
            f"{product.get('phone') or '—'} | logout: {'yes' if logged_out else 'no'} | файлов: {removed_session_files}"
        ),
        admin_id=query.from_user.id,
    )
    await safe_edit(
        query.message,
        f"{ICON_SUCCESS} <b>Товар удалён полностью</b>\n\n"
        f"<b>ID:</b> <code>{product_id}</code>\n"
        f"<b>Телефон:</b> <code>{html.escape(product.get('phone') or '—')}</code>\n"
        f"<b>Выход из аккаунта:</b> {'да' if logged_out else 'нет'}\n"
        f"<b>Удалено session-файлов:</b> {removed_session_files}",
        InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="Новый поиск", callback_data="admin_product_search")],
                [InlineKeyboardButton(text="В админку", callback_data="admin_home", icon_custom_emoji_id=BTN_ICON_ADMIN)],
            ]
        ),
    )


@dp.callback_query(F.data.startswith("admin_remove_"))
async def admin_remove(query: CallbackQuery):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    product_id = int(query.data.split("_")[-1])
    
    # Пытаемся обычное удаление, если не сработает - принудительное
    if await remove_product(product_id):
        await query.answer("Товар снят с продажи.")
        await log_purchase("admin_action", action=f"Товар #{product_id} снят с продажи", admin_id=query.from_user.id)
    elif await force_remove_product(product_id):
        await query.answer("Товар удален.")
        await log_purchase("admin_action", action=f"Товар #{product_id} принудительно удален", admin_id=query.from_user.id)
    else:
        await query.answer("Товар не найден.", show_alert=True)
    
    await safe_edit(query.message, "<b>Админка</b>", admin_home_kb())


SETTINGS_EDIT_FIELDS = {
    "rub_rate": ("USD_TO_RUB_RATE", "Курс рубля: 1 USD = … RUB", "payments"),
    "shop_title": ("SHOP_TITLE", "Название магазина", "general"),
    "support_url": ("SUPPORT_URL", "Ссылка поддержки", "support"),
    "reviews_url": ("REVIEWS_URL", "Ссылка на отзывы", "reviews"),
    "terms_url": ("TERMS_URL", "Ссылка на условия", "terms"),
    "rec_url": ("RECOMMENDATIONS_URL", "Ссылка на рекомендации", "recommendations"),
    "video_url": ("VIDEO_GUIDE_URL", "Ссылка на видеогайд", "video"),
    "sub_channel": ("REQUIRED_CHANNEL", "ID или @username канала", "subscription"),
    "sub_url": ("REQUIRED_CHANNEL_URL", "Ссылка на канал", "subscription"),
    "log_channel": ("LOG_CHANNEL_ID", "ID лог-канала", "general"),
    "crypto_token": ("CRYPTOPAY_TOKEN", "Токен Crypto Bot", "payments"),
    "heleket_merchant": ("HELEKET_MERCHANT_UUID", "Merchant UUID Heleket", "payments"),
    "heleket_api_key": ("HELEKET_PAYMENT_API_KEY", "Payment API key Heleket", "payments"),
    "ru_chat": ("RU_TOPUP_CHAT_ID", "ID чата оплат RU", "payments"),
    "ua_chat": ("UA_TOPUP_CHAT_ID", "ID чата оплат UA", "payments"),
    "premium_3_price": ("PREMIUM_PRICE_3_MONTHS", "Premium 3 months price ($)", "services"),
    "premium_6_price": ("PREMIUM_PRICE_6_MONTHS", "Premium 6 months price ($)", "services"),
    "premium_12_price": ("PREMIUM_PRICE_12_MONTHS", "Premium 12 months price ($)", "services"),
    "stars_rate": ("STARS_RATE_USD", "One Star price ($)", "services"),
}

SETTINGS_SECTION_BY_BOOL = {
    "REQUIRE_TERMS": "terms",
    "SHOW_TERMS": "terms",
    "REQUIRE_SUBSCRIPTION": "subscription",
    "SHOW_REVIEWS": "reviews",
    "SHOW_RECOMMENDATIONS": "recommendations",
    "SHOW_VIDEO_GUIDE": "video",
    "DELIVERY_SESSION_ENABLED": "delivery",
    "DELIVERY_TDATA_ENABLED": "delivery",
    "FEATURE_TOPUP_RU": "payments",
    "FEATURE_TOPUP_UA": "payments",
    "FEATURE_TOPUP_CRYPTO": "payments",
    "FEATURE_TOPUP_HELEKET": "payments",
    "FEATURE_TOPUP_OTHER": "payments",
}


def settings_on_off(value: bool) -> str:
    return "ВКЛ" if value else "ВЫКЛ"


def settings_bool_button(key: str, label: str, section: str) -> InlineKeyboardButton:
    enabled = bool(getattr(settings, key.lower()))
    return InlineKeyboardButton(
        text=f"{settings_on_off(enabled)} • {label}",
        callback_data=f"settings_bool:{key}:{section}",
    )


def settings_main_markup() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Основное", callback_data="settings_section:general")],
        [InlineKeyboardButton(text="Условия", callback_data="settings_section:terms"), InlineKeyboardButton(text="Обязательная подписка", callback_data="settings_section:subscription")],
        [InlineKeyboardButton(text="Отзывы", callback_data="settings_section:reviews"), InlineKeyboardButton(text="Рекомендации", callback_data="settings_section:recommendations")],
        [InlineKeyboardButton(text="Видеогайд", callback_data="settings_section:video"), InlineKeyboardButton(text="Поддержка", callback_data="settings_section:support")],
        [InlineKeyboardButton(text="Оплата и способы", callback_data="settings_section:payments")],
        [InlineKeyboardButton(text="Выдача файлов", callback_data="settings_section:delivery")],
        [InlineKeyboardButton(text="Premium and Stars", callback_data="settings_section:services")],
        [InlineKeyboardButton(text="В админку", callback_data="admin_home")],
    ])


def settings_section_view(section: str) -> tuple[str, InlineKeyboardMarkup] | None:
    back = [InlineKeyboardButton(text="Назад", callback_data="admin_settings", icon_custom_emoji_id=BTN_ICON_BACK)]
    if section == "general":
        text = (
            "<b>Основное</b>\n\n"
            f"Название: <b>{html.escape(settings.shop_title)}</b>\n"
            f"Лог-канал: <code>{settings.log_channel_id or 'не задан'}</code>"
        )
        rows = [
            [InlineKeyboardButton(text="Изменить название", callback_data="settings_edit:shop_title")],
            [InlineKeyboardButton(text="Изменить лог-канал", callback_data="settings_edit:log_channel")],
            back,
        ]
    elif section == "terms":
        text = (
            "<b>Условия</b>\n\n"
            f"Запрашивать при старте: <b>{settings_on_off(settings.require_terms)}</b>\n"
            f"Показывать в помощи: <b>{settings_on_off(settings.show_terms)}</b>\n"
            f"Ссылка: <code>{html.escape(settings.terms_url or 'не задана')}</code>"
        )
        rows = [
            [settings_bool_button("REQUIRE_TERMS", "Запрашивать при старте", section)],
            [settings_bool_button("SHOW_TERMS", "Показывать в помощи", section)],
            [InlineKeyboardButton(text="Изменить ссылку", callback_data="settings_edit:terms_url")],
            back,
        ]
    elif section == "subscription":
        text = (
            "<b>Обязательная подписка</b>\n\n"
            f"Статус: <b>{settings_on_off(settings.require_subscription)}</b>\n"
            f"Канал: <code>{html.escape(settings.required_channel or 'не задан')}</code>\n"
            f"Ссылка: <code>{html.escape(settings.required_channel_url or 'не задана')}</code>"
        )
        rows = [
            [settings_bool_button("REQUIRE_SUBSCRIPTION", "Проверять подписку", section)],
            [InlineKeyboardButton(text="Изменить канал", callback_data="settings_edit:sub_channel")],
            [InlineKeyboardButton(text="Изменить ссылку", callback_data="settings_edit:sub_url")],
            back,
        ]
    elif section in {"reviews", "recommendations", "video"}:
        data = {
            "reviews": ("Отзывы", "SHOW_REVIEWS", settings.show_reviews, settings.reviews_url, "reviews_url"),
            "recommendations": ("Рекомендации", "SHOW_RECOMMENDATIONS", settings.show_recommendations, settings.recommendations_url, "rec_url"),
            "video": ("Видеогайд", "SHOW_VIDEO_GUIDE", settings.show_video_guide, settings.video_guide_url, "video_url"),
        }[section]
        title, key, enabled, url, edit_id = data
        text = f"<b>{title}</b>\n\nСтатус: <b>{settings_on_off(enabled)}</b>\nСсылка: <code>{html.escape(url or 'не задана')}</code>"
        rows = [
            [settings_bool_button(key, "Показывать покупателю", section)],
            [InlineKeyboardButton(text="Изменить ссылку", callback_data=f"settings_edit:{edit_id}")],
            back,
        ]
    elif section == "support":
        text = f"<b>Поддержка</b>\n\nСсылка: <code>{html.escape(settings.support_url or 'не задана')}</code>"
        rows = [
            [InlineKeyboardButton(text="Изменить ссылку", callback_data="settings_edit:support_url")],
            back,
        ]
    elif section == "services":
        text = (
            "<b>Premium and Stars</b>\n\n"
            f"Premium 3 months: <b>{fmt_money(settings.premium_price_3_months)}</b>\n"
            f"Premium 6 months: <b>{fmt_money(settings.premium_price_6_months)}</b>\n"
            f"Premium 12 months: <b>{fmt_money(settings.premium_price_12_months)}</b>\n"
            f"1 Star: <b>{fmt_money(settings.stars_rate_usd, precision=8)}</b>"
        )
        rows = [
            [InlineKeyboardButton(text="Premium 3 months price", callback_data="settings_edit:premium_3_price")],
            [InlineKeyboardButton(text="Premium 6 months price", callback_data="settings_edit:premium_6_price")],
            [InlineKeyboardButton(text="Premium 12 months price", callback_data="settings_edit:premium_12_price")],
            [InlineKeyboardButton(text="One Star price", callback_data="settings_edit:stars_rate")],
            back,
        ]
    elif section == "payments":
        token_status = "задан" if settings.cryptopay_token else "не задан"
        heleket_merchant_status = "задан" if settings.heleket_merchant_uuid else "не задан"
        heleket_key_status = "задан" if settings.heleket_payment_api_key else "не задан"
        text = (
            "<b>Оплата и способы пополнения</b>\n\n"
            f"Курс магазина: <b>1 USD = {settings.usd_to_rub_rate:g} RUB</b>\n"
            f"Crypto Bot token: <b>{token_status}</b>\n"
            f"Heleket Merchant UUID: <b>{heleket_merchant_status}</b>\n"
            f"Heleket Payment API key: <b>{heleket_key_status}</b>\n"
            f"Чат RU: <code>{settings.ru_topup_chat_id or 'не задан'}</code>\n"
            f"Чат UA: <code>{settings.ua_topup_chat_id or 'не задан'}</code>"
        )
        rows = [
            [settings_bool_button("FEATURE_TOPUP_RU", "RU карта", section)],
            [InlineKeyboardButton(text="Изменить курс рубля", callback_data="settings_edit:rub_rate")],
            [settings_bool_button("FEATURE_TOPUP_UA", "UA карта", section)],
            [settings_bool_button("FEATURE_TOPUP_CRYPTO", "Crypto Bot", section)],
            [settings_bool_button("FEATURE_TOPUP_HELEKET", "Heleket", section)],
            [settings_bool_button("FEATURE_TOPUP_OTHER", "Другие способы", section)],
            [InlineKeyboardButton(text="Изменить Crypto token", callback_data="settings_edit:crypto_token")],
            [InlineKeyboardButton(text="Merchant UUID Heleket", callback_data="settings_edit:heleket_merchant")],
            [InlineKeyboardButton(text="Payment API key Heleket", callback_data="settings_edit:heleket_api_key")],
            [InlineKeyboardButton(text="Изменить чат RU", callback_data="settings_edit:ru_chat"), InlineKeyboardButton(text="Изменить чат UA", callback_data="settings_edit:ua_chat")],
            back,
        ]
    elif section == "delivery":
        text = (
            "<b>Выдача файлов покупателю</b>\n\n"
            f".session: <b>{settings_on_off(settings.delivery_session_enabled)}</b>\n"
            f"tdata: <b>{settings_on_off(settings.delivery_tdata_enabled)}</b>\n\n"
            "Настройка действует сразу в карточке покупки, истории и групповой выдаче."
        )
        rows = [
            [settings_bool_button("DELIVERY_SESSION_ENABLED", "Выдавать .session", section)],
            [settings_bool_button("DELIVERY_TDATA_ENABLED", "Выдавать tdata", section)],
            back,
        ]
    else:
        return None
    return text, InlineKeyboardMarkup(inline_keyboard=rows)


async def render_settings_section(message: Message, section: str) -> bool:
    view = settings_section_view(section)
    if not view:
        return False
    text, markup = view
    await safe_edit(message, text, markup)
    return True


@dp.callback_query(F.data == "admin_settings")
async def admin_settings(query: CallbackQuery):
    if not is_admin(query.from_user.id):
        return
    await query.answer()
    await safe_edit(
        query.message,
        "<b>Настройки</b>\n\nКаждая функция настраивается внутри своего раздела.",
        settings_main_markup(),
    )


@dp.callback_query(F.data.startswith("settings_section:"))
async def settings_section(query: CallbackQuery):
    if not is_admin(query.from_user.id):
        return
    section = query.data.split(":", 1)[1]
    await query.answer()
    if not await render_settings_section(query.message, section):
        await query.answer("Раздел не найден.", show_alert=True)


@dp.callback_query(F.data == "settings_toggle")
async def settings_toggle(query: CallbackQuery):
    if not is_admin(query.from_user.id):
        return
    await query.answer()
    await render_settings_section(query.message, "payments")


@dp.callback_query(F.data.startswith("settings_bool:"))
async def settings_bool(query: CallbackQuery):
    if not is_admin(query.from_user.id):
        return
    parts = query.data.split(":")
    key = parts[1] if len(parts) > 1 else ""
    attr = key.lower()
    if not hasattr(settings, attr) or not isinstance(getattr(settings, attr), bool):
        await query.answer("Настройка не найдена.", show_alert=True)
        return
    new_value = not bool(getattr(settings, attr))
    update_config_value(key, new_value)
    setattr(settings, attr, new_value)
    refresh_settings()
    await query.answer("Включено" if new_value else "Выключено")
    section = parts[2] if len(parts) > 2 else SETTINGS_SECTION_BY_BOOL.get(key, "payments")
    if not await render_settings_section(query.message, section):
        await safe_edit(query.message, "<b>Настройки</b>", settings_main_markup())


async def begin_settings_edit(query: CallbackQuery, state: FSMContext, edit_id: str) -> None:
    field = SETTINGS_EDIT_FIELDS.get(edit_id)
    if not field:
        await query.answer("Настройка не найдена.", show_alert=True)
        return
    key, label, back_section = field
    await state.update_data(settings_key=key, settings_label=label, settings_back_section=back_section)
    await state.set_state(AdminSettingsStates.waiting_value)
    await query.answer()
    await safe_edit(
        query.message,
        (f"<b>{html.escape(label)}</b>\n\nВведите, сколько рублей стоит 1 доллар. "
         "Например: <code>89</code> или <code>92,50</code>.\n"
         "Курс применяется к новым пополнениям и отображению цен."
         if key == "USD_TO_RUB_RATE" else
         f"<b>{html.escape(label)}</b>\n\nВведите цену <b>одной звезды в долларах</b>.\n"
         "Например: <code>0,014</code> или <code>0.014</code> — тогда 100 звёзд стоят $1.4.\n"
         "Дописывать нули в конце не нужно."
         if key == "STARS_RATE_USD" else
         f"<b>{html.escape(label)}</b>\n\nОтправьте новое значение. <code>-</code> — очистить."),
        cancel_flow_kb(f"settings_section:{back_section}"),
    )


@dp.callback_query(F.data.startswith("settings_edit:"))
async def settings_edit(query: CallbackQuery, state: FSMContext):
    if not is_admin(query.from_user.id):
        return
    await begin_settings_edit(query, state, query.data.split(":", 1)[1])


@dp.callback_query(F.data.startswith("settings_field:"))
async def settings_field(query: CallbackQuery, state: FSMContext):
    if not is_admin(query.from_user.id):
        return
    key = query.data.split(":", 1)[1]
    edit_id = next((item_id for item_id, item in SETTINGS_EDIT_FIELDS.items() if item[0] == key), "")
    if not edit_id:
        await query.answer("Настройка не найдена.", show_alert=True)
        return
    await begin_settings_edit(query, state, edit_id)


@dp.message(AdminSettingsStates.waiting_value)
async def settings_value(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    data = await state.get_data()
    key = data["settings_key"]
    label = data.get("settings_label", key)
    back_section = data.get("settings_back_section", "general")
    value = (message.text or "").strip()
    value = "" if value == "-" else value
    if key == "USD_TO_RUB_RATE":
        value = parse_float(value)
        if value is None or not math.isfinite(value) or value <= 0:
            await message.answer("Введите положительный курс: например, 89 или 92,50.")
            return
    if key in {"PREMIUM_PRICE_3_MONTHS", "PREMIUM_PRICE_6_MONTHS", "PREMIUM_PRICE_12_MONTHS", "STARS_RATE_USD"}:
        value = parse_float(value)
        if value is None or value <= 0:
            await message.answer("Price must be greater than zero.")
            return
    if key in {"LOG_CHANNEL_ID", "RU_TOPUP_CHAT_ID", "UA_TOPUP_CHAT_ID"}:
        try:
            value = int(value or 0)
        except ValueError:
            await message.answer("Нужен числовой ID или -")
            return
    update_config_value(key, value)
    fresh = load_settings()
    for field in fresh.__dataclass_fields__:
        setattr(settings, field, getattr(fresh, field))
    refresh_settings()
    await state.clear()
    await message.answer(
        f"<b>{html.escape(label)}</b> обновлено.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="Назад", callback_data=f"settings_section:{back_section}", icon_custom_emoji_id=BTN_ICON_BACK)
        ]]),
    )

@dp.callback_query(F.data == "admin_topup")
async def admin_topup_start(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    await state.set_state(AdminTopUpStates.waiting_user_id)
    await safe_edit(query.message, f"<b>{ICON_COIN} Выдача баланса</b>\n\nОтправьте <code>user_id</code> пользователя.", cancel_flow_kb("admin_home"))


@dp.message(AdminTopUpStates.waiting_user_id)
async def admin_topup_user_id(message: Message, state: FSMContext):
    text = (message.text or "").strip()
    if not text.isdigit():
        await message.answer("Нужен числовой user_id.")
        return
    await state.update_data(target_user_id=int(text))
    await state.set_state(AdminTopUpStates.waiting_amount)
    await message.answer("Отправьте сумму. Пример: <code>25</code>")


@dp.message(AdminTopUpStates.waiting_amount)
async def admin_topup_amount(message: Message, state: FSMContext):
    amount = parse_float(message.text or "")
    if amount is None:
        await message.answer("Нужна корректная сумма.")
        return
    data = await state.get_data()
    target_user_id = int(data["target_user_id"])
    amount *= int(data.get("balance_multiplier", 1))
    new_balance = await add_balance(target_user_id, amount, kind="admin_topup", note=f"Пополнение от администратора {message.from_user.id}", actor_id=message.from_user.id)
    await log_purchase("admin_topup", user_id=target_user_id, amount=amount, admin_id=message.from_user.id)
    await state.clear()
    await message.answer(f"{ICON_COIN} Баланс выдан.\n\n<b>User ID:</b> <code>{target_user_id}</code>\n<b>Сумма:</b> {fmt_money(amount)}\n{ICON_COIN} <b>Новый баланс:</b> {fmt_money(new_balance)}", reply_markup=admin_home_kb())
    try:
        await bot.send_message(target_user_id, f"{ICON_COIN} Баланс пополнен.\n\n<b>Сумма:</b> {fmt_money(amount)}\n<b>Текущий баланс:</b> {fmt_money(new_balance)}")
    except Exception:
        pass


@dp.callback_query(F.data == "admin_add")
async def admin_add_start(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    await state.clear()
    await session_manager.cleanup(query.from_user.id)
    
    # Выбор способа добавления товара
    await state.set_state(AdminAddProductStates.waiting_add_method)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="По номеру + к0d", callback_data="admin_add_by_phone")],
        [InlineKeyboardButton(text="Загрузить .session файл", callback_data="admin_add_by_session")],
        [InlineKeyboardButton(text="Отменить", callback_data="cancel_flow:admin_home", icon_custom_emoji_id=BTN_ICON_CANCEL)],
    ])
    await safe_edit(
        query.message,
        "<b>Добавление товара</b>\n\n"
        "Выберите способ добавления:\n\n"
        "<b>По номеру + к0d</b> - вход через номер телефона.\n"
        "<b>По файлу</b> - загрузка .session/.json/.zip.",
        kb
    )


@dp.callback_query(F.data == "admin_add_by_phone")
async def admin_add_by_phone(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    
    current_proxy = load_global_proxy()
    await state.set_state(AdminAddProductStates.waiting_phone)
    await safe_edit(
        query.message,
        "<b>Добавление по номеру телефона</b>\n\n"
        f"Текущий общий прокси:\n<code>{html.escape(format_proxy_summary(current_proxy))}</code>\n\n"
        "Отправь номер телефона аккаунта.\nФормат: <code>+998901234567</code>",
        cancel_flow_kb("admin_home"),
    )


@dp.callback_query(F.data == "admin_add_by_session")
async def admin_add_by_session(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return

    await state.set_state(AdminAddProductStates.waiting_bulk_sessions)
    await state.update_data(
        bulk_sessions=[],
        bulk_session_hashes=[],
        upload_sessions=[],
        upload_hashes=[],
        upload_pending_metadata=[],
        allow_duplicate_accounts=False,
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Готово", callback_data="bulk_sessions_done")],
        [InlineKeyboardButton(text="Отменить", callback_data="cancel_flow:admin_home", icon_custom_emoji_id=BTN_ICON_CANCEL)],
    ])
    await safe_edit(
        query.message,
        (
            "<b>Загрузка аккаунтов</b>\n\n"
            "Отправляй .session, .json или .zip архивы. Можно кинуть один аккаунт или сразу пачку. "
            "JSON можно отправить раньше session — бот свяжет файлы после загрузки.\n\n"
            "Когда загрузите все файлы, нажмите <b>Готово</b>."
        ),
        kb,
    )


@dp.message(AdminAddProductStates.waiting_bulk_sessions)
async def admin_add_bulk_sessions(message: Message, state: FSMContext):
    await handle_admin_account_upload(message, state)


@dp.callback_query(F.data == "bulk_sessions_done")
async def bulk_sessions_done(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    
    data = await state.get_data()
    bulk_sessions = data.get("bulk_sessions", [])
    
    if not bulk_sessions:
        await query.answer("Загрузите хотя бы одну сессию.", show_alert=True)
        return

    unmatched = [item for item in data.get("upload_sessions", [])
                 if item["path"] in bulk_sessions and not item.get("metadata")
                 and not Path(item["path"]).with_suffix('.json').is_file()]
    if unmatched:
        await query.message.answer(
            f"<b>Не сопоставлен JSON: {len(unmatched)}</b>\n\n"
            "Добавьте JSON с тем же именем, полем session_file/session_filename или телефоном аккаунта. "
            "Настройки подключения не будут подставлены автоматически. После загрузки JSON нажмите «Готово» ещё раз.")
        return
    
    await state.update_data(twofa_password="")
    await prompt_admin_add_country(
        query.message, state,
        f"<b>Загружено сессий: {len(bulk_sessions)}</b>\n\n"
        "Пароль 2FA берётся из JSON каждого аккаунта.\n"
        "Выберите страну каталога для этих сессий.",
    )


@dp.message(AdminAddProductStates.waiting_bulk_password)
async def admin_add_bulk_password(message: Message, state: FSMContext):
    password = (message.text or "").strip()
    if not password:
        await message.answer("Отправьте пароль или <code>-</code>, если 2FA не нужен.")
        return
    
    # Если "-" - значит 2FA нет
    twofa_password = "" if password == "-" else password
    
    await state.update_data(twofa_password=twofa_password)
    await prompt_admin_add_country(message, state, "Пароль сохранен.\n\nВыберите страну каталога для этих сессий.")



@dp.message(AdminAddProductStates.waiting_phone)
async def admin_add_phone(message: Message, state: FSMContext):
    phone = parse_phone(message.text or "")
    if not phone:
        await message.answer("Введите корректный номер телефона.")
        return
    existing_product = await find_existing_product_identity(phone=phone)
    if existing_product:
        await state.clear()
        await session_manager.cleanup(message.from_user.id)
        await message.answer(
            "Этот номер уже есть в каталоге.\n\n"
            f"Товар: <b>#{existing_product['product_id']}</b>\n"
            f"Телефон: <code>{html.escape(existing_product['phone'] or '—')}</code>\n"
            f"Статус: <code>{html.escape(existing_product['status'] or '—')}</code>",
            reply_markup=admin_home_kb(),
        )
        return
    progress = await message.answer(
        "Отправляю секретное число...\n\n"
        f"Прокси:\n<code>{html.escape(format_proxy_summary(load_global_proxy()))}</code>"
    )
    try:
        await session_manager.send_code(message.from_user.id, phone)
    except Exception as exc:
        await progress.edit_text(f"Не удалось отправить секретное число:\n\n{html.escape(str(exc))}", reply_markup=admin_home_kb())
        return
    await state.update_data(phone=phone, code_input="")
    await state.set_state(AdminAddProductStates.waiting_code)
    await progress.edit_text(build_code_prompt_text(""), reply_markup=code_keypad_kb(False))


@dp.callback_query(F.data.startswith("code_digit:"))
async def code_digit(query: CallbackQuery, state: FSMContext):
    if await state.get_state() != AdminAddProductStates.waiting_code.state:
        await query.answer("Сейчас секретное число не ждётся.", show_alert=True)
        return
    data = await state.get_data()
    code_input = str(data.get("code_input", ""))
    if len(code_input) < 8:
        code_input += query.data.split(":", 1)[1]
    await state.update_data(code_input=code_input)
    await query.answer()
    await safe_edit(query.message, build_code_prompt_text(code_input), code_keypad_kb(len(code_input) >= 5))


@dp.callback_query(F.data == "code_backspace")
async def code_backspace(query: CallbackQuery, state: FSMContext):
    if await state.get_state() != AdminAddProductStates.waiting_code.state:
        await query.answer()
        return
    data = await state.get_data()
    code_input = str(data.get("code_input", ""))[:-1]
    await state.update_data(code_input=code_input)
    await query.answer()
    await safe_edit(query.message, build_code_prompt_text(code_input), code_keypad_kb(len(code_input) >= 5))


@dp.callback_query(F.data == "code_clear")
async def code_clear(query: CallbackQuery, state: FSMContext):
    if await state.get_state() != AdminAddProductStates.waiting_code.state:
        await query.answer()
        return
    await state.update_data(code_input="")
    await query.answer()
    await safe_edit(query.message, build_code_prompt_text(""), code_keypad_kb(False))


@dp.callback_query(F.data == "code_submit")
async def code_submit(query: CallbackQuery, state: FSMContext):
    if await state.get_state() != AdminAddProductStates.waiting_code.state:
        await query.answer("Сейчас к0d не ждётся.", show_alert=True)
        return
    data = await state.get_data()
    code = str(data.get("code_input", ""))
    if len(code) < 5:
        await query.answer("К0d слишком короткий.", show_alert=True)
        return
    await query.answer()
    await safe_edit(query.message, "Проверяю к0d входа...", cancel_flow_kb("admin_home"))
    try:
        result = await session_manager.submit_code(query.from_user.id, code)
    except LoginExpiredError as exc:
        await state.clear()
        await safe_edit(query.message, f"{html.escape(str(exc))}", admin_home_kb())
        return
    except Exception as exc:
        await state.clear()
        await session_manager.cleanup(query.from_user.id)
        await safe_edit(query.message, f"Ошибка логина: {html.escape(str(exc))}", admin_home_kb())
        return
    if not result["ok"]:
        await state.update_data(code_input="")
        await safe_edit(query.message, "Неверный к0d. Попробуйте еще раз.\n\n" + build_code_prompt_text(""), code_keypad_kb(False))
        return
    if result["need_password"]:
        await state.set_state(AdminAddProductStates.waiting_password)
        await safe_edit(query.message, "🔐 Нужен пароль 2FA. Отправьте его одним сообщением.", cancel_flow_kb("admin_home"))
        return
    me = result["me"]
    await state.update_data(telegram_id=int(me.id), username=me.username or "", first_name=me.first_name or "User", phone=getattr(me, "phone", "") or "", twofa_password="")
    await prompt_admin_add_country(query.message, state, "Сеccuя подключена.\n\nВыберите страну каталога для аккаунта.")


@dp.message(AdminAddProductStates.waiting_password)
async def admin_add_password(message: Message, state: FSMContext):
    password = (message.text or "").strip()
    if not password:
        await message.answer("Отправьте пароль или <code>-</code>, если 2FA не нужен.")
        return
    
    data = await state.get_data()
    session_path = data.get("session_path")
    
    if session_path:
        # Это загрузка .session файла - просто сохраняем пароль
        twofa_password = "" if password == "-" else password
        await state.update_data(twofa_password=twofa_password)
        await prompt_admin_add_country(message, state, "Пароль сохранен.\n\nВыберите страну каталога для аккаунта.")
    else:
        # Это обычное добавление по номеру - проверяем пароль
        progress = await message.answer("Проверяю пароль 2FA...")
        try:
            me = await session_manager.submit_password(message.from_user.id, password)
        except Exception as exc:
            await progress.edit_text(f"Пароль не подошел:\n\n{html.escape(str(exc))}")
            return
        await state.update_data(telegram_id=int(me.id), username=me.username or "", first_name=me.first_name or "User", phone=getattr(me, "phone", "") or "", twofa_password=password)
        country_rows = await build_country_select_rows()
        if not country_rows:
            await state.clear()
            await session_manager.cleanup(message.from_user.id)
            await progress.edit_text("2FA принята, но стран в каталоге нет. Сначала добавьте страну: Админка → Страны каталога.", reply_markup=admin_home_kb())
            return
        await state.set_state(AdminAddProductStates.waiting_country)
        await progress.edit_text("2FA принята.\n\nВыберите страну каталога для аккаунта.", reply_markup=country_select_kb(country_rows))


@dp.message(AdminAddProductStates.waiting_title)
async def admin_add_title(message: Message, state: FSMContext):
    title = message_text_with_custom_emoji(message).strip()
    if len(title) < 3:
        await message.answer("Название слишком короткое.")
        return
    await state.update_data(title=title)
    await state.set_state(AdminAddProductStates.waiting_price)
    await message.answer(
        f"Название отдела: <b>{html.escape(title)}</b>\n\n"
        f"Теперь цена в {html.escape(settings.currency)}. Пример: <code>25</code>",
        reply_markup=cancel_flow_kb("admin_home"),
    )


@dp.callback_query(F.data.startswith("add_country:"))
async def admin_add_country(query: CallbackQuery, state: FSMContext):
    if await state.get_state() != AdminAddProductStates.waiting_country.state:
        await query.answer("Сейчас страна не выбирается.", show_alert=True)
        return
    data = await state.get_data()
    parts = query.data.split(":")
    if len(parts) == 3:
        flow_id = parts[1]
        if flow_id != data.get("add_flow_id"):
            await query.answer("Эта кнопка устарела. Используйте последнее сообщение выбора.", show_alert=True)
            return
        country_id = int(parts[2])
    else:
        if data.get("add_flow_id"):
            await query.answer("Эта кнопка устарела. Используйте последнее сообщение выбора.", show_alert=True)
            return
        country_id = int(parts[1])
    country = await get_catalog_country(country_id)
    if not country:
        await query.answer("Кнопка страны не найдена.", show_alert=True)
        return
    await query.answer()
    await state.update_data(country=country["name"], country_id=country_id)
    await state.set_state(AdminAddProductStates.waiting_department)
    await safe_edit(
        query.message,
        f"{ICON_COUNTRY} <b>Страна:</b> {html.escape(country['name'])}\n\n"
        "Выберите отдел товара или создайте новый.",
        InlineKeyboardMarkup(inline_keyboard=await build_department_select_rows(country_id, country["name"], data.get("add_flow_id"))),
    )


@dp.callback_query(F.data == "add_department_back")
async def admin_add_department_back(query: CallbackQuery, state: FSMContext):
    if await state.get_state() != AdminAddProductStates.waiting_department.state:
        await query.answer()
        return
    await query.answer()
    await state.set_state(AdminAddProductStates.waiting_country)
    data = await state.get_data()
    await safe_edit(query.message, "Выберите страну каталога для аккаунта.", country_select_kb(await build_country_select_rows(data.get("add_flow_id"))))


@dp.callback_query(F.data == "add_department_new")
async def admin_add_department_new(query: CallbackQuery, state: FSMContext):
    if await state.get_state() != AdminAddProductStates.waiting_department.state:
        await query.answer("Сейчас отдел не выбирается.", show_alert=True)
        return
    await query.answer()
    await state.set_state(AdminAddProductStates.waiting_title)
    await safe_edit(
        query.message,
        "Отправьте название нового отдела.\n\nНапример: <code>+7 RU | Рег имо</code>",
        cancel_flow_kb("admin_home"),
    )


@dp.callback_query(F.data.startswith("add_department:"))
async def admin_add_department(query: CallbackQuery, state: FSMContext):
    if await state.get_state() != AdminAddProductStates.waiting_department.state:
        await query.answer("Сейчас отдел не выбирается.", show_alert=True)
        return
    try:
        data = await state.get_data()
        parts = query.data.split(":")
        if len(parts) == 3:
            flow_id = parts[1]
            if flow_id != data.get("add_flow_id"):
                await query.answer("Эта кнопка устарела. Используйте последнее сообщение выбора.", show_alert=True)
                return
            sample_product_id = int(parts[2])
        else:
            if data.get("add_flow_id"):
                await query.answer("Эта кнопка устарела. Используйте последнее сообщение выбора.", show_alert=True)
                return
            sample_product_id = int(parts[1])
    except ValueError:
        await query.answer("Отдел не найден.", show_alert=True)
        return
    group = await get_product_department(sample_product_id)
    if not group:
        await query.answer("Отдел закончился или удалён.", show_alert=True)
        return
    if data.get("country") != group["country"]:
        await query.answer("Этот отдел из другой страны.", show_alert=True)
        return
    await query.answer("Отдел выбран.")
    await state.update_data(
        title=group["title"],
        price=float(group["price"]),
        description=group["description"] or "",
        extra_code=group["extra_code"] or "",
    )
    # Existing departments bypass the description/note input steps. Move to
    # the same completion state before checking so retry/replace are allowed.
    await state.set_state(AdminAddProductStates.waiting_extra_code)
    await finish_admin_add_products(query.message, state, query.from_user.id)


@dp.message(AdminAddProductStates.waiting_price)
async def admin_add_price(message: Message, state: FSMContext):
    price = parse_float(message.text or "")
    if price is None:
        await message.answer("Нужна корректная цена.")
        return
    await state.update_data(price=price)
    await state.set_state(AdminAddProductStates.waiting_description)
    await message.answer("Отправьте описание для покупателя. Форматирование и премиум-эмодзи сохраняются. Если не нужно — отправьте <code>-</code>.")


@dp.message(AdminAddProductStates.waiting_description)
async def admin_add_description(message: Message, state: FSMContext):
    await state.update_data(description=description_from_message(message))
    await state.set_state(AdminAddProductStates.waiting_extra_code)
    await message.answer("Отправьте дополнительный к0d или заметку. Если не нужно — отправьте <code>-</code>.")


async def finish_admin_add_products(message: Message, state: FSMContext, admin_id: int) -> None:
    data = await state.get_data()
    country_proxy = await get_catalog_country_proxy(int(data.get("country_id") or 0)) if data.get("country_id") else None
    allow_duplicate_accounts = bool(data.get("allow_duplicate_accounts"))
    replace_existing = bool(data.get("replace_existing_accounts"))
    extra_code = data.get("extra_code", "")
    upload_sessions = data.get("upload_sessions", []) or []
    upload_by_path = {str(item.get("path")): item for item in upload_sessions if item.get("path")}

    bulk_sessions = data.get("bulk_sessions", [])
    if bulk_sessions:
        await message.answer(
            f"Проверяю и создаю товаров: {len(bulk_sessions)}...\n"
            "Проверка идёт параллельно небольшими безопасными пачками."
        )

        created_products = []
        retry_paths = []
        errors = list(data.get("upload_errors") or [])
        seen_identities: set[tuple[str, object]] = set()
        already_created_paths = set(data.get("created_upload_paths") or [])

        # Feed the shared service without filling its wait queue with the
        # entire import. The service owns deadlines and global check slots.
        validation_slots = asyncio.Semaphore(settings.account_check_concurrency)

        async def validate_uploaded_session(session_path: str):
            upload_item = upload_by_path.get(str(session_path), {})
            try:
                async with validation_slots:
                    result = await session_manager.verify_session_file_alive(
                        session_path, upload_item.get("metadata") or None, country_proxy)
                return str(session_path), result
            except Exception as exc:
                logger.exception("Session validation failed during bulk import: %s", session_path)
                return str(session_path), {"alive": False, "error": str(exc) or type(exc).__name__}

        validation_pairs = await asyncio.gather(
            *(validate_uploaded_session(path) for path in bulk_sessions if path not in already_created_paths)
        )
        validation_by_path = dict(validation_pairs)

        for idx, session_path in enumerate(bulk_sessions, 1):
            if session_path in already_created_paths:
                continue
            try:
                upload_item = upload_by_path.get(str(session_path), {})
                alive_check = validation_by_path.get(str(session_path), {"alive": False, "error": "Результат проверки не найден"})
                if not alive_check.get("alive"):
                    error = alive_check.get("error", "Неизвестная ошибка")
                    if alive_check.get("dead"):
                        discard_session_files(session_path)
                    elif Path(session_path).exists():
                        retry_paths.append(session_path)
                    errors.append(f"{upload_item.get('original_name') or f'Сессия #{idx}'}: {error}")
                    logger.warning(f"Сессия {idx}/{len(bulk_sessions)} не принята: {error}")
                    continue

                identity_keys: list[tuple[str, object]] = []
                if alive_check.get("user_id"):
                    identity_keys.append(("telegram_id", int(alive_check["user_id"])))
                if (alive_check.get("phone") or "").strip():
                    identity_keys.append(("phone", (alive_check.get("phone") or "").strip()))

                duplicate_key = next((key for key in identity_keys if key in seen_identities), None)
                if duplicate_key and (not allow_duplicate_accounts or replace_existing):
                    errors.append(
                        f"Сессия #{idx}: дубль в этой пачке ({duplicate_key[0]}: {html.escape(str(duplicate_key[1]))})"
                    )
                    logger.warning("Сессия %s/%s пропущена как дубль в пачке: %s", idx, len(bulk_sessions), duplicate_key)
                    continue

                existing_product = await find_existing_product_identity(
                    session_path=session_path,
                    phone=alive_check.get("phone") or "",
                    telegram_id=alive_check.get("user_id"),
                )
                if existing_product and not (allow_duplicate_accounts or replace_existing):
                    errors.append(
                        f"Сессия #{idx}: уже есть товар #{existing_product['product_id']} "
                        f"({html.escape(existing_product['phone'] or 'без номера')})"
                    )
                    logger.warning(
                        "Сессия %s/%s пропущена как дубль существующего товара #%s",
                        idx,
                        len(bulk_sessions),
                        existing_product["product_id"],
                    )
                    continue

                metadata = save_account_metadata(
                    session_path,
                    upload_item.get("metadata") or {},
                    upload_item.get("original_json") or "",
                    data.get("twofa_password", ""),
                )
                product_id = await create_product(
                    title=data["title"],
                    country=data["country"],
                    price=float(data["price"]),
                    description=data.get("description", ""),
                    extra_code=extra_code,
                    session_path=session_path,
                    phone=alive_check.get("phone") or metadata.get("phone") or "",
                    telegram_id=alive_check.get("user_id") or metadata.get("telegram_id"),
                    username=alive_check.get("username") or metadata.get("username") or "",
                    first_name=alive_check.get("first_name") or metadata.get("first_name") or "",
                    twofa_password=metadata.get("twoFA") or data.get("twofa_password", ""),
                    created_by=admin_id,
                    replace_existing=replace_existing,
                )
                created_products.append(product_id)
                await record_import_check(product_id, session_path, alive_check)
                already_created_paths.add(session_path)
                await state.update_data(created_upload_paths=list(already_created_paths))
                seen_identities.update(identity_keys)
                logger.info(f"Товар #{product_id} (сессия {idx}/{len(bulk_sessions)}) создан успешно")

            except Exception as exc:
                errors.append(f"Товар #{idx}: {html.escape(str(exc))}")
                logger.error(f"Ошибка при создании товара {idx}: {exc}")

        duplicate_errors = [error for error in errors if "дубль" in error or "уже есть товар" in error]
        result_text = f"<b>Товары созданы</b>\n\n"
        result_text += f"Успешно: <b>{len(created_products)}</b>\n"
        if errors:
            result_text += f"Ошибок: <b>{len(errors)}</b> — подробности в errors.txt\n"
            report = "\n".join(html.unescape(error) for error in errors)
            await message.answer_document(BufferedInputFile(report.encode("utf-8-sig"), filename="errors.txt"))
            await state.update_data(upload_errors=[])
        if retry_paths:
            await state.update_data(bulk_sessions=[p for p in bulk_sessions if Path(p).exists()],
                                    created_upload_paths=list(already_created_paths))
            actions = [[InlineKeyboardButton(text="Повторить проверку", callback_data="admin_retry_import")]]
            if duplicate_errors and not (allow_duplicate_accounts or replace_existing):
                actions.extend([
                    [InlineKeyboardButton(text="Заменить имеющиеся в наличии", callback_data="admin_replace_import")],
                    [InlineKeyboardButton(text="Да, залить повторы", callback_data="admin_add_force_duplicates")],
                ])
            actions.append([InlineKeyboardButton(text="В админку", callback_data="cancel_flow:admin_home")])
            await message.answer(
                result_text + "\n\nЧасть проверок не завершена. Файлы сохранены; можно повторить проверку.",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=actions))
            return
        if duplicate_errors and not (allow_duplicate_accounts or replace_existing):
            result_text += "\n\nНайдены повторы. Можно заменить аккаунты в наличии или добавить отдельные повторы."
            await message.answer(
                result_text,
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="Заменить имеющиеся в наличии", callback_data="admin_replace_import")],
                    [InlineKeyboardButton(text="Да, залить повторы", callback_data="admin_add_force_duplicates", icon_custom_emoji_id=BTN_ICON_CHECK)],
                    [InlineKeyboardButton(text="В админку", callback_data="cancel_flow:admin_home", icon_custom_emoji_id=BTN_ICON_ADMIN)],
                ]),
            )
            return

        await state.clear()
        await session_manager.cleanup(admin_id)
        await message.answer(result_text, reply_markup=admin_home_kb())
        return

    product_id = None
    try:
        uploaded_session_path = data.get("session_path")
        uploaded_alive_check = None
        upload_item = upload_by_path.get(str(uploaded_session_path), {}) if uploaded_session_path else {}
        if uploaded_session_path:
            uploaded_alive_check = await session_manager.verify_session_file_alive(
                uploaded_session_path,
                upload_item.get("metadata") or None,
                country_proxy,
            )
            if not uploaded_alive_check.get("alive"):
                error = uploaded_alive_check.get("error", "Неизвестная ошибка")
                if not uploaded_alive_check.get("dead"):
                    await message.answer(
                        f"Проверка не завершена: {html.escape(str(error))}\nФайл сохранён, товар пока не создан.",
                        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                            [InlineKeyboardButton(text="Повторить проверку", callback_data="admin_retry_import")],
                            [InlineKeyboardButton(text="В админку", callback_data="cancel_flow:admin_home")],
                        ]))
                    return
                discard_session_files(uploaded_session_path)
                await state.clear()
                await session_manager.cleanup(admin_id)
                await message.answer(
                    f"Сессия невалидна и не принята:\n\n{html.escape(str(error))}\n\n"
                    "Аккаунт не добавлен в магазин.",
                    reply_markup=admin_home_kb()
                )
                return

        metadata = save_account_metadata(
            uploaded_session_path,
            upload_item.get("metadata") or {},
            upload_item.get("original_json") or "",
            data.get("twofa_password", ""),
        ) if uploaded_session_path else {}
        candidate_phone = (uploaded_alive_check.get("phone") if uploaded_alive_check else data.get("phone", "")) or metadata.get("phone") or ""
        candidate_telegram_id = (uploaded_alive_check.get("user_id") if uploaded_alive_check else data.get("telegram_id")) or metadata.get("telegram_id")
        existing_product = await find_existing_product_identity(
            session_path=str(uploaded_session_path) if uploaded_session_path else "",
            phone=candidate_phone,
            telegram_id=candidate_telegram_id,
        )
        if existing_product and not (allow_duplicate_accounts or replace_existing):
            await message.answer(
                "Этот аkkаунт уже есть в каталоге.\n\n"
                f"Товар: <b>#{existing_product['product_id']}</b>\n"
                f"Телефон: <code>{html.escape(existing_product['phone'] or '—')}</code>\n"
                f"Статус: <code>{html.escape(existing_product['status'] or '—')}</code>\n\n"
                "Можно заменить аккаунт в наличии или добавить отдельный повтор.",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="Заменить имеющиеся в наличии", callback_data="admin_replace_import")],
                    [InlineKeyboardButton(text="Да, залить повторно", callback_data="admin_add_force_duplicates", icon_custom_emoji_id=BTN_ICON_CHECK)],
                    [InlineKeyboardButton(text="В админку", callback_data="cancel_flow:admin_home", icon_custom_emoji_id=BTN_ICON_ADMIN)],
                ]),
            )
            return

        product_id = await create_product(
            title=data["title"],
            country=data["country"],
            price=float(data["price"]),
            description=data.get("description", ""),
            extra_code=extra_code,
            session_path=str(uploaded_session_path) if uploaded_session_path else "pending",
            phone=candidate_phone,
            telegram_id=candidate_telegram_id,
            username=(uploaded_alive_check.get("username") if uploaded_alive_check else data.get("username", "")) or "",
            first_name=(uploaded_alive_check.get("first_name") if uploaded_alive_check else data.get("first_name", "")) or "",
            twofa_password=metadata.get("twoFA", "") if uploaded_session_path else data.get("twofa_password", ""),
            created_by=admin_id,
            replace_existing=replace_existing and bool(uploaded_alive_check),
        )

        if uploaded_alive_check:
            await record_import_check(product_id, uploaded_session_path, uploaded_alive_check)
        if not uploaded_session_path:
            final_session = await session_manager.finalize_product_session(admin_id, product_id)
            await update_product_session_path(product_id, str(final_session))

        if not uploaded_alive_check:
            await message.answer("Проверяю аккаунт...")
            alive_check = await session_manager.verify_account_alive(product_id)

            if not alive_check.get("alive"):
                error = alive_check.get("error", "Неизвестная ошибка")
                await force_remove_product(product_id)
                await state.clear()
                await session_manager.cleanup(admin_id)
                await message.answer(
                    f"Аккаунт не прошел проверку:\n\n{error}\n\n"
                    f"Товар не добавлен в магазин.",
                    reply_markup=admin_home_kb()
                )
                return

            await update_product_info(
                product_id,
                phone=alive_check["phone"],
                telegram_id=alive_check["user_id"],
                username=alive_check["username"],
                first_name=alive_check["first_name"]
            )

    except Exception as exc:
        if product_id:
            try:
                await force_remove_product(product_id)
            except Exception:
                logger.exception("Could not remove half-created product #%s after add failure", product_id)
        await state.clear()
        await session_manager.cleanup(admin_id)
        await message.answer(f"Не удалось сохранить товар: {html.escape(str(exc))}", reply_markup=admin_home_kb())
        return

    await state.clear()
    product = await get_product(product_id)
    await message.answer(
        "Аккаунт проверен и добавлен в магазин.\n\n" + product_admin_text(product),
        reply_markup=admin_home_kb()
    )


@dp.callback_query(F.data == "admin_add_force_duplicates")
async def admin_add_force_duplicates(query: CallbackQuery, state: FSMContext):
    await ensure_known_user(query)
    await query.answer("Заливаю повторы...")
    if not is_admin(query.from_user.id):
        return
    await state.update_data(allow_duplicate_accounts=True, replace_existing_accounts=False)
    await finish_admin_add_products(query.message, state, query.from_user.id)


@dp.callback_query(F.data == "admin_replace_import")
async def admin_replace_import(query: CallbackQuery, state: FSMContext):
    if not is_admin(query.from_user.id):
        await query.answer()
        return
    data = await state.get_data()
    if (await state.get_state()) != AdminAddProductStates.waiting_extra_code.state or not data.get("title"):
        await query.answer("Действие устарело. Откройте загрузку заново.", show_alert=True)
        return
    if not (data.get("bulk_sessions") or data.get("session_path")):
        await query.answer("Замена доступна при загрузке session + JSON.", show_alert=True)
        return
    await query.answer("Проверяю новые файлы и заменяю аккаунты в наличии.")
    await state.update_data(replace_existing_accounts=True, allow_duplicate_accounts=False)
    await finish_admin_add_products(query.message, state, query.from_user.id)


@dp.callback_query(F.data == "admin_retry_import")
async def admin_retry_import(query: CallbackQuery, state: FSMContext):
    if not is_admin(query.from_user.id):
        await query.answer()
        return
    if not (await state.get_data()).get("title"):
        await query.answer("Действие устарело. Откройте загрузку заново.", show_alert=True)
        return
    await query.answer("Повторяю проверку сохранённых файлов.")
    await finish_admin_add_products(query.message, state, query.from_user.id)


@dp.message(AdminAddProductStates.waiting_extra_code)
async def admin_add_extra_code(message: Message, state: FSMContext):
    extra_code = (message.text or "").strip()
    await state.update_data(extra_code="" if extra_code == "-" else extra_code)
    await finish_admin_add_products(message, state, message.from_user.id)


@dp.callback_query(F.data.startswith("cancel_flow:"))
async def cancel_flow(query: CallbackQuery, state: FSMContext):
    await query.answer()
    current_state = await state.get_state()
    data = await state.get_data()
    await state.clear()
    if is_admin(query.from_user.id) and current_state in {
        AdminAddProductStates.waiting_add_method.state,
        AdminAddProductStates.waiting_bulk_sessions.state,
        AdminAddProductStates.waiting_bulk_password.state,
        AdminAddProductStates.waiting_phone.state,
        AdminAddProductStates.waiting_code.state,
        AdminAddProductStates.waiting_password.state,
        AdminAddProductStates.waiting_country.state,
        AdminAddProductStates.waiting_department.state,
        AdminAddProductStates.waiting_title.state,
        AdminAddProductStates.waiting_price.state,
        AdminAddProductStates.waiting_description.state,
        AdminAddProductStates.waiting_extra_code.state,
    }:
        await session_manager.cleanup(query.from_user.id)
        uploaded_session_path = data.get("session_path")
        protected_paths = set(data.get("created_upload_paths") or [])
        if uploaded_session_path and str(uploaded_session_path) not in protected_paths and not await product_uses_session_path(str(uploaded_session_path)):
            discard_session_files(uploaded_session_path)
        for session_path in data.get("bulk_sessions", []) or []:
            if str(session_path) not in protected_paths and not await product_uses_session_path(str(session_path)):
                discard_session_files(session_path)
    back_callback = query.data.split(":", 1)[1]
    if back_callback == "admin_home":
        await safe_edit(query.message, "<b>Админка</b>", admin_home_kb())
    elif back_callback == "admin_catalog":
        await safe_edit(query.message, "<b>Страны каталога</b>", admin_catalog_kb(await build_admin_country_rows()))
    elif back_callback.startswith("admin_country_proxy:"):
        try:
            country_id = int(back_callback.rsplit(":", 1)[1])
        except ValueError:
            await safe_edit(query.message, "<b>Страны каталога</b>", admin_catalog_kb(await build_admin_country_rows()))
        else:
            country = await get_catalog_country(country_id)
            if not country:
                await safe_edit(query.message, "<b>Страны каталога</b>", admin_catalog_kb(await build_admin_country_rows()))
            else:
                proxy = await get_catalog_country_proxy(country_id)
                await safe_edit(query.message, build_country_proxy_text(country, proxy), country_proxy_menu_kb(country_id, bool(proxy)))
    elif back_callback.startswith("admin_country:"):
        try:
            country_id = int(back_callback.rsplit(":", 1)[1])
        except ValueError:
            await safe_edit(query.message, "<b>Страны каталога</b>", admin_catalog_kb(await build_admin_country_rows()))
        else:
            await render_admin_country(query.message, country_id)
    elif back_callback == "admin_proxy":
        await safe_edit(query.message, build_proxy_text(), proxy_menu_kb(bool(load_global_proxy())))
    elif back_callback == "admin_scan_accounts":
        await state.update_data(scan_interval=data.get("scan_interval") or 60,
                                scan_country=data.get("scan_country"),
                                scan_country_id=data.get("scan_country_id"),
                                scan_sample_product_id=data.get("scan_sample_product_id"))
        await render_scan_settings(query.message, state)
    elif back_callback == "menu_balance":
        text = (
            f"{ICON_COIN} <b>Баланс:</b> {fmt_money(await get_balance(query.from_user.id))}"
        )
        await safe_edit(query.message, text, back_to_main_kb(is_admin(query.from_user.id)))
    elif back_callback == "menu_catalog":
        await safe_edit(query.message, f"{ICON_CATALOG_SECTIONS} <b>Каталог</b>\n\nВыберите услугу:", catalog_sections_keyboard())
    elif back_callback == "user_topup_methods":
        await safe_edit(
            query.message,
            f"<b>{ICON_WALLET} Пополнение баланса</b>\n\n"
            f"{ICON_COIN} <b>Текущий баланс:</b> {fmt_money(await get_balance(query.from_user.id))}\n\n"
            "Выберите метод пополнения:",
            topup_methods_keyboard(),
        )
    elif back_callback.startswith("settings_section:") and is_admin(query.from_user.id):
        section = back_callback.split(":", 1)[1]
        if not await render_settings_section(query.message, section):
            await safe_edit(query.message, "<b>Настройки</b>", settings_main_markup())
    else:
        await show_home(query)


@dp.callback_query(F.data == "noop")
async def noop_callback(query: CallbackQuery):
    await query.answer()

async def check_crypto_topups_auto() -> None:
    """Polls active Crypto Pay invoices and credits paid invoices exactly once."""
    while True:
        try:
            if settings.feature_topup_crypto and settings.cryptopay_token:
                pending = await list_pending_crypto_invoices(limit=100)
                if pending:
                    invoice_ids = ",".join(str(item["invoice_id"]) for item in pending)
                    response = await call_crypto_pay("getInvoices", {"invoice_ids": invoice_ids})
                    invoices = ((response.get("result") or {}).get("items") or []) if response.get("ok") else []
                    pending_by_id = {str(item["invoice_id"]): item for item in pending}
                    for invoice in invoices:
                        invoice_id = str(invoice.get("invoice_id") or "")
                        status = str(invoice.get("status") or "")
                        saved = pending_by_id.get(invoice_id)
                        if not saved or not invoice_id:
                            continue
                        if status == "paid":
                            processed, balance, _reason, amount = await process_crypto_topup(invoice_id, int(saved["user_id"]))
                            if not processed:
                                continue
                            await log_purchase("crypto_topup", user_id=int(saved["user_id"]), invoice_id=invoice_id, amount=amount)
                            try:
                                await send_payment_success(
                                    int(saved["user_id"]),
                                    float(amount or 0),
                                    balance,
                                    provider="Crypto Bot",
                                )
                            except Exception:
                                logger.exception("Could not notify user %s about Crypto Pay invoice %s", saved["user_id"], invoice_id)
                        elif status in {"active", "expired"}:
                            await update_crypto_invoice_status(invoice_id, status)
                    if not response.get("ok"):
                        logger.warning("Crypto Pay auto-check failed: %s", response)
        except Exception:
            logger.exception("Crypto Pay auto-check task failed")
        await asyncio.sleep(20)

async def check_heleket_topups_auto() -> None:
    """Polls Heleket invoices and credits a successful payment exactly once."""
    while True:
        try:
            if settings.feature_topup_heleket and settings.heleket_merchant_uuid and settings.heleket_payment_api_key:
                pending = await list_pending_heleket_invoices(limit=100)
                for saved in pending:
                    invoice_id = str(saved["invoice_id"])
                    response = await call_heleket("payment/info", {"uuid": invoice_id})
                    if not heleket_success(response):
                        logger.warning("Heleket invoice check failed: invoice=%s response=%s", invoice_id, response)
                        continue
                    payment = response["result"]
                    status = str(payment.get("payment_status") or payment.get("status") or "")
                    is_partial = status == "wrong_amount"
                    if status in {"paid", "paid_over", "wrong_amount"}:
                        actual_amount = None
                        if is_partial:
                            try:
                                actual_amount = float(payment.get("payment_amount_usd") or 0)
                            except (TypeError, ValueError):
                                actual_amount = 0.0
                            if actual_amount <= 0:
                                logger.warning("Heleket partial payment has no payable USD amount: invoice=%s payment=%s", invoice_id, payment)
                                await update_heleket_invoice_status(invoice_id, status)
                                continue
                        processed, balance, _reason, amount = await process_heleket_topup(
                            invoice_id,
                            int(saved["user_id"]),
                            credited_amount=actual_amount,
                            final_status="paid_partial" if is_partial else "paid",
                        )
                        if not processed:
                            continue
                        await log_purchase("heleket_topup", user_id=int(saved["user_id"]), invoice_id=invoice_id, amount=amount)
                        try:
                            partial_note = " (частичная оплата)" if is_partial else ""
                            await send_payment_success(
                                int(saved["user_id"]),
                                float(amount or 0),
                                balance,
                                provider="Heleket",
                                partial=is_partial,
                            )
                        except Exception:
                            logger.exception("Could not notify user %s about Heleket invoice %s", saved["user_id"], invoice_id)
                    elif status:
                        await update_heleket_invoice_status(invoice_id, status)
        except Exception:
            logger.exception("Heleket auto-check task failed")
        await asyncio.sleep(20)


async def check_account_login_auto():
    """Фоновая задача: проверяет вошли ли в аккаунты в статусе waiting_code"""
    while True:
        try:
            await asyncio.sleep(60)  # Проверяем раз в минуту для снижения нагрузки
            
            # Получаем товары в статусе waiting_code (ждут кода)
            async with get_db_conn() as db:
                async with db.execute(
                    "SELECT * FROM products WHERE status = 'waiting_code' AND sold_to IS NOT NULL"
                ) as cursor:
                    products = await cursor.fetchall()
            
            for product in products:
                product_id = product["product_id"]
                buyer_id = product["sold_to"]
                
                try:
                    result = await session_manager.detect_buyer_login(product_id, product["sold_at"])
                    
                    if result.get("confirmed"):
                        await update_product_status(product_id, "sold")
                        
                        await log_purchase("purchase_auto_detected",
                            product_id=product_id,
                            product_title=product["title"],
                            country=product["country"],
                            phone=product["phone"],
                            account_name=product["first_name"] or product["username"],
                            username=product["username"],
                            telegram_id=product["telegram_id"],
                            user_id=buyer_id,
                            price=float(product["price"])
                        )
                        
                        # Уведомляем покупателя с поздравлением
                        try:
                            await bot.send_message(
                                buyer_id,
                                f"{ICON_PARTY} <b>Поздравляем с успешной покупкой!</b>\n\n"
                                f"{ICON_AUTO_SPARKLE} Мы обнаружили ваш вход в аkkаунт.\n"
                                f"{ICON_PURCHASE_TAG} <b>Товар:</b> {html.escape(product['title'])}\n"
                                f"{ICON_COIN} <b>Сумма:</b> {fmt_money(float(product['price']))}\n\n"
                                f"Аkкаунт полностью ваш. Спасибо за покупку!",
                                parse_mode=ParseMode.HTML,
                                reply_markup=purchase_success_kb(is_admin(buyer_id))
                            )
                        except Exception as e:
                            logger.warning(f"Не удалось отправить уведомление покупателю {buyer_id}: {e}")
                        
                        # Логируем в канал
                        logger.info(f"Автоматически обнаружен вход в товар #{product_id} (покупатель: {buyer_id})")
                        
                except Exception as e:
                    logger.debug(f"Ошибка при проверке товара {product_id}: {e}")
                    
        except Exception as e:
            logger.error(f"Ошибка в фоновой задаче check_account_login_auto: {e}")
            await asyncio.sleep(60)


async def check_expired_products():
    """Фоновая задача: проверяет товары, которые ждут код больше 15 минут"""
    while True:
        try:
            await asyncio.sleep(60)  # Проверяем каждую минуту
            
            products = await get_waiting_products()
            now = datetime.now(timezone.utc)
            
            for product in products:
                sold_at_str = product["sold_at"]
                if not sold_at_str:
                    continue
                
                # Парсим время продажи
                try:
                    sold_at = datetime.fromisoformat(sold_at_str)
                    if sold_at.tzinfo is None:
                        sold_at = sold_at.replace(tzinfo=timezone.utc)
                    sold_at = sold_at.astimezone(timezone.utc)
                    elapsed = (now - sold_at).total_seconds()
                    
                    if elapsed > 900:  # 15 минут = 900 секунд
                        product_id = product["product_id"]
                        buyer_id = product["sold_to"]
                        full_p = await get_product(product_id)
                        buyer_user = await get_user(buyer_id)
                        
                        if await return_product_to_catalog(product_id):
                            logger.info(f"Товар {product_id} возвращён в каталог (истекло время входа)")
                            await log_purchase("purchase_timeout", 
                                product_id=product_id,
                                product_title=full_p["title"],
                                country=full_p["country"],
                                phone=full_p['phone'],
                                first_name=full_p['first_name'], username=full_p['username'],
                                account_name=full_p["first_name"] or full_p["username"],
                                telegram_id=full_p['telegram_id'], buyer_id=buyer_id,
                                price=float(full_p["price"]),
                                buyer_user=buyer_user['username'] if buyer_user else "Unknown")
                            
                            # Уведомляем покупателя
                            try:
                                await bot.send_message(
                                    buyer_id,
                                    f"{ICON_BLOCK} <b>Сделка отменена</b>\n\n"
                                    f"Вы не выполнили вход в аkkаунт в течение 15 минут.\n"
                                    f"Товар возвращён в каталог, деньги вернулись на {ICON_COIN} баланс. Если считаете этой ошибкой, обратитесь к {html.escape(settings.support_username)}\n\n"
                                    f"Вы можете купить его снова.",
                                    parse_mode=ParseMode.HTML
                                )
                            except Exception:
                                logger.exception("Could not notify buyer %s about purchase timeout for product #%s", buyer_id, product_id)
                except Exception as e:
                    logger.error(f"Ошибка при проверке товара {product['product_id']}: {e}")
                    
        except Exception as e:
            logger.error(f"Ошибка в фоновой задаче check_expired_products: {e}")
            await asyncio.sleep(60)


async def on_startup() -> None:
    validate_telegram_runtime()
    await init_db()
    for reviewer_id in settings.topup_reviewer_ids:
        await add_topup_reviewer(reviewer_id, settings.primary_admin_id)
    logger.info(
        "Shop bot initialized | Telethon=%s | MTProto layer=%s",
        telethon_version,
        alltlobjects.LAYER,
    )


async def main_async() -> None:
    await on_startup()
    asyncio.create_task(check_crypto_topups_auto())
    asyncio.create_task(check_heleket_topups_auto())
    # Регистрация middleware
    dp.message.outer_middleware(SlowUpdateMiddleware())
    dp.callback_query.outer_middleware(SlowUpdateMiddleware())
    dp.message.outer_middleware(AllowedChatMiddleware())
    dp.message.outer_middleware(SubscriptionMiddleware())
    dp.callback_query.outer_middleware(AllowedChatMiddleware())
    dp.callback_query.outer_middleware(CallbackThrottleMiddleware())
    dp.callback_query.outer_middleware(SubscriptionMiddleware())
    dp.callback_query.outer_middleware(ActiveFlowGuardMiddleware())
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


def main() -> None:
    asyncio.run(main_async())
