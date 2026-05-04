from __future__ import annotations

import logging
import random
from dataclasses import dataclass
from typing import Sequence

from userbot_stand.db.models import ClientProfile

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DevicePreset:
    device_model: str
    system_version: str
    app_version: str
    platform: str


# fmt: off
_ANDROID_PRESETS: list[DevicePreset] = [
    DevicePreset("Samsung Galaxy S23", "Android 14.0", "10.14.5", "android"),
    DevicePreset("Samsung Galaxy S24", "Android 14.0", "10.14.5", "android"),
    DevicePreset("Google Pixel 8", "Android 14.0", "10.14.5", "android"),
    DevicePreset("Google Pixel 8 Pro", "Android 14.0", "10.14.5", "android"),
    DevicePreset("Xiaomi 14", "Android 14.0", "10.14.5", "android"),
    DevicePreset("OnePlus 12", "Android 14.0", "10.14.5", "android"),
    DevicePreset("Samsung Galaxy Z Fold5", "Android 14.0", "10.14.5", "android"),
    DevicePreset("Samsung Galaxy A54", "Android 13.0", "10.13.4", "android"),
]

_IOS_PRESETS: list[DevicePreset] = [
    DevicePreset("iPhone 15", "iOS 17.1", "10.14.5", "ios"),
    DevicePreset("iPhone 15 Pro", "iOS 17.1", "10.14.5", "ios"),
    DevicePreset("iPhone 15 Pro Max", "iOS 17.2", "10.14.5", "ios"),
    DevicePreset("iPhone 14", "iOS 16.6", "10.14.4", "ios"),
    DevicePreset("iPhone 14 Pro", "iOS 16.6", "10.14.4", "ios"),
    DevicePreset("iPhone SE (3rd generation)", "iOS 17.0", "10.14.5", "ios"),
]

_DESKTOP_PRESETS: list[DevicePreset] = [
    DevicePreset("MacBook Pro", "macOS 14.1", "10.14.5", "desktop"),
    DevicePreset("MacBook Air", "macOS 14.0", "10.14.5", "desktop"),
    DevicePreset("Windows PC", "Windows 11", "4.16.8", "desktop"),
    DevicePreset("Linux PC", "Linux 6.5", "4.16.8", "desktop"),
]
# fmt: on

_ALL_PRESETS: list[DevicePreset] = _ANDROID_PRESETS + _IOS_PRESETS + _DESKTOP_PRESETS


# Rough proxy country -> lang_code mapping for consistent fingerprinting
_PROXY_COUNTRY_LANG: dict[str, str] = {
    "us": "en",
    "gb": "en",
    "ca": "en",
    "ru": "ru",
    "ua": "uk",
    "by": "be",
    "kz": "kk",
    "de": "de",
    "fr": "fr",
    "es": "es",
    "it": "it",
    "pl": "pl",
    "nl": "nl",
    "tr": "tr",
    "br": "pt-br",
    "in": "hi",
    "id": "id",
    "jp": "ja",
    "kr": "ko",
    "cn": "zh",
    "tw": "zh",
}


def _detect_lang_from_proxy_notes(proxy_notes: str | None) -> str:
    if not proxy_notes:
        return "en"
    notes_lower = proxy_notes.lower()
    for country, lang in _PROXY_COUNTRY_LANG.items():
        if country in notes_lower:
            return lang
    return "en"


class DeviceProfileGenerator:
    """Generates plausible device fingerprints bound to a session.

    Avoids default Telethon fingerprints (e.g. device_model='Telethon')
    which flag accounts as 'Under Observation'.
    """

    def __init__(self, presets: Sequence[DevicePreset] | None = None) -> None:
        self.presets = list(presets) if presets is not None else list(_ALL_PRESETS)

    def generate(
        self,
        *,
        platform: str | None = None,
        proxy_notes: str | None = None,
        seed: int | None = None,
    ) -> ClientProfile:
        if seed is not None:
            random.seed(seed)
        candidates = self.presets
        if platform:
            candidates = [p for p in candidates if p.platform == platform]
        if not candidates:
            candidates = self.presets
        preset = random.choice(candidates)
        lang_code = _detect_lang_from_proxy_notes(proxy_notes)
        profile = ClientProfile(
            app_version=preset.app_version,
            system_version=preset.system_version,
            device_label=preset.device_model,
            lang_code=lang_code,
            system_lang_code=lang_code,
        )
        logger.info(
            "Generated profile: %s / %s / %s (lang=%s)",
            preset.device_model,
            preset.system_version,
            preset.app_version,
            lang_code,
        )
        return profile


class TDataConverter:
    """Optional stub for converting TData sessions to Telethon .session strings.

    Requires external libraries (opentele, TGConvertor) to be installed.
    """

    @staticmethod
    def is_available() -> bool:
        try:
            import opentele  # noqa: F401

            return True
        except ImportError:
            return False

    @staticmethod
    def convert_tdata_to_session(tdata_path: str) -> str:
        try:
            from opentele.tl import TelegramClient as OpenTeleClient
            from opentele.api import API

            api = API.TelegramAndroid.Generate()
            client = OpenTeleClient(tdata_path, api=api)
            return client.SaveTData()
        except Exception as exc:
            raise RuntimeError(f"TData conversion failed: {exc}") from exc
