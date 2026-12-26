"""Light or dark appearance: the saved setting, the system preference, and the one in use (no Tk dependency).

Like the interface language, the appearance is fixed in ``main.py`` before the interface modules are imported,
because they read their colours at import time; switching it restarts DiscTag.
"""
from __future__ import annotations

import os
import subprocess
import sys

SUPPORTED = ("light", "dark")
SETTINGS = ("auto", *SUPPORTED)

_appearance = "light"


def appearance() -> str:
    return _appearance


def set_appearance(name: str) -> None:
    global _appearance
    _appearance = name if name in SUPPORTED else "light"


def resolve(setting: str | None) -> str:
    """Maps the saved setting ("auto", "light" or "dark") to a concrete appearance."""
    if setting in SUPPORTED:
        return setting
    return system_appearance()


def system_appearance() -> str:
    override = os.environ.get("DISCTAG_APPEARANCE", "")
    if override in SUPPORTED:
        return override
    try:
        if sys.platform == "win32":
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
                light, _kind = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return "light" if light else "dark"
        if sys.platform == "darwin":
            # 浅色外观下没有这个键，命令以非零状态退出。
            output = subprocess.run(
                ["defaults", "read", "-g", "AppleInterfaceStyle"], capture_output=True, text=True, timeout=3
            ).stdout
            return "dark" if output.strip().lower() == "dark" else "light"
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return "light"
