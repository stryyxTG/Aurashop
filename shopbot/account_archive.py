"""TaiBot-style two-pass ZIP discovery and session metadata matching."""
import io
import json
import re
import zipfile
from pathlib import PurePosixPath


def leaf_name(value):
    return str(value or "").replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]


def read_twofa_password(metadata, default=""):
    aliases = {"twofa", "2fa", "twofapassword", "2fapassword", "cloudpassword", "password"}
    for key, value in metadata.items():
        if re.sub(r"[^a-z0-9]", "", str(key).casefold()) not in aliases:
            continue
        if isinstance(value, str) and value.strip().casefold() not in {"", "null", "none", "false", "no", "-"}:
            return value
    return default


def match_keys(value):
    stem = PurePosixPath(leaf_name(value)).stem.casefold()
    stem = re.sub(r"(?:\.session|\.json)$", "", stem)
    normalized = re.sub(r"[^a-z0-9]+", "", stem)
    return ({normalized} if normalized else set()) | set(re.findall(r"\d{5,}", stem))


def json_keys(name, raw):
    keys = match_keys(name)
    for key in ("phone", "phone_number", "user_id", "telegram_id", "id", "session_file", "session_filename", "session"):
        keys.update(match_keys(raw.get(key)))
    return keys


def read_account_archive(content):
    sessions, metadata, errors = [], [], []
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        for member in archive.infolist():
            path = PurePosixPath(member.filename.replace("\\", "/"))
            if member.is_dir() or any(p.casefold() in {"tdata", "__macosx"} or p.startswith(".") for p in path.parts):
                continue
            suffix = path.suffix.casefold()
            if suffix not in {".session", ".json"}:
                continue
            try:
                data = archive.read(member)
                if suffix == ".session":
                    sessions.append((path, data))
                else:
                    raw = json.loads(data.decode("utf-8-sig"))
                    if not isinstance(raw, dict):
                        raise ValueError("JSON должен быть объектом")
                    metadata.append((path, data, json_keys(path.name, raw)))
            except Exception as exc:
                errors.append(f"{path}: {exc}")
    result = []
    for path, data in sessions:
        candidates = [entry for entry in metadata if match_keys(path.name) & entry[2]]
        nearby = [entry for entry in candidates if entry[0].parent == path.parent]
        candidates = nearby or candidates
        matched = candidates[0] if len(candidates) == 1 else None
        if not candidates:
            errors.append(f"{path}: JSON не сопоставлен; укажите совпадающее имя, session_file, session_filename или телефон")
        if len(candidates) > 1:
            errors.append(f"{path}: найдено несколько подходящих JSON; автоматическая привязка пропущена")
        result.append((path.name, data, (matched[0].name, matched[1]) if matched else None))
    return result, metadata, errors
