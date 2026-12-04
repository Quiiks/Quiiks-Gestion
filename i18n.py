"""
Per-server language support (English / French) with JSON locale files.

Texts live in language/en.json and language/fr.json, under the same keys.
Usage in a command:
    from i18n import t, get_language
    L = get_language(interaction)                       # read once
    msg = t(L, "warn.issued_desc", v0=user.mention)     # by language code
    msg = t(interaction, "ping.title")                  # or by guild/interaction

Placeholders in the JSON texts use str.format syntax: "{v0}", "{v1:02d}"; literal braces are written {{ }}.
The language of each server is stored in data/language_config.json
(English by default). Change it with /language.
"""

import json
import os
from typing import Optional

import discord

DEFAULT_LANGUAGE = "en"
SUPPORTED_LANGUAGES = ("en", "fr")
LANGUAGE_NAMES = {"en": "English 🇬🇧", "fr": "Français 🇫🇷"}

_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_CONFIG_FILE = os.path.join(_BASE_DIR, "data", "language_config.json")
_LOCALES_DIR = os.path.join(_BASE_DIR, "language")

_locales: dict = {}


def load_locales() -> None:
    """(Re)load every language/<lang>.json file."""
    _locales.clear()
    for lang in SUPPORTED_LANGUAGES:
        path = os.path.join(_LOCALES_DIR, f"{lang}.json")
        try:
            with open(path, "r", encoding="utf-8") as f:
                _locales[lang] = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            print(f"⚠️ Unable to load locale {path}: {e}")
            _locales[lang] = {}


load_locales()


# ---- langue du serveur

def _load() -> dict:
    if not os.path.exists(_CONFIG_FILE):
        return {}
    try:
        with open(_CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def _save(data: dict) -> None:
    os.makedirs(os.path.dirname(_CONFIG_FILE), exist_ok=True)
    with open(_CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


def _guild_id(target) -> Optional[str]:
    """Accept a Guild, an Interaction, an id, or None."""
    if target is None:
        return None
    if isinstance(target, discord.Guild):
        return str(target.id)
    if isinstance(target, discord.Interaction):
        return str(target.guild_id) if target.guild_id else None
    if isinstance(target, (int, str)):
        return str(target)
    guild = getattr(target, "guild", None)
    if guild is not None:
        return str(guild.id)
    # guild-like object (e.g. a guild passed as a plain object)
    if hasattr(target, "id"):
        return str(target.id)
    return None


def get_language(target) -> str:
    """Return 'en' or 'fr' for a server (English by default)."""
    if isinstance(target, str) and target in SUPPORTED_LANGUAGES:
        return target
    guild_id = _guild_id(target)
    if guild_id is None:
        return DEFAULT_LANGUAGE
    lang = _load().get(guild_id, DEFAULT_LANGUAGE)
    return lang if lang in SUPPORTED_LANGUAGES else DEFAULT_LANGUAGE


def set_language(target, lang: str) -> None:
    """Store the language of a server. Raises ValueError if unsupported."""
    if lang not in SUPPORTED_LANGUAGES:
        raise ValueError(f"Unsupported language: {lang}")
    guild_id = _guild_id(target)
    if guild_id is None:
        raise ValueError("A server is required to set a language")
    data = _load()
    data[guild_id] = lang
    _save(data)


# ---- traduction

def t(target, key: str, **kwargs) -> str:
    """Return the text for `key` in the language of `target`.

    `target` is a language code ('en'/'fr'), a Guild, an Interaction or a guild id.
    Missing French text falls back to English, then to the key itself.
    """
    lang = get_language(target)
    text = _locales.get(lang, {}).get(key)
    if text is None:
        text = _locales.get(DEFAULT_LANGUAGE, {}).get(key, key)
    # always format: escaped braces ({{ }}) in the JSON become single braces
    try:
        return text.format(**kwargs)
    except (KeyError, IndexError, ValueError) as e:
        print(f"⚠️ i18n format error for '{key}' ({lang}): {e}")
        return text


def translate_view_labels(view, lang: str, keys: dict) -> None:
    """Set button labels declared with decorators from locale keys.

    keys maps the English label used in the decorator to a locale key.
    """
    for item in view.children:
        label = getattr(item, "label", None)
        if label in keys:
            item.label = t(lang, keys[label])


# helpers legacy (textes inline). gardes pour que l'ancien code marche encore
def tr(target, en: str, fr: str) -> str:
    return fr if get_language(target) == "fr" else en


def pick(lang: str, en: str, fr: str) -> str:
    return fr if lang == "fr" else en
