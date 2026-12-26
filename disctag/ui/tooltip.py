"""Small popup that shows text while the pointer rests on a widget."""
from __future__ import annotations

import sys
import tkinter as tk

from .common import COLORS


class Tooltip:
    """Shows ``text`` (a string or a callable returning one) below ``widget`` on hover or click."""

    def __init__(self, widget, text, *, font, wraplength: int, padding: tuple[int, int], delay: int = 350) -> None:
        self.widget = widget
        self.text = text
        self.font = font
        self.wraplength = wraplength
        self.padding = padding
        self.delay = delay
        self._job = None
        self._window: tk.Toplevel | None = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self.hide, add="+")
        widget.bind("<Button-1>", self.show, add="+")
        widget.bind("<Unmap>", self.hide, add="+")
        widget.bind("<Destroy>", self.hide, add="+")

    def _schedule(self, _event=None) -> None:
        self._cancel()
        self._job = self.widget.after(self.delay, self.show)

    def _cancel(self) -> None:
        if self._job is not None:
            self.widget.after_cancel(self._job)
            self._job = None

    def show(self, _event=None) -> None:
        self._cancel()
        text = self.text() if callable(self.text) else self.text
        if self._window is not None or not text:
            return
        window = self._window = tk.Toplevel(self.widget)
        window.withdraw()
        window.wm_overrideredirect(True)
        if sys.platform == "darwin":
            try:
                # 不抢焦点的帮助窗口样式，否则提示弹出时会打断输入。
                window.tk.call("::tk::unsupported::MacWindowStyle", "style", window._w, "help", "noActivates")
            except tk.TclError:
                pass
        tk.Label(
            window,
            text=text,
            justify="left",
            wraplength=self.wraplength,
            bg=COLORS.tooltip,
            fg=COLORS.tooltip_text,
            font=self.font,
            padx=self.padding[0],
            pady=self.padding[1],
        ).pack()
        window.update_idletasks()
        widget = self.widget
        x = widget.winfo_rootx()
        # 提示超出所在窗口右缘时改为与控件右端对齐。
        toplevel = widget.winfo_toplevel()
        if x + window.winfo_reqwidth() > toplevel.winfo_rootx() + toplevel.winfo_width():
            x = widget.winfo_rootx() + widget.winfo_width() - window.winfo_reqwidth()
        y = widget.winfo_rooty() + widget.winfo_height() + self.padding[1]
        window.geometry(f"+{x}+{y}")
        window.deiconify()

    def hide(self, _event=None) -> None:
        self._cancel()
        if self._window is not None:
            try:
                self._window.destroy()
            except tk.TclError:
                pass
            self._window = None
