from __future__ import annotations
import json
import math
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from .runtime_versions import DEFAULT_APP_VERSION


ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT_DIR / "config.local.json"


@dataclass(slots=True)
class Settings:
    bot_token: str
    admin_ids: set[int]
    api_id: int
    api_hash: str
    cryptopay_token: str = ""
    heleket_merchant_uuid: str = ""
    heleket_payment_api_key: str = ""
    apifragment_token: str = ""
    apifragment_api_base: str = "https://apifragment.online"
    apifragment_payment_method: str = "usdt_ton"
    shop_title: str = "Telegram Account Shop"
    currency: str = "$"
    cryptopay_fiat: str = "USD"
    log_channel_id: int = 0
    ru_topup_chat_id: int = 0
    ua_topup_chat_id: int = 0
    topup_reviewer_ids: set[int] = field(default_factory=set)
    support_username: str = "@support"
    support_url: str = ""
    reviews_url: str = "https://t.me/"
    terms_url: str = "https://telegra.ph/terms"
    recommendations_url: str = "https://telegra.ph/recommendations"
    video_guide_url: str = "https://youtu.be/"
    require_proxy_for_login: bool = False
    account_check_concurrency: int = 3
    account_check_timeout: int = 90
    account_check_queue_timeout: int = 10
    account_check_max_age: int = 300
    telegram_connection_parallel: int = 20
    required_channel: str = ""
    required_channel_url: str = ""
    require_terms: bool = True
    require_subscription: bool = True
    show_reviews: bool = True
    show_terms: bool = True
    show_recommendations: bool = True
    show_video_guide: bool = True
    delivery_session_enabled: bool = True
    delivery_tdata_enabled: bool = True
    feature_topup_ru: bool = False
    feature_topup_ua: bool = False
    feature_topup_crypto: bool = True
    feature_topup_heleket: bool = False
    feature_topup_other: bool = False
    feature_catalog_premium: bool = True
    feature_catalog_stars: bool = True
    usd_to_rub_rate: float = 89.0
    usd_to_uah_rate: float = 40.0
    premium_price_3_months: float = 1175.0
    premium_price_6_months: float = 1425.0
    premium_price_12_months: float = 2350.0
    stars_rate_usd: float = 1.4
    device_model: str = "Samsung Galaxy S24 Ultra"
    system_version: str = "Android 14"
    app_version: str = DEFAULT_APP_VERSION
    lang_code: str = "ru"
    system_lang_code: str = "ru-RU"

    @property
    def primary_admin_id(self) -> int:
        return next(iter(self.admin_ids))


def _load_raw_config() -> dict:
    if CONFIG_PATH.exists():
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    return {}


def update_config_value(key: str, value) -> None:
    raw = _load_raw_config()
    raw[key] = value
    CONFIG_PATH.write_text(json.dumps(raw, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def load_settings() -> Settings:
    raw = _load_raw_config()
    bot_token = (os.getenv("BOT_TOKEN") or raw.get("BOT_TOKEN") or "").strip()
    admin_ids_raw = raw.get("ADMIN_IDS") or os.getenv("ADMIN_IDS") or []
    if isinstance(admin_ids_raw, str):
        admin_ids = {int(item) for item in re.split(r'[,\s]+', admin_ids_raw.strip()) if item.isdigit()}
    else:
        admin_ids = {int(item) for item in admin_ids_raw}

    api_id = int(os.getenv("API_ID") or raw.get("API_ID") or 0)
    api_hash = (os.getenv("API_HASH") or raw.get("API_HASH") or "").strip()
    cryptopay_token = (os.getenv("CRYPTOPAY_TOKEN") or raw.get("CRYPTOPAY_TOKEN") or "").strip()
    heleket_merchant_uuid = (os.getenv("HELEKET_MERCHANT_UUID") or raw.get("HELEKET_MERCHANT_UUID") or "").strip()
    heleket_payment_api_key = (os.getenv("HELEKET_PAYMENT_API_KEY") or raw.get("HELEKET_PAYMENT_API_KEY") or "").strip()
    apifragment_token = (
        os.getenv("APIFRAGMENT_TOKEN")
        or os.getenv("API_FRAGMENT_TOKEN")
        or raw.get("APIFRAGMENT_TOKEN")
        or raw.get("API_FRAGMENT_TOKEN")
        or ""
    ).strip()
    if apifragment_token.lower().startswith("bearer "):
        apifragment_token = apifragment_token[7:].strip()
    apifragment_api_base = (
        os.getenv("APIFRAGMENT_API_BASE")
        or os.getenv("API_FRAGMENT_API_BASE")
        or raw.get("APIFRAGMENT_API_BASE")
        or raw.get("API_FRAGMENT_API_BASE")
        or "https://apifragment.online"
    ).strip().rstrip("/")
    apifragment_payment_method = (
        os.getenv("APIFRAGMENT_PAYMENT_METHOD")
        or os.getenv("API_FRAGMENT_PAYMENT_METHOD")
        or raw.get("APIFRAGMENT_PAYMENT_METHOD")
        or raw.get("API_FRAGMENT_PAYMENT_METHOD")
        or "usdt_ton"
    ).strip().lower()
    if apifragment_payment_method not in {"ton", "usdt_ton"}:
        apifragment_payment_method = "usdt_ton"
    shop_title = (os.getenv("SHOP_TITLE") or os.getenv('SHOP_NAME') or raw.get("SHOP_TITLE") or "Aura Shop").strip()
    currency = (os.getenv("CURRENCY") or raw.get("CURRENCY") or "$").strip()
    cryptopay_fiat = (os.getenv("CRYPTOPAY_FIAT") or raw.get("CRYPTOPAY_FIAT") or "USD").strip().upper()
    log_channel_id = _parse_int(os.getenv("LOG_CHANNEL_ID") or raw.get("LOG_CHANNEL_ID"), 0)
    ru_topup_chat_id = _parse_int(os.getenv("RU_TOPUP_CHAT_ID") or raw.get("RU_TOPUP_CHAT_ID"), 0)
    ua_topup_chat_id = _parse_int(os.getenv("UA_TOPUP_CHAT_ID") or raw.get("UA_TOPUP_CHAT_ID"), 0)
    topup_reviewer_ids = _parse_int_set(os.getenv("TOPUP_REVIEWER_IDS") or raw.get("TOPUP_REVIEWER_IDS"))
    support_username = (os.getenv("SUPPORT_USERNAME") or raw.get("SUPPORT_USERNAME") or "@support").strip()
    support_url = _telegram_profile_url(os.getenv("SUPPORT_URL") or raw.get("SUPPORT_URL") or support_username)
    reviews_url = (os.getenv("REVIEWS_URL") or raw.get("REVIEWS_URL") or "https://t.me/").strip()
    terms_url = (
        os.getenv("TERMS_URL")
        or raw.get("TERMS_URL")
        or "https://telegra.ph/terms"
    ).strip()
    recommendations_url = (
        os.getenv("RECOMMENDATIONS_URL")
        or raw.get("RECOMMENDATIONS_URL")
        or "https://telegra.ph/recommendations"
    ).strip()
    video_guide_url = (os.getenv("VIDEO_GUIDE_URL") or raw.get("VIDEO_GUIDE_URL") or "https://youtu.be/").strip()
    require_proxy_for_login = _parse_bool(os.getenv("REQUIRE_PROXY_FOR_LOGIN") or raw.get("REQUIRE_PROXY_FOR_LOGIN"), False)
    required_channel = (os.getenv("REQUIRED_CHANNEL") or raw.get("REQUIRED_CHANNEL") or "").strip()
    require_terms = _parse_bool(os.getenv("REQUIRE_TERMS") or raw.get("REQUIRE_TERMS"), True)
    require_subscription = _parse_bool(os.getenv("REQUIRE_SUBSCRIPTION") or raw.get("REQUIRE_SUBSCRIPTION"), True)
    show_reviews = _parse_bool(os.getenv("SHOW_REVIEWS") or raw.get("SHOW_REVIEWS"), True)
    show_terms = _parse_bool(os.getenv("SHOW_TERMS") or raw.get("SHOW_TERMS"), True)
    show_recommendations = _parse_bool(os.getenv("SHOW_RECOMMENDATIONS") or raw.get("SHOW_RECOMMENDATIONS"), True)
    show_video_guide = _parse_bool(os.getenv("SHOW_VIDEO_GUIDE") or raw.get("SHOW_VIDEO_GUIDE"), True)
    delivery_session_enabled = _parse_bool(os.getenv("DELIVERY_SESSION_ENABLED") or raw.get("DELIVERY_SESSION_ENABLED"), True)
    delivery_tdata_enabled = _parse_bool(os.getenv("DELIVERY_TDATA_ENABLED") or raw.get("DELIVERY_TDATA_ENABLED"), True)
    required_channel_url = (
        os.getenv("REQUIRED_CHANNEL_URL")
        or raw.get("REQUIRED_CHANNEL_URL")
        or ""
    ).strip()
    feature_topup_ru = _parse_bool(os.getenv("FEATURE_TOPUP_RU") or raw.get("FEATURE_TOPUP_RU"), False)
    feature_topup_ua = _parse_bool(os.getenv("FEATURE_TOPUP_UA") or raw.get("FEATURE_TOPUP_UA"), False)
    feature_topup_crypto = _parse_bool(os.getenv("FEATURE_TOPUP_CRYPTO") or raw.get("FEATURE_TOPUP_CRYPTO"), True)
    feature_topup_heleket = _parse_bool(os.getenv("FEATURE_TOPUP_HELEKET") or raw.get("FEATURE_TOPUP_HELEKET"), False)
    feature_topup_other = _parse_bool(os.getenv("FEATURE_TOPUP_OTHER") or raw.get("FEATURE_TOPUP_OTHER"), False)
    feature_catalog_premium_raw = os.getenv("FEATURE_CATALOG_PREMIUM")
    if feature_catalog_premium_raw is None:
        feature_catalog_premium_raw = raw.get("FEATURE_CATALOG_PREMIUM")
    feature_catalog_stars_raw = os.getenv("FEATURE_CATALOG_STARS")
    if feature_catalog_stars_raw is None:
        feature_catalog_stars_raw = raw.get("FEATURE_CATALOG_STARS")
    feature_catalog_premium = _parse_bool(feature_catalog_premium_raw, True)
    feature_catalog_stars = _parse_bool(feature_catalog_stars_raw, True)
    usd_to_rub_rate = _parse_float(raw.get("USD_TO_RUB_RATE") or os.getenv("USD_TO_RUB_RATE"), 89.0)
    usd_to_uah_rate = _parse_float(os.getenv("USD_TO_UAH_RATE") or raw.get("USD_TO_UAH_RATE"), 40.0)
    premium_price_3_months = _parse_float(os.getenv("PREMIUM_PRICE_3_MONTHS") or raw.get("PREMIUM_PRICE_3_MONTHS"), 1175.0)
    premium_price_6_months = _parse_float(os.getenv("PREMIUM_PRICE_6_MONTHS") or raw.get("PREMIUM_PRICE_6_MONTHS"), 1425.0)
    premium_price_12_months = _parse_float(os.getenv("PREMIUM_PRICE_12_MONTHS") or raw.get("PREMIUM_PRICE_12_MONTHS"), 2350.0)
    stars_rate_usd = _parse_float(raw.get("STARS_RATE_USD") or os.getenv("STARS_RATE_USD"), 1.4)
    device_model = (os.getenv("TG_DEVICE_MODEL") or raw.get("TG_DEVICE_MODEL") or "Samsung Galaxy S24 Ultra").strip()
    system_version = (os.getenv("TG_SYSTEM_VERSION") or raw.get("TG_SYSTEM_VERSION") or "Android 14").strip()
    app_version = (os.getenv("TG_APP_VERSION") or raw.get("TG_APP_VERSION") or DEFAULT_APP_VERSION).strip()
    lang_code = (os.getenv("TG_LANG_CODE") or raw.get("TG_LANG_CODE") or "ru").strip()
    system_lang_code = (os.getenv("TG_SYSTEM_LANG_CODE") or raw.get("TG_SYSTEM_LANG_CODE") or "ru-RU").strip()

    missing = []
    if not bot_token:
        missing.append("BOT_TOKEN")
    if not admin_ids:
        missing.append("ADMIN_IDS")
    if not api_id:
        missing.append("API_ID")
    if not api_hash:
        missing.append("API_HASH")
    if missing:
        raise RuntimeError(
            "Missing config values: " + ", ".join(missing) + f". Fill {CONFIG_PATH.name}."
        )

    return Settings(
        bot_token=bot_token,
        admin_ids=admin_ids,
        api_id=api_id,
        api_hash=api_hash,
        cryptopay_token=cryptopay_token,
        heleket_merchant_uuid=heleket_merchant_uuid,
        heleket_payment_api_key=heleket_payment_api_key,
        apifragment_token=apifragment_token,
        apifragment_api_base=apifragment_api_base,
        apifragment_payment_method=apifragment_payment_method,
        shop_title=shop_title,
        currency=currency,
        cryptopay_fiat=cryptopay_fiat,
        log_channel_id=log_channel_id,
        ru_topup_chat_id=ru_topup_chat_id,
        ua_topup_chat_id=ua_topup_chat_id,
        topup_reviewer_ids=topup_reviewer_ids,
        support_username=support_username,
        support_url=support_url,
        reviews_url=reviews_url,
        terms_url=terms_url,
        recommendations_url=recommendations_url,
        video_guide_url=video_guide_url,
        require_proxy_for_login=require_proxy_for_login,
        account_check_concurrency=max(1, min(10, _parse_int(raw.get("ACCOUNT_CHECK_CONCURRENCY"), 3))),
        account_check_timeout=max(30, min(300, _parse_int(raw.get("ACCOUNT_CHECK_TIMEOUT_SECONDS"), 90))),
        account_check_queue_timeout=max(1, min(60, _parse_int(raw.get("ACCOUNT_CHECK_QUEUE_TIMEOUT_SECONDS"), 10))),
        account_check_max_age=max(0, min(3600, _parse_int(raw.get("ACCOUNT_CHECK_MAX_AGE_SECONDS"), 300))),
        telegram_connection_parallel=max(1, min(100, _parse_int(raw.get("CONNECT_PARALLEL"), 20))),
        required_channel=required_channel,
        required_channel_url=required_channel_url,
        require_terms=require_terms,
        require_subscription=require_subscription,
        show_reviews=show_reviews,
        show_terms=show_terms,
        show_recommendations=show_recommendations,
        show_video_guide=show_video_guide,
        delivery_session_enabled=delivery_session_enabled,
        delivery_tdata_enabled=delivery_tdata_enabled,
        feature_topup_ru=feature_topup_ru,
        feature_topup_ua=feature_topup_ua,
        feature_topup_crypto=feature_topup_crypto,
        feature_topup_heleket=feature_topup_heleket,
        feature_topup_other=feature_topup_other,
        feature_catalog_premium=feature_catalog_premium,
        feature_catalog_stars=feature_catalog_stars,
        usd_to_rub_rate=usd_to_rub_rate,
        usd_to_uah_rate=usd_to_uah_rate,
        premium_price_3_months=premium_price_3_months,
        premium_price_6_months=premium_price_6_months,
        premium_price_12_months=premium_price_12_months,
        stars_rate_usd=stars_rate_usd,
        device_model=device_model,
        system_version=system_version,
        app_version=app_version,
        lang_code=lang_code,
        system_lang_code=system_lang_code,
    )


def _parse_bool(value, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y", "on", "да"}


def _parse_float(value, default: float) -> float:
    if value is None:
        return default
    try:
        parsed = float(str(value).replace(",", ".").strip())
    except Exception:
        return default
    return parsed if math.isfinite(parsed) and parsed > 0 else default


def _parse_int(value, default: int) -> int:
    if value is None:
        return default
    try:
        return int(str(value).strip())
    except Exception:
        return default


def _parse_int_set(value) -> set[int]:
    if value is None or value == "":
        return set()
    if isinstance(value, str):
        raw_items = value.split(",")
    else:
        raw_items = value
    result = set()
    for item in raw_items:
        try:
            result.add(int(str(item).strip()))
        except Exception:
            continue
    return result


def _telegram_profile_url(value: str | None) -> str:
    raw_value = (value or "").strip()
    if not raw_value:
        return ""
    if raw_value.startswith(("https://", "http://", "tg://")):
        return raw_value
    return f"https://t.me/{raw_value.lstrip('@')}"
