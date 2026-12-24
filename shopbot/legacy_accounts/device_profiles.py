"""Desktop client profiles copied from TaiBot's account importer."""
import random
from .runtime_versions import DEFAULT_APP_VERSION

# Aurora's defaults for optional fields of imported metadata. Known values
# from JSON always take precedence; these do not replace an account's identity.
IMPORTED_PROFILE_DEFAULTS = {
    "device": "Desktop", "sdk": "Windows 11", "app_version": DEFAULT_APP_VERSION,
    "lang_code": "en", "system_lang_code": "en-US", "lang_pack": "",
}

DESKTOP_PROFILES = (
    ("Desktop", "Windows 10"),
    ("Desktop", "Windows 11"),
    ("PC", "Windows 10"),
    ("PC", "Windows 11"),
    ("Laptop", "Windows 10"),
    ("Laptop", "Windows 11"),
    ("Workstation", "Windows 11"),
    ("ThinkPad X1 Carbon", "Windows 11"),
    ("ThinkPad T14", "Windows 10"),
    ("Dell XPS 13", "Windows 11"),
    ("Dell XPS 15", "Windows 11"),
    ("Dell Latitude 7420", "Windows 10"),
    ("HP EliteBook 840", "Windows 11"),
    ("HP ProBook 450", "Windows 10"),
    ("Surface Laptop", "Windows 11"),
    ("Surface Pro", "Windows 11"),
    ("ASUS ZenBook", "Windows 11"),
    ("ASUS ROG Zephyrus", "Windows 11"),
    ("Lenovo Legion", "Windows 11"),
    ("Acer Aspire", "Windows 10"),
    ("MSI Modern", "Windows 11"),
)


def random_desktop_profile() -> dict[str, str]:
    device, system = random.choice(DESKTOP_PROFILES)
    return {
        "device": device,
        "sdk": system,
        "app_version": DEFAULT_APP_VERSION,
        "lang_code": "en",
        "system_lang_code": "en-US",
        "lang_pack": "tdesktop",
    }


def configured_profile(settings) -> dict[str, str]:
    """Use the operator's fixed client defaults when metadata is incomplete."""
    return {
        "device": settings.device_model,
        "sdk": settings.system_version,
        "app_version": settings.app_version,
        "lang_code": settings.lang_code,
        "system_lang_code": settings.system_lang_code,
        "lang_pack": "",
    }
