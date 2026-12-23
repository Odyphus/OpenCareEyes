"""Load offline translations while retaining the original Chinese source text."""

from __future__ import annotations

import json
import logging
from pathlib import Path
import sys

from opencareyes.constants import ASSETS_DIR


LANGUAGES = {
    "en-US": "English (US)",
    "zh-CN": "简体中文",
    "pt-BR": "Português (Brasil)",
    "es-ES": "Español",
    "fr-FR": "Français",
    "de-DE": "Deutsch",
    "ja-JP": "日本語",
}

_log = logging.getLogger(__name__)
_catalog_dir = Path(ASSETS_DIR) / "i18n"
_edition_marker = _catalog_dir / "multilingual-edition.txt"
_locale = "zh-CN"
_messages: dict[str, str] = {}
_english: dict[str, str] = {}


def multilingual_edition() -> bool:
    if getattr(sys, "frozen", False):
        return _edition_marker.is_file()
    return "--multilingual" in sys.argv


def active_language() -> str:
    return _locale


def _load(locale: str) -> dict[str, str]:
    try:
        items = json.loads((_catalog_dir / f"{locale}.json").read_text(encoding="utf-8"))
        if not isinstance(items, dict) or not all(isinstance(value, str) for value in items.values()):
            raise ValueError("expected an object with string values")
        return items
    except (OSError, ValueError):
        _log.exception("Cannot load the %s translation catalog", locale)
        return {}


def configure_language(locale: str) -> str:
    global _locale, _messages, _english
    if locale not in LANGUAGES:
        locale = "en-US"
    _english = {} if locale == "zh-CN" else _load("en-US")
    _messages = {} if locale in {"zh-CN", "en-US"} else _load(locale)
    _locale = locale
    return _locale


def tr(source: str, *values: object) -> str:
    """Translate a whole message. Format numbered placeholders after lookup."""
    translated = _messages.get(source) or _english.get(source) or source
    if not values:
        return translated
    try:
        return translated.format(*values)
    except (IndexError, KeyError, ValueError):
        _log.warning("Invalid translation format in %s for %r", _locale, source)
        return source.format(*values)
