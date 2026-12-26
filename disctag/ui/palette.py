"""The interface colours, one palette for each appearance. Every colour used by the interface is defined here.

Fields are named by role, not by hue, so the dark palette can map each role to its own value. Text colours keep a
WCAG contrast of at least 4.5:1 against the backgrounds they are drawn on; the light palette's secondary text
(``muted``) keeps its original, slightly lower 4:1. ``tests/test_palette.py`` checks both.
"""
from __future__ import annotations

from dataclasses import dataclass

from .. import appearance


@dataclass(frozen=True)
class Palette:
    # 底色与文字
    background: str
    card: str
    ink: str
    muted: str
    # 强调色：按钮底色、悬停、按下、禁用，以及按钮上的文字
    accent: str
    accent_hover: str
    accent_pressed: str
    accent_disabled: str
    accent_disabled_text: str
    on_accent: str
    # 强调色文字：链接（在底色和卡片上）与浅紫色行、提示上的文字
    link: str
    accent_text: str
    # 普通按钮
    button: str
    button_hover: str
    button_pressed: str
    button_disabled: str
    button_text: str
    disabled_text: str
    focus_ring: str
    # 输入框
    field: str
    field_focus: str
    field_disabled: str
    border: str
    disabled_border: str
    check_border: str
    # 表格
    heading: str
    selection: str
    manual_row: str
    mismatch_row: str
    warning_row: str
    warning_text: str
    # 滚动条与进度条
    trough: str
    scrollbar: str
    scrollbar_hover: str
    scrollbar_pressed: str
    # 状态
    success: str
    danger: str
    update_dot: str
    # 提示条与悬停提示
    notice_info: str
    notice_success: str
    notice_warning: str
    notice_error: str
    tooltip: str
    tooltip_text: str
    # 其他区域
    placeholder: str
    drop_fill: str
    # 标题栏（两种外观下都是深色）
    header: str
    header_text: str
    header_muted: str
    header_accent: str
    header_button: str
    header_button_hover: str
    header_button_pressed: str
    header_button_disabled: str
    header_button_disabled_text: str


LIGHT = Palette(
    background="#F3F5FA",
    card="#FFFFFF",
    ink="#202236",
    muted="#73778C",
    accent="#6857E5",
    accent_hover="#5140C8",
    accent_pressed="#4535B4",
    accent_disabled="#C8C3EA",
    accent_disabled_text="#F2F0FA",
    on_accent="#FFFFFF",
    link="#6857E5",
    accent_text="#5140C8",
    button="#EEF0F6",
    button_hover="#E3E6F0",
    button_pressed="#D9DDE9",
    button_disabled="#F5F6F9",
    button_text="#34384A",
    disabled_text="#A4A8B5",
    focus_ring="#C9C2FF",
    field="#F8F9FC",
    field_focus="#FFFFFF",
    field_disabled="#F5F6F9",
    border="#DCE0EB",
    disabled_border="#E3E6EF",
    check_border="#C8CDDB",
    heading="#F5F6FA",
    selection="#EAE6FF",
    manual_row="#F0EBFF",
    mismatch_row="#FFF3DF",
    warning_row="#FFF0D9",
    warning_text="#8B5100",
    trough="#E8EAF2",
    scrollbar="#CDD2DF",
    scrollbar_hover="#AEB5C8",
    scrollbar_pressed="#979FB5",
    success="#167A5B",
    danger="#B34452",
    update_dot="#1A9B72",
    notice_info="#EEEBFF",
    notice_success="#E3F4EC",
    notice_warning="#FFF3DF",
    notice_error="#FCE8EA",
    tooltip="#202236",
    tooltip_text="#FFFFFF",
    placeholder="#F0F1F6",
    drop_fill="#F7F5FF",
    header="#1D1C31",
    header_text="#FFFFFF",
    header_muted="#BAB8D0",
    header_accent="#BDB5FF",
    header_button="#34325A",
    header_button_hover="#403E6B",
    header_button_pressed="#2A2848",
    header_button_disabled="#2A2840",
    header_button_disabled_text="#8A87A8",
)

DARK = Palette(
    background="#15151E",
    card="#1E1E2A",
    ink="#E7E7F0",
    muted="#A0A2B6",
    accent="#6E5EE8",
    accent_hover="#5F4FDB",
    accent_pressed="#5244C4",
    accent_disabled="#3B3760",
    accent_disabled_text="#8C88B0",
    on_accent="#FFFFFF",
    link="#A99FFF",
    accent_text="#BDB3FF",
    button="#2C2C3B",
    button_hover="#363648",
    button_pressed="#262634",
    button_disabled="#242431",
    button_text="#DCDCE8",
    disabled_text="#6E7086",
    focus_ring="#6F62D8",
    field="#262634",
    field_focus="#2B2B3A",
    field_disabled="#222230",
    border="#3A3A4C",
    disabled_border="#2E2E3E",
    check_border="#4A4A5E",
    heading="#252533",
    selection="#36305E",
    manual_row="#2F2A52",
    mismatch_row="#352B1A",
    warning_row="#3D2F17",
    warning_text="#F2C27A",
    trough="#2A2A38",
    scrollbar="#44445A",
    scrollbar_hover="#55556E",
    scrollbar_pressed="#63637E",
    success="#4CC79A",
    danger="#F07C8A",
    update_dot="#3DD6A0",
    notice_info="#2A2650",
    notice_success="#17332A",
    notice_warning="#3A2E17",
    notice_error="#3D1F26",
    tooltip="#3A3A50",
    tooltip_text="#F0F0F6",
    placeholder="#262634",
    drop_fill="#221F38",
    header="#0E0D17",
    header_text="#FFFFFF",
    header_muted="#A9A7C4",
    header_accent="#BDB5FF",
    header_button="#2A2944",
    header_button_hover="#36355A",
    header_button_pressed="#201F36",
    header_button_disabled="#1C1B2E",
    header_button_disabled_text="#6E6B8E",
)


def current() -> Palette:
    return DARK if appearance.appearance() == "dark" else LIGHT
