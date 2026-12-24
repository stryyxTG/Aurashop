"""Shared interpretation of imported JSON and persisted session sidecars."""
import json
from datetime import datetime, timezone
from pathlib import Path

from .device_profiles import IMPORTED_PROFILE_DEFAULTS
from .account_archive import read_twofa_password
from .runtime_versions import DEFAULT_APP_VERSION

ALIASES = {
    "api_id": ("api_id", "app_id", "apiId", "appId"),
    "api_hash": ("api_hash", "app_hash", "apiHash", "appHash"),
    "device_model": ("device_model", "deviceModel", "device"),
    "system_version": ("system_version", "systemVersion", "sdk", "SDK"),
    "app_version": ("app_version", "appVersion"),
    "lang_code": ("lang_code", "langCode", "lang"),
    "system_lang_code": ("system_lang_code", "systemLangCode", "system_lang"),
}


def deep_merge_account_json(raw: dict) -> dict:
    if not isinstance(raw, dict):
        raise ValueError("Метаданные аккаунта должны быть JSON-объектом.")
    merged = dict(raw)
    # Canonicalize each level first so a root alias overrides nested aliases too.
    for canonical, aliases in ALIASES.items():
        value = pick_first(raw, aliases)
        if value is not None:
            merged[canonical] = value
    for key in ("app", "client", "telegram", "telethon", "authorization", "account"):
        nested = raw.get(key)
        if isinstance(nested, dict):
            for nested_key, value in deep_merge_account_json(nested).items():
                if merged.get(nested_key) in (None, ""):
                    merged[nested_key] = value
    return merged


def pick_first(mapping: dict, keys: tuple[str, ...], default=None):
    for key in keys:
        value = mapping.get(key)
        if value is not None and (not isinstance(value, str) or value.strip()):
            return value.strip() if isinstance(value, str) else value
    return default


def read_session_metadata(session_file) -> dict:
    path = Path(session_file).with_suffix(".json")
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise ValueError("Не удалось прочитать JSON сессии; подключение отменено.") from exc
    if not isinstance(raw, dict):
        raise ValueError("JSON сессии должен содержать объект.")
    return raw


def api_credentials(merged, settings):
    api_id = pick_first(merged, ("api_id", "app_id", "apiId", "appId"))
    api_hash = pick_first(merged, ("api_hash", "app_hash", "apiHash", "appHash"))
    if api_id is None and api_hash is None:
        return settings.api_id, settings.api_hash
    if api_id is None or api_hash is None:
        raise ValueError("JSON должен содержать пару api_id/api_hash; смешивание с настройками шопа запрещено.")
    if isinstance(api_id, bool) or not str(api_id).isdigit() or int(api_id) <= 0:
        raise ValueError("Некорректный api_id в JSON аккаунта.")
    if not isinstance(api_hash, str) or not api_hash.strip():
        raise ValueError("Некорректный api_hash в JSON аккаунта.")
    return int(api_id), api_hash.strip()


def normalize_account_metadata(raw: dict | None, session_name: str, twofa_password: str = "", *, settings) -> dict:
    merged = deep_merge_account_json({} if raw is None else raw)
    fallback_profile = IMPORTED_PROFILE_DEFAULTS
    api_id, api_hash = api_credentials(merged, settings)
    device = pick_first(merged, ("device_model", "deviceModel", "device"), fallback_profile["device"])
    sdk = pick_first(merged, ("system_version", "systemVersion", "sdk"), fallback_profile["sdk"])
    app_version = pick_first(merged, ("app_version", "appVersion"), fallback_profile["app_version"])
    twofa = read_twofa_password(merged, twofa_password)
    metadata = {
        "app_id": int(api_id) if str(api_id).isdigit() else api_id,
        "app_hash": str(api_hash or ""),
        "device": str(device or "Desktop"),
        "sdk": str(sdk or "Windows 10"),
        "app_version": str(app_version or DEFAULT_APP_VERSION),
        "lang_code": str(pick_first(merged, ("lang_code", "langCode", "lang"), fallback_profile["lang_code"]) or fallback_profile["lang_code"]),
        "system_lang_code": str(pick_first(merged, ("system_lang_code", "systemLangCode", "system_lang"), fallback_profile["system_lang_code"]) or fallback_profile["system_lang_code"]),
        "lang_pack": str(pick_first(merged, ("lang_pack", "langPack"), fallback_profile["lang_pack"]) or fallback_profile["lang_pack"]),
        "phone": str(pick_first(merged, ("phone", "phone_number"), "") or ""),
        "user_id": pick_first(merged, ("user_id", "telegram_id", "id"), None),
        "telegram_id": pick_first(merged, ("telegram_id", "user_id", "id"), None),
        "username": str(pick_first(merged, ("username",), "") or "").lstrip("@"),
        "first_name": str(pick_first(merged, ("first_name", "firstName"), "") or ""),
        "last_name": str(pick_first(merged, ("last_name", "lastName"), "") or ""),
        "session_file": session_name,
        "created_at": str(pick_first(merged, ("created_at", "createdAt"), datetime.now(timezone.utc).isoformat(timespec="seconds"))),
        "twoFA": str(twofa or ""),
    }
    for key in ("user_id", "telegram_id"):
        value = metadata.get(key)
        if value not in (None, "") and str(value).isdigit():
            metadata[key] = int(value)
    return metadata
