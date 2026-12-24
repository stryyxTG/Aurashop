from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

from .paths import DATA_DIR

logger = logging.getLogger(__name__)
PROXY_PATH = DATA_DIR / "global_proxy.json"


class ProxyStoreError(RuntimeError):
    pass


def load_global_proxy() -> dict[str, Any] | None:
    if not PROXY_PATH.exists():
        return None
    try:
        data = json.loads(PROXY_PATH.read_text(encoding="utf-8"))
    except Exception as exc:
        logger.error("Could not read global proxy configuration: %s", exc)
        raise ProxyStoreError("Proxy configuration file is invalid.") from exc
    if not isinstance(data, dict) or not data:
        logger.error("Global proxy configuration must contain an object.")
        raise ProxyStoreError("Proxy configuration file is invalid.")
    return data


def save_global_proxy(proxy_settings: dict[str, Any] | None) -> None:
    from .proxy_utils import normalize_proxy_settings
    proxy_settings = normalize_proxy_settings(proxy_settings)
    if proxy_settings is None:
        if PROXY_PATH.exists():
            PROXY_PATH.unlink()
        return

    PROXY_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = PROXY_PATH.with_suffix(".json.tmp")
    try:
        temporary_path.write_text(
            json.dumps(proxy_settings, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        try:
            os.chmod(temporary_path, 0o600)
        except OSError:
            pass
        temporary_path.replace(PROXY_PATH)
    finally:
        if temporary_path.exists():
            temporary_path.unlink(missing_ok=True)
