import logging
import hashlib
import re
import json
from pathlib import Path
from .paths import SESSIONS_DIR
from .account_metadata import normalize_account_metadata as normalize_metadata
from .config import load_settings
settings = load_settings()

def safe_filename_part(value: object, fallback: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.+-]+", "_", str(value or "").strip())
    return cleaned.strip("._") or fallback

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

logger = logging.getLogger(__name__)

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
