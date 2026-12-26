"""Shared UI constants and helpers."""
from __future__ import annotations

import sys
import tkinter as tk
from pathlib import Path

from .. import appearance
from ..i18n import tr
from ..itunes import COVER_SIZES, ITUNES_REGION_CODES, itunes_region_name
from ..settings import settings_path
from ..windowing import configure_native_window
from . import palette

# 当前外观的调色板（见 palette.py）。外观在导入界面模块之前确定，这里在导入时取一次即可。
COLORS = palette.current()
# 最常用的几种颜色另有简短的名字。
HEADER = COLORS.header
BACKGROUND = COLORS.background
CARD = COLORS.card
INK = COLORS.ink
MUTED = COLORS.muted
ACCENT = COLORS.accent
SUCCESS = COLORS.success
DANGER = COLORS.danger
REPOSITORY_URL = "https://github.com/pretenderlu/DiscTag"
LATEST_RELEASE_URL = f"{REPOSITORY_URL}/releases/latest"
COVER_EMBED_SIZES = (500, 800, 1000)
# 封面预览：未载入时占位标签的宽高（字符数、行数），载入后的边长（逻辑像素）。
COVER_PLACEHOLDER = (12, 5)
COVER_PREVIEW_SIZE = 104
SOURCE_ITUNES = "iTunes / Apple Music"
SOURCE_DISCOGS = "Discogs"
SOURCE_MUSICBRAINZ = "MusicBrainz"


def source_hint(source: str) -> str:
    """Localized hint for a metadata source; built on call so the current UI language is used."""
    hints = {
        SOURCE_ITUNES: tr("全部地区：美国、日本、中国大陆、中国香港、中国台湾。\n不同地区的专辑版本会分别保留。"),
        SOURCE_DISCOGS: tr("Discogs 收录实体唱片的地区版本、再版与目录号。\n需要个人令牌，请求频率受限。"),
        SOURCE_MUSICBRAINZ: tr("导入音轨后可不填专辑名，按音轨时长识别光盘。\n✓ 表示该版本与本地音轨时长吻合。"),
    }
    return hints.get(source, "")


def popup_menu(parent) -> tk.Menu:
    """A popup menu in the palette's colours (Windows draws them; macOS keeps its native menus)."""
    return tk.Menu(
        parent,
        tearoff=0,
        background=COLORS.card,
        foreground=COLORS.ink,
        activebackground=COLORS.selection,
        activeforeground=COLORS.ink,
        disabledforeground=COLORS.disabled_text,
        selectcolor=COLORS.ink,
    )


def style_dialog(window) -> None:
    """Gives a dialog the main window's dark title bar under the dark appearance (Windows 11), so it does not flash
    a white title bar over a dark window."""
    if appearance.appearance() == "dark":
        configure_native_window(window, HEADER)


def _resource_path(relative: str) -> Path:
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return root / relative


def _settings_path() -> Path:
    return settings_path()


def _region_labels() -> list[str]:
    return [tr("全部地区（美 / 日 / 中 / 港 / 台）"), *(tr("{0}（{1}）", itunes_region_name(code), code) for code in ITUNES_REGION_CODES)]


def _region_label(code: str) -> str:
    if code == "ALL":
        return _region_labels()[0]
    code = code if code in ITUNES_REGION_CODES else "US"
    return tr("{0}（{1}）", itunes_region_name(code), code)


def _region_code(label: str) -> str:
    if label == _region_labels()[0]:
        return "ALL"
    for code in ITUNES_REGION_CODES:
        if label == tr("{0}（{1}）", itunes_region_name(code), code):
            return code
    return "US"


def _cover_size_labels() -> list[str]:
    return [_cover_size_label(size) for size in COVER_SIZES]


def _cover_size_label(size: int) -> str:
    return f"{size} × {size}"


def _cover_embed_labels() -> list[str]:
    return [tr("不嵌入"), *(_cover_size_label(size) for size in COVER_EMBED_SIZES), tr("同 cover.jpg")]


def _cover_embed_label(value) -> str:
    if value == "none":
        return tr("不嵌入")
    if value in COVER_EMBED_SIZES:
        return _cover_size_label(value)
    return tr("同 cover.jpg")


def _cover_embed_value(label: str):
    if label == tr("不嵌入"):
        return "none"
    for size in COVER_EMBED_SIZES:
        if label == _cover_size_label(size):
            return size
    return "original"


def _duration(milliseconds: float | int | None) -> str:
    if not milliseconds:
        return "—"
    seconds = round(milliseconds / 1000)
    return f"{seconds // 60}:{seconds % 60:02d}"
