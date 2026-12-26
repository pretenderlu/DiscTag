"""Ttk styles and window icons."""
from __future__ import annotations

from tkinter import ttk

from PIL import Image, ImageTk

from ..rounded_style import apply_rounded_styles
from .common import (
    ACCENT,
    BACKGROUND,
    CARD,
    COLORS,
    INK,
    MUTED,
    _resource_path,
)


class ThemeMixin:
    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TFrame", background=BACKGROUND)
        style.configure("Card.TFrame", background=CARD)
        style.configure("TLabel", background=BACKGROUND, foreground=INK, font=(self.ui_font, 11))
        style.configure("Card.TLabel", background=CARD, foreground=INK, font=(self.ui_font, 11))
        style.configure("Muted.Card.TLabel", background=CARD, foreground=MUTED, font=(self.ui_font, 10))
        style.configure("Title.Card.TLabel", background=CARD, foreground=INK, font=(self.ui_semibold, 13))
        style.configure("Tab.Card.TLabel", background=CARD, foreground=MUTED, font=(self.ui_semibold, 13))
        style.configure("Match.Card.TLabel", background=CARD, foreground=MUTED, font=(self.ui_font, 10))
        style.configure("Info.Card.TLabel", background=CARD, foreground=ACCENT, font=(self.ui_font, 12))
        style.configure(
            "TEntry",
            fieldbackground=COLORS.field,
            foreground=INK,
            insertcolor=INK,
            selectbackground=COLORS.selection,
            selectforeground=INK,
            bordercolor=COLORS.border,
            lightcolor=COLORS.border,
            darkcolor=COLORS.border,
            padding=self._px(5),
        )
        style.map(
            "TEntry",
            bordercolor=[("focus", ACCENT)],
            fieldbackground=[("focus", COLORS.field_focus)],
            foreground=[("disabled", COLORS.disabled_text)],
        )
        # 曲目表内直接编辑时覆盖在单元格上的输入框，内边距小，才能放进一行。
        style.configure("Cell.TEntry", padding=(self._px(6), 0))
        style.configure(
            "TCombobox",
            fieldbackground=COLORS.field,
            foreground=INK,
            background=COLORS.field,
            bordercolor=COLORS.border,
            lightcolor=COLORS.border,
            darkcolor=COLORS.border,
            arrowcolor=ACCENT,
            arrowsize=self._px(13),
            relief="flat",
            padding=(self._px(10), self._px(6)),
        )
        style.map(
            "TCombobox",
            bordercolor=[("focus", ACCENT)],
            fieldbackground=[("readonly", COLORS.field)],
            background=[("readonly", COLORS.field), ("active", COLORS.button)],
            foreground=[("disabled", COLORS.disabled_text)],
            arrowcolor=[("disabled", COLORS.disabled_text), ("readonly", ACCENT), ("active", COLORS.accent_hover)],
            selectbackground=[("readonly", COLORS.field)],
            selectforeground=[("readonly", INK)],
        )
        self.root.option_add("*TCombobox*Listbox.background", CARD)
        self.root.option_add("*TCombobox*Listbox.foreground", INK)
        self.root.option_add("*TCombobox*Listbox.selectBackground", COLORS.selection)
        self.root.option_add("*TCombobox*Listbox.selectForeground", INK)
        self.root.option_add("*TCombobox*Listbox.font", (self.ui_font, 10))
        style.configure(
            "TButton",
            font=(self.ui_font, 10),
            padding=(self._px(10), self._px(5)),
            borderwidth=0,
            relief="flat",
            background=COLORS.button,
            foreground=COLORS.button_text,
            focusthickness=1,
            focuscolor=COLORS.focus_ring,
        )
        style.map(
            "TButton",
            background=[("disabled", COLORS.button_disabled), ("pressed", COLORS.button_pressed), ("active", COLORS.button_hover)],
            foreground=[("disabled", COLORS.disabled_text)],
        )
        for button_style in ("Accent.TButton", "Convert.TButton"):
            style.configure(
                button_style,
                background=ACCENT,
                foreground=COLORS.on_accent,
                font=(self.ui_semibold, 10),
                padding=(self._px(10), self._px(5)),
                borderwidth=0,
                relief="flat",
            )
            style.map(
                button_style,
                background=[("disabled", COLORS.accent_disabled), ("pressed", COLORS.accent_pressed), ("active", COLORS.accent_hover)],
                foreground=[("disabled", COLORS.accent_disabled_text)],
            )
        style.configure(
            "Treeview",
            background=CARD,
            fieldbackground=CARD,
            foreground=INK,
            rowheight=self._px(30),
            borderwidth=0,
            relief="flat",
            font=(self.ui_font, 10),
        )
        style.configure(
            "Treeview.Heading",
            background=COLORS.heading,
            foreground=MUTED,
            font=(self.ui_semibold, 10),
            padding=(self._px(7), self._px(5)),
            borderwidth=0,
            relief="flat",
        )
        style.map("Treeview", background=[("selected", COLORS.selection)], foreground=[("selected", INK)])
        style.map("Treeview.Heading", background=[("active", COLORS.heading)])
        for selector_style in ("TRadiobutton", "TCheckbutton"):
            style.configure(
                selector_style,
                background=CARD,
                foreground=INK,
                font=(self.ui_font, 10),
                # clam 的指示器读取这几项：底色、勾选标记，以及上下两段边框。
                indicatorbackground=COLORS.field,
                indicatorforeground=INK,
                upperbordercolor=COLORS.check_border,
                lowerbordercolor=COLORS.check_border,
                focusthickness=0,
            )
            style.map(
                selector_style,
                indicatorbackground=[("disabled", COLORS.field_disabled), ("pressed", COLORS.selection)],
                indicatorforeground=[("disabled", COLORS.disabled_text)],
                foreground=[("disabled", COLORS.disabled_text)],
            )
        style.configure(
            "Horizontal.TProgressbar",
            troughcolor=COLORS.trough,
            background=ACCENT,
            bordercolor=COLORS.trough,
            lightcolor=ACCENT,
            darkcolor=ACCENT,
            thickness=self._px(8),
        )
        style.configure(
            "Vertical.TScrollbar",
            background=COLORS.scrollbar,
            troughcolor=CARD,
            bordercolor=CARD,
            lightcolor=CARD,
            darkcolor=CARD,
            arrowcolor=MUTED,
            arrowsize=self._px(12),
        )
        style.map("Vertical.TScrollbar", background=[("active", COLORS.scrollbar_hover), ("pressed", COLORS.scrollbar_pressed)])
        style.configure(
            "Header.TButton",
            foreground=COLORS.header_text,
            font=(self.ui_font, 10),
            padding=(self._px(12), self._px(3)),
            borderwidth=0,
            relief="flat",
        )
        style.map("Header.TButton", foreground=[("disabled", COLORS.header_button_disabled_text)])
        self.rounded_style_images = apply_rounded_styles(self.root, style, self.ui_scale, COLORS)

    def _load_icon(self) -> None:
        icon_path = _resource_path("assets/icon.png")
        if not icon_path.is_file():
            return
        image = Image.open(icon_path).convert("RGBA")
        self.icon_image = ImageTk.PhotoImage(image.resize((256, 256), Image.Resampling.LANCZOS))
        self.root.iconphoto(True, self.icon_image)
        header_size = self._px(34)
        self.header_icon = ImageTk.PhotoImage(image.resize((header_size, header_size), Image.Resampling.LANCZOS))
