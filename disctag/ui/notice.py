"""A notice bar inside the main window, used instead of a dialog for messages that need no decision."""
from __future__ import annotations

import tkinter as tk

from ..i18n import tr
from .common import COLORS, DANGER, INK, MUTED, SUCCESS

# 背景色、图标颜色、图标；警告与错误都要用户留意，用颜色区分轻重。
STYLES = {
    "info": (COLORS.notice_info, COLORS.accent_text, "ⓘ"),
    "success": (COLORS.notice_success, SUCCESS, "✓"),
    "warning": (COLORS.notice_warning, COLORS.warning_text, "⚠"),
    "error": (COLORS.notice_error, DANGER, "⚠"),
}
# 自动收起的时间（毫秒）；错误一直显示，直到用户关闭或出现下一条提示。
TIMEOUTS = {"info": 6000, "success": 8000, "warning": 12000, "error": None}


class NoticeBar:
    def __init__(self, parent, *, before, font, bold_font, padding: tuple[int, int], gap: int) -> None:
        self.before = before
        self.gap = gap
        self.frame = tk.Frame(parent, padx=padding[0], pady=padding[1])
        self.icon = tk.Label(self.frame, font=bold_font)
        self.icon.pack(side="left", anchor="n", padx=(0, padding[0]))
        self.close = tk.Label(self.frame, text="✕", font=font, cursor="hand2", fg=MUTED)
        self.close.pack(side="right", anchor="n", padx=(padding[0], 0))
        self.close.bind("<Button-1>", lambda _event: self.hide())
        # 提示右侧的操作链接，如“打开目录”“查看队列”。
        self.action = tk.Label(self.frame, font=bold_font, cursor="hand2", fg=COLORS.accent_text)
        self.action.bind("<Button-1>", lambda _event: self._run_action())
        self.action.bind("<Enter>", lambda _event: self.action.configure(font=(*bold_font, "underline")))
        self.action.bind("<Leave>", lambda _event: self.action.configure(font=bold_font))
        self._action_command = None
        self.text = tk.Label(self.frame, font=font, fg=INK, justify="left", anchor="w")
        self.text.pack(side="left", fill="x", expand=True)
        # 按实际宽度换行，长提示（如多个地区的错误）折行显示。
        self.text.bind("<Configure>", lambda event: self.text.configure(wraplength=max(1, event.width)))
        self.level = ""
        self._job = None

    @property
    def visible(self) -> bool:
        return bool(self.frame.winfo_ismapped())

    def show(self, title: str, message: str = "", level: str = "warning", *, action=None, persistent: bool = False) -> None:
        """``action`` is ``(label, command)`` for a link on the right; ``persistent`` keeps the notice until it is
        closed or replaced, for results the user may look at later."""
        background, accent, icon = STYLES[level]
        for widget in (self.frame, self.icon, self.text, self.close, self.action):
            widget.configure(bg=background)
        self.icon.configure(text=icon, fg=accent)
        self.text.configure(text=tr("{0}：{1}", title, message) if message else title)
        self.level = level
        if action:
            label, self._action_command = action
            self.action.configure(text=label)
            self.action.pack(side="right", anchor="n", before=self.text)
        else:
            self._action_command = None
            self.action.pack_forget()
        if not self.frame.winfo_manager():
            self.frame.pack(fill="x", pady=(0, self.gap), before=self.before)
        self._cancel()
        timeout = None if persistent else TIMEOUTS[level]
        if timeout:
            self._job = self.frame.after(timeout, self.hide)

    def _run_action(self) -> None:
        command = self._action_command
        if command is not None:
            command()

    def hide(self) -> None:
        self._cancel()
        self.level = ""
        self.frame.pack_forget()

    def _cancel(self) -> None:
        if self._job is not None:
            self.frame.after_cancel(self._job)
            self._job = None


class NoticeMixin:
    def _notify(self, title: str, message: str = "", level: str = "warning", focus=None, *, action=None,
                persistent: bool = False) -> None:
        """Shows a message in the notice bar; ``focus`` is the field the user should fix next."""
        if action or persistent:
            self.notice.show(title, message, level, action=action, persistent=persistent)
        else:
            self.notice.show(title, message, level)
        if focus is not None:
            focus.focus_set()

    def _clear_notice(self) -> None:
        """Drops the notice once the user starts the next import, search or job, which makes it stale."""
        self.notice.hide()
