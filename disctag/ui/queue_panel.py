"""The queue tab in the left column: queued albums with their processing status."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

from ..i18n import tr
from ..jobs import CANCELLED, DONE, FAILED, PARTIAL, RUNNING
from ..rounded_panel import RoundedPanel
from .common import CARD, COLORS, MUTED, SUCCESS

if TYPE_CHECKING:
    from ..app import DiscTagApp

STATUS_TAGS = {RUNNING: "running", DONE: "done", PARTIAL: "problem", FAILED: "problem", CANCELLED: "cancelled"}


class QueuePanel:
    def __init__(self, parent, app: DiscTagApp):
        self.app = app
        px = app._px
        self.frame = ttk.Frame(parent, style="Card.TFrame")
        hint = ttk.Label(
            self.frame,
            text=tr("按顺序逐张处理。处理期间可以继续导入、校对下一张 CD 并加入队列。"),
            style="Muted.Card.TLabel",
            justify="left",
        )
        hint.pack(fill="x", pady=(0, px(6)))
        hint.bind("<Configure>", lambda event: hint.configure(wraplength=max(1, event.width)))

        table_panel = RoundedPanel(
            self.frame, padding=px(3), radius=px(7), inset=px(8), outline=COLORS.border, parent_background=CARD,
        )
        table_panel.pack(fill="both", expand=True)
        table = table_panel.content
        columns = ("status", "album", "format")
        self.tree = ttk.Treeview(table, columns=columns, show="headings", selectmode="browse", height=3)
        for key, text, width, anchor, stretch in (
            ("status", tr("状态"), 72, "center", False),
            ("album", tr("专辑"), 180, "w", True),
            ("format", tr("格式"), 82, "center", False),
        ):
            self.tree.heading(key, text=text)
            self.tree.column(key, width=px(width), anchor=anchor, stretch=stretch)
        self.tree.tag_configure("running", background=COLORS.selection)
        self.tree.tag_configure("done", foreground=SUCCESS)
        self.tree.tag_configure("problem", background=COLORS.warning_row, foreground=COLORS.warning_text)
        self.tree.tag_configure("cancelled", foreground=MUTED)
        scroll = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", lambda _event: self._update_buttons())
        self.empty_label = tk.Label(
            self.tree,
            text=tr("队列是空的。\n校对好一张 CD 后点“加入队列”，即可接着导入下一张。"),
            bg=CARD,
            fg=MUTED,
            font=(app.ui_font, 10),
            justify="center",
        )

        # 选中专辑的歌手、曲目数和处理说明（如失败原因）。
        self.detail = ttk.Label(self.frame, style="Muted.Card.TLabel", justify="left")
        self.detail.pack(fill="x", pady=(px(6), 0))
        self.detail.bind("<Configure>", lambda event: self.detail.configure(wraplength=max(1, event.width)))

        actions = ttk.Frame(self.frame, style="Card.TFrame")
        actions.pack(fill="x", pady=(px(8), 0))
        for column in range(3):
            actions.columnconfigure(column, weight=1, uniform="queue-actions")
        self.remove_button = ttk.Button(actions, text=tr("移除"), command=self._remove)
        self.remove_button.grid(row=0, column=0, sticky="ew", padx=(0, 4))
        self.retry_button = ttk.Button(actions, text=tr("重新排队"), command=self._retry)
        self.retry_button.grid(row=0, column=1, sticky="ew", padx=4)
        self.clear_button = ttk.Button(actions, text=tr("清除已结束"), command=self._clear_finished)
        self.clear_button.grid(row=0, column=2, sticky="ew", padx=(4, 0))
        self.start_button = ttk.Button(self.frame, text=tr("开始处理队列"), style="Accent.TButton", command=self._start)
        self.start_button.pack(fill="x", pady=(px(8), 0))
        self.refresh()

    def refresh(self) -> None:
        selection = self._selected_index()
        self.tree.delete(*self.tree.get_children())
        jobs = self.app.job_queue.jobs
        for index, job in enumerate(jobs):
            tag = STATUS_TAGS.get(job.status)
            self.tree.insert(
                "", "end", iid=str(index), values=(job.status_label, job.title, job.format_label), tags=(tag,) if tag else (),
            )
        if jobs:
            self.empty_label.place_forget()
        else:
            self.empty_label.place(relx=0.5, rely=0.55, anchor="center")
        if selection is not None and selection < len(jobs):
            self.tree.selection_set(str(selection))
        self._update_buttons()

    def _selected_index(self) -> int | None:
        selection = self.tree.selection()
        return int(selection[0]) if selection else None

    def _update_buttons(self) -> None:
        index = self._selected_index()
        jobs = self.app.job_queue.jobs
        job = jobs[index] if index is not None and index < len(jobs) else None
        if job is None:
            detail = ""
        elif job.message:
            detail = f"{job.artist} · {job.message}"
        else:
            detail = f"{job.artist} · {tr('{0} 首', len(job.sources))} · {job.status_label}"
        self.detail.configure(text=detail)
        self.remove_button.configure(state="normal" if job and job.status != RUNNING else "disabled")
        self.retry_button.configure(state="normal" if job and job.status in {PARTIAL, FAILED, CANCELLED} else "disabled")
        self.clear_button.configure(state="normal" if any(item.finished for item in jobs) else "disabled")
        can_start = not self.app.converting and not self.app.updating and self.app.job_queue.pending_count() > 0
        self.start_button.configure(state="normal" if can_start else "disabled")

    def _remove(self) -> None:
        index = self._selected_index()
        if index is not None and self.app.job_queue.remove(index):
            self.app._refresh_queue_view()

    def _retry(self) -> None:
        index = self._selected_index()
        if index is not None and self.app.job_queue.retry(index):
            self.app._refresh_queue_view()

    def _clear_finished(self) -> None:
        if self.app.job_queue.clear_finished():
            self.app._refresh_queue_view()

    def _start(self) -> None:
        if not self.app.updating:
            self.app._start_queue()
