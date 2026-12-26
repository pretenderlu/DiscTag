"""Dragging a folder, CUE or audio file onto the main window to import it (TkDND through tkinterdnd2)."""
from __future__ import annotations

import tkinter as tk

from ..i18n import tr
from .common import ACCENT, BACKGROUND, COLORS, INK, MUTED


def create_root() -> tk.Tk:
    """The main window. With tkinterdnd2 installed it also carries the drag-and-drop methods, which tkinterdnd2
    adds to ordinary widgets but not to ``tk.Tk`` itself."""
    try:
        from tkinterdnd2.TkinterDnD import DnDWrapper
    except ImportError:
        return tk.Tk()

    class DropRoot(tk.Tk, DnDWrapper):
        pass

    return DropRoot()


class DropMixin:
    drop_enabled = False
    drop_overlay: tk.Canvas | None = None

    def _enable_drop(self) -> None:
        """Registers the whole window as a drop target; without TkDND for this platform, dragging is simply off."""
        if not hasattr(type(self.root), "drop_target_register"):
            return
        try:
            from tkinterdnd2 import DND_FILES, TkinterDnD

            TkinterDnD.require(self.root)
            self.root.drop_target_register(DND_FILES)
        except (ImportError, RuntimeError, tk.TclError):
            return
        # 子控件没有单独注册，拖放时 TkDND 会向上找到主窗口，所以整个窗口都能接收。
        self.root.dnd_bind("<<DropEnter>>", self._drop_enter)
        self.root.dnd_bind("<<DropPosition>>", self._drop_position)
        self.root.dnd_bind("<<DropLeave>>", self._drop_leave)
        self.root.dnd_bind("<<Drop>>", self._dropped)
        self.drop_enabled = True

    def _drop_action(self) -> str:
        from tkinterdnd2 import COPY, REFUSE_DROP

        return REFUSE_DROP if self.updating else COPY

    def _drop_enter(self, event) -> str:
        action = self._drop_action()
        if action != "refuse_drop":
            self._show_drop_overlay()
        return action

    def _drop_position(self, _event) -> str:
        return self._drop_action()

    def _drop_leave(self, _event) -> str:
        self._hide_drop_overlay()
        return self._drop_action()

    def _dropped(self, event) -> str:
        self._hide_drop_overlay()
        action = self._drop_action()
        if action == "refuse_drop":
            return action
        paths = list(self.root.tk.splitlist(event.data))
        # 等拖放结束后再导入：导入时可能弹出选择 CUE 的对话框，不能卡住拖出文件的资源管理器或访达。
        self.root.after_idle(lambda: self._import_dropped(paths))
        return action

    def _show_drop_overlay(self) -> None:
        if self.drop_overlay is None:
            canvas = self.drop_overlay = tk.Canvas(self.root, highlightthickness=0, bd=0, bg=BACKGROUND)
            canvas.bind("<Configure>", lambda _event: self._draw_drop_overlay())
        self.drop_overlay.place(in_=self.body, x=0, y=0, relwidth=1, relheight=1)
        # Canvas 的 lift() 是图元操作，这里要把整个画布放到最上层。
        tk.Misc.tkraise(self.drop_overlay)
        self._draw_drop_overlay()

    def _draw_drop_overlay(self) -> None:
        canvas = self.drop_overlay
        if canvas is None:
            return
        canvas.delete("all")
        width, height = canvas.winfo_width(), canvas.winfo_height()
        margin = self._px(14)
        canvas.create_rectangle(
            margin, margin, width - margin, height - margin, outline=ACCENT, width=self._px(2), dash=(8, 6), fill=COLORS.drop_fill,
        )
        canvas.create_text(width / 2, height / 2 - self._px(14), text=tr("松开鼠标即可导入"), fill=INK,
                           font=(self.ui_semibold, 16))
        canvas.create_text(width / 2, height / 2 + self._px(18), text=tr("文件夹、CUE 文件或其中任意一个音轨都可以"),
                           fill=MUTED, font=(self.ui_font, 11))

    def _hide_drop_overlay(self) -> None:
        if self.drop_overlay is not None:
            self.drop_overlay.place_forget()
