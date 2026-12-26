from __future__ import annotations

import ctypes
import sys
from typing import NamedTuple

DEFAULT_WIDTH = 1440
DEFAULT_HEIGHT = 1100
MINIMUM_WIDTH = 1179
MINIMUM_HEIGHT = 640
# geometry 设定的是内容区，标题栏和边框另算（Windows 11 的标题栏约 30 逻辑像素）。
WINDOW_FRAME = 32


class WindowPlan(NamedTuple):
    minimum_width: int
    minimum_height: int
    width: int
    height: int
    x: int
    y: int


def work_area(root) -> tuple[int, int, int, int]:
    """Usable area of the primary screen in physical pixels (x, y, width, height), excluding the taskbar."""
    if sys.platform == "win32":
        try:
            from ctypes import wintypes

            rect = wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):  # SPI_GETWORKAREA
                return rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top
        except (AttributeError, OSError):
            pass
    # 取不到工作区时，给菜单栏、Dock 或任务栏留出余量。
    return 0, 0, root.winfo_screenwidth(), round(root.winfo_screenheight() * 0.92)


def plan_window(area_x: int, area_y: int, area_width: int, area_height: int, scale: float) -> WindowPlan:
    """Initial size and position (physical pixels) of the main window, kept inside the usable screen area."""

    def px(value: float) -> int:
        return max(1, round(value * scale))

    usable_height = area_height - px(WINDOW_FRAME)
    minimum_width = min(px(MINIMUM_WIDTH), area_width)
    minimum_height = min(px(MINIMUM_HEIGHT), usable_height)
    width = max(minimum_width, min(px(DEFAULT_WIDTH), int(area_width * 0.92)))
    height = max(minimum_height, min(px(DEFAULT_HEIGHT), usable_height))
    x = area_x + max(0, (area_width - width) // 2)
    y = area_y + max(0, (usable_height - height) // 2)
    return WindowPlan(minimum_width, minimum_height, width, height, x, y)


def apply_native_window_style(root, color: str) -> dict[int, int]:
    if sys.platform != "win32":
        return {}
    color = color.lstrip("#")
    red, green, blue = (int(color[index:index + 2], 16) for index in (0, 2, 4))
    colorref = red | (green << 8) | (blue << 16)
    user32 = ctypes.windll.user32
    user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    user32.GetAncestor.restype = ctypes.c_void_p
    hwnd = user32.GetAncestor(root.winfo_id(), 2) or root.winfo_id()
    dwm = ctypes.windll.dwmapi
    dwm.DwmSetWindowAttribute.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32]
    dwm.DwmSetWindowAttribute.restype = ctypes.c_long
    results = {}
    for attribute, value in ((33, 2), (34, colorref), (35, colorref), (36, 0x00FFFFFF)):
        setting = ctypes.c_uint32(value)
        results[attribute] = dwm.DwmSetWindowAttribute(
            hwnd,
            attribute,
            ctypes.byref(setting),
            ctypes.sizeof(setting),
        )
    return results


def configure_native_window(root, color: str) -> None:
    root.bind("<Map>", lambda event: apply_native_window_style(root, color) if event.widget is root else None)
