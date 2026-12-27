"""Builds the main window widgets."""
from __future__ import annotations

import sys
import tkinter as tk
import webbrowser
from tkinter import ttk

from .. import __version__, i18n
from ..i18n import tr
from ..rounded_panel import RoundedPanel
from ..trash import trash_name
from .common import (
    ACCENT,
    BACKGROUND,
    CARD,
    COLORS,
    COVER_PLACEHOLDER,
    HEADER,
    MUTED,
    SOURCE_DISCOGS,
    SOURCE_ITUNES,
    SOURCE_MUSICBRAINZ,
    _cover_embed_labels,
    _cover_size_labels,
    _region_label,
    _region_labels,
    popup_menu,
    source_hint,
)
from .notice import NoticeBar
from .queue_panel import QueuePanel
from .tooltip import Tooltip


# 空曲目表提示放不下时依次隐藏的部分：音符、说明、按钮（标题栏里另有导入按钮），最后才是标题。
EMPTY_STATE_DROP_ORDER = (0, 2, 3, 1)


def empty_state_parts(heights: list[int], gaps: list[int], available: int) -> list[int]:
    """Indices of the empty-table guidance parts that fit in ``available`` pixels, top to bottom."""
    shown = list(range(len(heights)))
    for index in EMPTY_STATE_DROP_ORDER:
        if sum(heights[i] + (gaps[i] if position else 0) for position, i in enumerate(shown)) <= available:
            break
        shown.remove(index)
    return shown


class LayoutMixin:
    def _build_ui(self) -> None:
        self._build_header()
        body = self.body = ttk.Frame(self.root, padding=(self._px(14), self._px(10), self._px(14), self._px(6)))
        body.pack(fill="both", expand=True)
        content = ttk.Frame(body)
        content.pack(fill="both", expand=True)
        # 不需要用户做决定的提示显示在这里，代替弹窗。
        self.notice = NoticeBar(
            body,
            before=content,
            font=(self.ui_font, 10),
            bold_font=(self.ui_semibold, 11),
            padding=(self._px(12), self._px(6)),
            gap=self._px(8),
        )
        left_panel = RoundedPanel(content, padding=self._px(12), width=self._px(405), radius=self._px(10))
        left = left_panel.content
        left_panel.pack(side="left", fill="y", padx=(0, self._px(8)))
        left_panel.pack_propagate(False)
        right_panel = RoundedPanel(content, padding=self._px(12), radius=self._px(10))
        right = right_panel.content
        right_panel.pack(side="left", fill="both", expand=True)

        # 左栏分两页：搜索专辑和处理队列，标题即页签；队列放在这里，右侧曲目表的宽度不受影响。
        tabs = ttk.Frame(left, style="Card.TFrame")
        tabs.pack(fill="x", pady=(0, 6))
        self.page_tabs = {}
        for column, (page, text, command) in enumerate((
            ("search", tr("匹配专辑资料"), self._show_search_page),
            ("queue", self._queue_button_text(), self._show_queue_page),
        )):
            label = ttk.Label(tabs, text=text, style="Title.Card.TLabel", cursor="hand2")
            label.grid(row=0, column=column, sticky="w", padx=(0, self._px(18)))
            label.bind("<Button-1>", lambda _event, show=command: show())
            bar = tk.Frame(tabs, height=self._px(2), bg=ACCENT)
            bar.grid(row=1, column=column, sticky="ew", padx=(0, self._px(18)), pady=(self._px(2), 0))
            self.page_tabs[page] = (label, bar)
        search_page = self.search_page = ttk.Frame(left, style="Card.TFrame")
        search_page.pack(fill="both", expand=True)
        self.queue_panel = QueuePanel(left, self)
        self.left_page = "search"
        self._update_page_tabs()
        form = ttk.Frame(search_page, style="Card.TFrame")
        form.pack(fill="x")
        form.columnconfigure(1, weight=1)
        album_label = ttk.Label(form, text=tr("专辑名称"), style="Card.TLabel")
        self.album_entry = ttk.Entry(form, textvariable=self.album_var)
        artist_label = ttk.Label(form, text=tr("歌手名称"), style="Card.TLabel")
        artist_entry = self.artist_entry = ttk.Entry(form, textvariable=self.artist_var)
        source_label = ttk.Label(form, text=tr("曲库来源"), style="Card.TLabel")
        self.metadata_source_combo = ttk.Combobox(
            form,
            textvariable=self.metadata_source_var,
            values=(SOURCE_ITUNES, SOURCE_DISCOGS, SOURCE_MUSICBRAINZ),
            state="readonly",
        )
        self.metadata_source_combo.bind("<<ComboboxSelected>>", self._metadata_source_changed)
        token_label = ttk.Label(form, text=tr("Discogs 令牌"), style="Card.TLabel")
        token_link = ttk.Label(form, text=tr("申请令牌"), style="Card.TLabel", foreground=COLORS.link, cursor="hand2")
        token_link.bind("<Button-1>", lambda _event: webbrowser.open("https://www.discogs.com/settings/developers", new=2))
        token_link.bind("<Enter>", lambda _event: token_link.configure(font=(self.ui_font, 10, "underline")))
        token_link.bind("<Leave>", lambda _event: token_link.configure(font=(self.ui_font, 10)))
        self.discogs_token_entry = ttk.Entry(form, textvariable=self.discogs_token_var, show="●")
        region_label = ttk.Label(form, text=tr("iTunes 区域"), style="Card.TLabel")
        self.region_combo = ttk.Combobox(form, state="readonly", values=_region_labels())
        self.region_combo.set(_region_label(self.region_var.get()))
        self.region_combo.bind("<<ComboboxSelected>>", self._region_changed)
        # 标签与输入框同一行；每行为（标签，输入控件，行尾链接）。
        rows = (
            (album_label, self.album_entry, None),
            (artist_label, artist_entry, None),
            (source_label, self.metadata_source_combo, None),
            (token_label, self.discogs_token_entry, token_link),
            (region_label, self.region_combo, None),
        )
        for row, (label, field, link) in enumerate(rows):
            label.grid(row=row, column=0, sticky="w", padx=(0, self._px(10)), pady=(0, 6))
            field.grid(row=row, column=1, columnspan=1 if link else 2, sticky="ew", pady=(0, 6))
            if link is not None:
                link.grid(row=row, column=2, sticky="e", padx=(self._px(8), 0), pady=(0, 6))
        # 只在对应曲库下显示的行，由 _update_source_fields 切换。
        self.source_fields = {
            SOURCE_DISCOGS: (token_label, self.discogs_token_entry, token_link),
            SOURCE_ITUNES: (region_label, self.region_combo),
        }

        search_row = ttk.Frame(search_page, style="Card.TFrame")
        search_row.pack(fill="x", pady=(0, 8))
        for column in range(3):
            # 搜索按钮的文字随曲库来源变化（如“搜索 MusicBrainz”），给它更宽的一列。
            search_row.columnconfigure(column, weight=4 if column == 0 else 3, uniform="search-actions")
        self.search_button = ttk.Button(search_row, text=tr("搜索 iTunes"), style="Accent.TButton", command=self._search)
        self.search_button.grid(row=0, column=0, sticky="ew", padx=4)
        self.manual_button = ttk.Button(search_row, text=tr("手动模式"), command=self._manual_mode)
        self.manual_button.grid(row=0, column=1, sticky="ew", padx=4)
        self.clear_button = ttk.Button(search_row, text=tr("清除"), command=self._clear_album)
        self.clear_button.grid(row=0, column=2, sticky="ew", padx=4)
        self._metadata_source_changed()

        caption_row = ttk.Frame(search_page, style="Card.TFrame")
        caption_row.pack(fill="x", pady=(0, 5))
        ttk.Label(caption_row, text=tr("搜索结果 · 选择后自动载入曲目"), style="Muted.Card.TLabel").pack(side="left")
        self._info_badge(caption_row, lambda: source_hint(self.metadata_source_var.get())).pack(side="right")
        results_panel = RoundedPanel(
            search_page,
            padding=self._px(3),
            height=self._px(140),
            radius=self._px(7),
            inset=self._px(8),
            outline=COLORS.border,
            parent_background=CARD,
        )
        results_frame = results_panel.content
        results_panel.pack(fill="both", expand=True)
        columns = ("region", "album", "artist")
        self.results_tree = ttk.Treeview(results_frame, columns=columns, show="headings", selectmode="browse", height=3)
        self.results_tree.heading("region", text=tr("地区"))
        self.results_tree.heading("album", text=tr("专辑"))
        self.results_tree.heading("artist", text=tr("歌手"))
        self.results_tree.column("region", width=self._px(60), anchor="center", stretch=False)
        self.results_tree.column("album", width=self._px(150))
        self.results_tree.column("artist", width=self._px(115))
        result_scroll = ttk.Scrollbar(results_frame, orient="vertical", command=self.results_tree.yview)
        self.results_tree.configure(yscrollcommand=result_scroll.set)
        self.results_tree.pack(side="left", fill="both", expand=True)
        result_scroll.pack(side="right", fill="y")
        self.results_tree.bind("<<TreeviewSelect>>", self._album_selected)

        album_top = ttk.Frame(right, style="Card.TFrame")
        album_top.pack(fill="x", pady=(0, 6))
        cover_column = ttk.Frame(album_top, style="Card.TFrame")
        cover_column.pack(side="left", padx=(0, self._px(18)))
        width, height = COVER_PLACEHOLDER
        self.cover_label = tk.Label(cover_column, text=tr("专辑封面"), width=width, height=height, bg=COLORS.placeholder, fg=MUTED, font=(self.cjk_font, 11))
        self.cover_label.pack()
        ttk.Label(cover_column, textvariable=self.cover_info_var, style="Muted.Card.TLabel").pack(pady=(2, 0))
        details = ttk.Frame(album_top, style="Card.TFrame")
        details.pack(side="left", fill="both", expand=True)
        ttk.Label(details, text=tr("校对并处理"), style="Title.Card.TLabel").pack(anchor="w", pady=(0, 3))
        ttk.Label(details, textvariable=self.album_info_var, style="Muted.Card.TLabel").pack(anchor="w", pady=(0, 4))
        fields = ttk.Frame(details, style="Card.TFrame")
        fields.pack(fill="x")
        ttk.Label(fields, text=tr("专辑歌手"), style="Card.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Entry(fields, textvariable=self.album_artist_var).grid(row=1, column=0, sticky="ew", padx=(0, 8))
        ttk.Label(fields, text=tr("发行日期"), style="Card.TLabel").grid(row=0, column=1, sticky="w")
        ttk.Entry(fields, textvariable=self.date_var, width=13).grid(row=1, column=1, sticky="ew", padx=(0, 8))
        ttk.Label(fields, text=tr("流派"), style="Card.TLabel").grid(row=0, column=2, sticky="w")
        ttk.Entry(fields, textvariable=self.genre_var, width=12).grid(row=1, column=2, sticky="ew")
        fields.columnconfigure(0, weight=1)
        cover_row = ttk.Frame(details, style="Card.TFrame")
        cover_row.pack(fill="x", pady=(5, 0))
        ttk.Label(cover_row, text=tr("封面分辨率"), style="Card.TLabel").pack(side="left", padx=(0, 6))
        self.cover_size_combo = ttk.Combobox(
            cover_row,
            textvariable=self.cover_size_var,
            values=_cover_size_labels(),
            state="readonly",
            width=10,
        )
        self.cover_size_combo.pack(side="left")
        self.cover_size_combo.bind("<<ComboboxSelected>>", self._cover_size_changed)
        ttk.Label(cover_row, text=tr("嵌入选项"), style="Card.TLabel").pack(side="left", padx=(8, 6))
        self.cover_embed_combo = ttk.Combobox(
            cover_row,
            textvariable=self.cover_embed_var,
            values=_cover_embed_labels(),
            state="readonly",
            width=10,
        )
        self.cover_embed_combo.pack(side="left")
        ttk.Button(cover_row, text=tr("本地封面"), command=self._choose_cover).pack(side="left", padx=(8, 0))
        self._info_badge(cover_row, tr("封面分辨率决定 cover.jpg 的尺寸；嵌入选项决定写进音频文件的封面")).pack(side="left", padx=(self._px(8), 0))

        track_tools = ttk.Frame(right, style="Card.TFrame")
        track_tools.pack(fill="x", pady=(0, 4))
        # 只占按钮剩下的宽度并按实际宽度换行；否则较长的说明（如英文界面）会把右侧按钮挤出窗口。
        match_label = ttk.Label(track_tools, textvariable=self.match_var, style="Match.Card.TLabel", width=1, justify="left")
        match_label.pack(side="left", fill="x", expand=True)
        match_label.bind("<Configure>", lambda event: match_label.configure(wraplength=max(1, event.width)))
        self.align_button = ttk.Button(track_tools, text=tr("时长匹配"), command=self._smart_match_missing)
        self.insert_button = ttk.Button(track_tools, text=tr("插入缺曲"), command=self._insert_missing_track)
        self.up_button = ttk.Button(track_tools, text=tr("上移"), width=6, command=lambda: self._move_source(-1))
        self.up_button.pack(side="left", padx=2)
        ttk.Button(track_tools, text=tr("下移"), width=6, command=lambda: self._move_source(1)).pack(side="left", padx=2)
        ttk.Button(track_tools, text=tr("编辑曲目"), width=9, command=self._edit_track).pack(side="left", padx=2)
        self.undo_button = ttk.Button(track_tools, text=tr("撤销"), width=6, command=self._undo, state="disabled")
        self.undo_button.pack(side="left", padx=(2, 0))
        # 提示内容随自定义快捷键变化，每次显示时重新生成。
        self._info_badge(track_tools, self._track_hint_text).pack(side="left", padx=(self._px(8), 0))

        tracks_panel = RoundedPanel(
            right,
            padding=self._px(3),
            radius=self._px(7),
            inset=self._px(8),
            outline=COLORS.border,
            parent_background=CARD,
        )
        tracks_frame = tracks_panel.content
        tracks_panel.pack(fill="both", expand=True)
        track_columns = ("preview", "number", "source", "title", "artist", "duration", "status")
        self.tracks_tree = ttk.Treeview(tracks_frame, columns=track_columns, show="headings", selectmode="browse", height=5)
        headings = {"preview": tr("试听"), "number": tr("曲序"), "source": tr("本地音轨"), "title": tr("写入的歌曲名"), "artist": tr("歌手"), "duration": tr("时长"), "status": tr("核对")}
        for key, value in headings.items():
            self.tracks_tree.heading(key, text=value)
        self.tracks_tree.column("preview", width=self._px(48), anchor="center", stretch=False)
        self.tracks_tree.column("number", width=self._px(48), anchor="center", stretch=False)
        self.tracks_tree.column("source", width=self._px(150))
        self.tracks_tree.column("title", width=self._px(190))
        self.tracks_tree.column("artist", width=self._px(125))
        self.tracks_tree.column("duration", width=self._px(58), anchor="center", stretch=False)
        self.tracks_tree.column("status", width=self._px(96), anchor="w", stretch=False)
        self.tracks_tree.tag_configure("playing", background=COLORS.selection, foreground=COLORS.accent_text)
        self.tracks_tree.tag_configure("manual", background=COLORS.manual_row, foreground=COLORS.accent_text)
        self.tracks_tree.tag_configure("auto-manual", background=COLORS.warning_row, foreground=COLORS.warning_text)
        self.tracks_tree.tag_configure("duration-warning", background=COLORS.mismatch_row)
        track_scroll = ttk.Scrollbar(
            tracks_frame, orient="vertical", command=lambda *args: (self._finish_cell_edit(), self.tracks_tree.yview(*args))
        )
        self.tracks_tree.configure(yscrollcommand=track_scroll.set)
        self.tracks_tree.pack(side="left", fill="both", expand=True)
        track_scroll.pack(side="right", fill="y")
        self.tracks_tree.bind("<Button-1>", self._track_clicked)
        self._build_empty_state(tracks_frame)
        self.tracks_tree.bind("<Double-1>", self._track_double_clicked)
        # 右键菜单：编辑、删除手动曲目、撤销；macOS 的触控板右键为 Button-2 或 Control+单击。
        for sequence in ("<Button-3>",) if sys.platform != "darwin" else ("<Button-2>", "<Control-Button-1>"):
            self.tracks_tree.bind(sequence, self._show_track_menu)
        # 滚动或改变大小时行的位置会变，先结束正在进行的单元格编辑。
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>", "<Configure>"):
            self.tracks_tree.bind(sequence, lambda _event: self._finish_cell_edit(), add="+")
        # 可自定义的快捷键：曲目表上的处理器先于 Treeview 自带的按键处理执行。
        self.tracks_tree.bind("<KeyPress>", self._on_table_key)
        self.root.bind("<KeyPress>", self._on_global_key)
        # 撤销 / 重做是通用约定，不放进可自定义的快捷键；焦点在输入框里时交给输入框。
        primary = "Command" if sys.platform == "darwin" else "Control"
        for key in ("z", "Z"):
            self.root.bind(f"<{primary}-{key}>", self._undo_key)
        if sys.platform != "darwin":
            for key in ("y", "Y"):
                self.root.bind(f"<Control-{key}>", self._redo_key)

        output_panel = RoundedPanel(body, padding=self._px(9), radius=self._px(10), fit_height=True)
        output_card = output_panel.content
        output_panel.pack(side="bottom", fill="x", pady=(self._px(8), self._px(4)))
        output_row = ttk.Frame(output_card, style="Card.TFrame")
        output_row.pack(fill="x")
        ttk.Label(output_row, text=tr("输出目录"), style="Card.TLabel").pack(side="left", padx=(0, 8))
        ttk.Entry(output_row, textvariable=self.output_var).pack(side="left", fill="x", expand=True)
        ttk.Checkbutton(
            output_row,
            text=tr("完成后将源文件移到{0}", trash_name()),
            variable=self.trash_sources_var,
            command=self._trash_sources_toggled,
        ).pack(side="left", padx=(self._px(12), self._px(4)))
        ttk.Button(output_row, text=tr("浏览"), command=self._choose_output).pack(side="left", padx=(8, 0))
        ttk.Button(output_row, text=tr("打开目录"), command=self._open_output).pack(side="left", padx=(6, 0))
        action_row = ttk.Frame(output_card, style="Card.TFrame")
        action_row.pack(fill="x", pady=(6, 0))
        ttk.Radiobutton(action_row, text=tr("WAV"), value="wav", variable=self.format_var, command=self._format_changed).pack(side="left")
        ttk.Radiobutton(action_row, text=tr("FLAC 无损"), value="flac", variable=self.format_var, command=self._format_changed).pack(side="left", padx=(12, 0))
        ttk.Radiobutton(action_row, text="MP3", value="mp3", variable=self.format_var, command=self._format_changed).pack(side="left", padx=(12, 8))
        self.quality_combo = ttk.Combobox(action_row, textvariable=self.quality_var, values=("320 kbps", "V0"), state="readonly", width=10)
        self.quality_combo.pack(side="left")
        self.progress = ttk.Progressbar(action_row, variable=self.progress_var, maximum=1)
        self.progress.pack(side="left", fill="x", expand=True, padx=18)
        self.convert_button = ttk.Button(action_row, text=tr("开始处理"), style="Convert.TButton", command=self._convert)
        self.convert_button.pack(side="right")
        self.enqueue_button = ttk.Button(action_row, text=tr("加入队列"), command=self._add_to_queue)
        self.enqueue_button.pack(side="right", padx=(0, self._px(8)))
        self._format_changed()

        status_bar = ttk.Frame(self.root)
        status_bar.pack(side="bottom", fill="x")
        status = ttk.Label(status_bar, textvariable=self.status_var, padding=(self._px(14), 0, self._px(12), self._px(4)), anchor="w")
        status.pack(side="left", fill="x", expand=True)
        version_frame = tk.Frame(status_bar, bg=BACKGROUND)
        version_frame.pack(side="right", padx=(self._px(12), self._px(14)))
        self.github_link = tk.Label(
            version_frame,
            text=f"GitHub  ·  v{__version__}",
            bg=BACKGROUND,
            fg=COLORS.link,
            font=(self.ui_font, 10),
            cursor="hand2",
            padx=0,
            pady=self._px(3),
        )
        self.language_link = tk.Label(
            version_frame,
            text="English" if i18n.language() == "zh" else "中文",
            bg=BACKGROUND,
            fg=COLORS.link,
            font=(self.ui_font, 10),
            cursor="hand2",
            padx=0,
            pady=self._px(3),
        )
        self.language_link.pack(side="left", padx=(0, self._px(14)))
        self.shortcut_link = tk.Label(
            version_frame,
            text=tr("快捷键"),
            bg=BACKGROUND,
            fg=COLORS.link,
            font=(self.ui_font, 10),
            cursor="hand2",
            padx=0,
            pady=self._px(3),
        )
        self.shortcut_link.pack(side="left", padx=(0, self._px(14)), before=self.language_link)
        self.shortcut_link.bind("<Button-1>", lambda _event: self._show_shortcuts())
        self.appearance_link = tk.Label(
            version_frame,
            text=tr("外观"),
            bg=BACKGROUND,
            fg=COLORS.link,
            font=(self.ui_font, 10),
            cursor="hand2",
            padx=0,
            pady=self._px(3),
        )
        self.appearance_link.pack(side="left", padx=(0, self._px(14)), before=self.language_link)
        self.appearance_var = tk.StringVar(value=self.appearance_setting)
        self.appearance_menu = popup_menu(self.root)
        for setting, label in (("auto", tr("跟随系统")), ("light", tr("浅色")), ("dark", tr("深色"))):
            self.appearance_menu.add_radiobutton(
                label=label,
                value=setting,
                variable=self.appearance_var,
                command=lambda: self._set_appearance(self.appearance_var.get()),
            )
        self.appearance_link.bind(
            "<Button-1>", lambda event: self.appearance_menu.tk_popup(event.x_root, event.y_root)
        )
        self.language_link.bind("<Button-1>", lambda _event: self._switch_language())
        self.github_link.pack(side="left")
        self.update_dot = tk.Label(
            version_frame,
            text="●",
            bg=BACKGROUND,
            fg=COLORS.update_dot,
            font=(self.ui_font, 9),
            cursor="hand2",
            padx=0,
        )
        self.github_link.bind("<Button-1>", lambda _event: self._open_latest_release())
        self.update_dot.bind("<Button-1>", lambda _event: self._open_latest_release())
        self._update_empty_state()

    def _build_header(self) -> None:
        header = tk.Frame(self.root, bg=HEADER, height=self._px(52))
        header.pack(fill="x")
        header.pack_propagate(False)
        header_content = tk.Frame(header, bg=HEADER)
        header_content.pack(fill="both", expand=True, padx=self._px(18), pady=self._px(7))
        if hasattr(self, "header_icon"):
            self.header_icon_label = tk.Label(header_content, image=self.header_icon, bg=HEADER)
            self.header_icon_label.pack(side="left", padx=(0, self._px(10)))
            self.header_icon_label.bind("<Button-1>", self._icon_clicked)
        tk.Label(header_content, text="DiscTag", bg=HEADER, fg=COLORS.header_text, font=(self.ui_semibold, 16)).pack(side="left")
        # 先于导入按钮和来源放置：窗口变窄时格式说明保持完整，被截断的是来源路径。
        tk.Label(
            header_content,
            text="WAV / FLAC / APE / CUE  →  WAV / FLAC / MP3",
            bg=HEADER,
            fg=COLORS.header_accent,
            font=(self.ui_semibold, 10),
        ).pack(side="right")
        ttk.Button(header_content, text=tr("选择音轨文件夹"), style="Header.TButton", command=self._import_wav).pack(
            side="left", padx=(self._px(22), self._px(12))
        )
        source_label = tk.Label(
            header_content,
            textvariable=self.source_var,
            bg=HEADER,
            fg=COLORS.header_muted,
            font=(self.ui_font, 10),
            anchor="w",
        )
        # 右侧留出间距，路径过长时不贴住格式说明；悬停可看完整路径。
        source_label.pack(side="left", fill="x", expand=True, padx=(0, self._px(20)))
        Tooltip(source_label, self.source_var.get, font=(self.ui_font, 10), wraplength=self._px(520), padding=(self._px(10), self._px(6)))

    def _build_empty_state(self, parent) -> None:
        """Guidance shown over the empty track table before the first import."""
        empty = self.empty_state = ttk.Frame(parent, style="Card.TFrame")
        icon = tk.Label(empty, text="♪", bg=CARD, fg=ACCENT, font=(self.ui_semibold, 30))
        title = ttk.Label(
            empty,
            text=tr("把 CD 音轨文件夹拖到这里") if self.drop_enabled else tr("导入一张 CD 开始"),
            style="Title.Card.TLabel",
            justify="center",
        )
        hint = ttk.Label(
            empty,
            text=tr("支持 WAV、FLAC、APE 单曲和 CUE 整轨；文件里有专辑资料时会自动搜索曲库。"),
            style="Muted.Card.TLabel",
            justify="center",
        )
        button = ttk.Button(empty, text=tr("选择音轨文件夹"), style="Accent.TButton", command=self._import_wav)
        # 自上而下的各部分，以及与上一个可见部分之间的间距。
        self.empty_state_parts = ((icon, 0), (title, self._px(2)), (hint, self._px(4)), (button, self._px(12)))
        self.empty_state_shown: list[int] | None = None
        self.tracks_tree.bind("<Configure>", lambda _event: self._update_empty_state(), add="+")

    def _update_empty_state(self) -> None:
        empty = getattr(self, "empty_state", None)
        if empty is None:
            return
        if self.sources or (self.album and self.album.tracks):
            empty.place_forget()
            return
        self._fit_empty_state()

    def _fit_empty_state(self) -> None:
        """Centres the guidance in the table body below the header, dropping parts that do not fit."""
        tree, empty = self.tracks_tree, self.empty_state
        heading = self._tree_heading_height()
        margin = self._px(4)
        wrap = max(self._px(120), min(self._px(420), tree.winfo_width() - 2 * margin))
        parts = self.empty_state_parts
        for widget, _gap in parts[1:3]:
            widget.configure(wraplength=wrap)
        shown = empty_state_parts(
            [widget.winfo_reqheight() for widget, _gap in parts],
            [gap for _widget, gap in parts],
            tree.winfo_height() - heading - 2 * margin,
        )
        if shown != self.empty_state_shown:
            # 拖动窗口边缘时会连续触发，只在可见部分变化时重新排列。
            self.empty_state_shown = shown
            for widget, _gap in parts:
                widget.pack_forget()
            for position, index in enumerate(shown):
                widget, gap = parts[index]
                widget.pack(pady=(gap if position else 0, 0))
        if shown:
            # rely 0.5 加上表头高度的一半，正好是表头下方内容区的中心。
            empty.place(in_=tree, relx=0.5, rely=0.5, y=heading // 2, anchor="center")
        else:
            empty.place_forget()

    def _tree_heading_height(self) -> int:
        """Height of the track table header, found by asking the table which region each row of pixels is in."""
        tree = self.tracks_tree
        x, low, high = self._px(8), 0, tree.winfo_height()
        if high <= 1 or tree.identify_region(x, 0) != "heading":
            return 0
        while low + 1 < high:
            middle = (low + high) // 2
            if tree.identify_region(x, middle) == "heading":
                low = middle
            else:
                high = middle
        return high

    def _show_search_page(self) -> None:
        self._show_left_page("search")

    def _show_queue_page(self) -> None:
        self._show_left_page("queue")

    def _show_queue(self) -> None:
        """The “show queue” shortcut: switches the left column to the queue, or back to the search."""
        self._show_left_page("search" if self.left_page == "queue" else "queue")

    def _show_left_page(self, page: str) -> None:
        if page == self.left_page:
            return
        self.left_page = page
        if page == "queue":
            self.search_page.pack_forget()
            self.queue_panel.frame.pack(fill="both", expand=True)
            self.queue_panel.refresh()
        else:
            self.queue_panel.frame.pack_forget()
            self.search_page.pack(fill="both", expand=True)
        self._update_page_tabs()

    def _update_page_tabs(self) -> None:
        for page, (label, bar) in self.page_tabs.items():
            active = page == self.left_page
            label.configure(style="Title.Card.TLabel" if active else "Tab.Card.TLabel")
            bar.configure(bg=ACCENT if active else CARD)

    def _info_badge(self, parent, text) -> ttk.Label:
        """An ⓘ that shows a hint while hovered or after a click; ``text`` may be a callable."""
        badge = ttk.Label(parent, text="ⓘ", style="Info.Card.TLabel", cursor="hand2")
        Tooltip(badge, text, font=(self.ui_font, 10), wraplength=self._px(360), padding=(self._px(10), self._px(6)))
        return badge

    def _update_source_fields(self) -> None:
        """Shows the Discogs token row or the iTunes region row, matching the metadata source."""
        source = self.metadata_source_var.get()
        if source not in (SOURCE_DISCOGS, SOURCE_MUSICBRAINZ):
            source = SOURCE_ITUNES
        for owner, widgets in getattr(self, "source_fields", {}).items():
            for widget in widgets:
                if owner == source:
                    widget.grid()
                else:
                    widget.grid_remove()
