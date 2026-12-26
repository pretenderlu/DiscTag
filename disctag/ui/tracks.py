"""Importing track files, the track table, preview playback and track editing."""
from __future__ import annotations

import copy
import os
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .. import shortcuts
from ..audio import (
    AudioError,
    audio_info,
    natural_key,
    read_album_tags,
    source_duration,
)
from ..cue import IMAGE_EXTENSIONS, CueError, cue_sources, cue_toc, is_image_cue, parse_cue
from ..editing import (
    MANUAL_ORIGINS,
    EditError,
    album_info_text,
    can_insert,
    default_insert_position,
    delete_manual_track,
    duration_mismatch,
    edit_track_field,
    fill_missing_by_duration,
    insert_manual_track,
    manual_tracks,
    match_status,
    source_title,
    track_label,
    track_status,
)
from ..i18n import tr
from ..models import AlbumMetadata
from ..sources import FRAMES_PER_SECOND, SourceTrack
from .common import (
    CARD,
    SOURCE_DISCOGS,
    SOURCE_MUSICBRAINZ,
    _duration,
    popup_menu,
    style_dialog,
)

# 可在表格内直接修改的列。
EDITABLE_FIELDS = {"#4": "title", "#5": "artist"}


class TracksMixin:
    def _import_wav(self) -> None:
        if self.updating:
            return
        selected = filedialog.askdirectory(title=tr("选择包含音轨文件或 CUE 整轨的文件夹"))
        if selected:
            self._import_directory(Path(selected))

    def _import_dropped(self, paths: list[str]) -> None:
        """Imports what was dragged onto the window: a folder, a CUE, or any audio file inside the folder to import."""
        if self.updating or not paths:
            return
        path = Path(paths[0])
        if len(paths) > 1:
            self._notify(tr("一次只能导入一张 CD"), tr("已导入第一项：{0}", path.name), "info")
        if path.is_dir():
            self._import_directory(path)
        elif path.suffix.lower() == ".cue":
            self._import_directory(path.parent, cue=path)
        elif path.suffix.lower() in IMAGE_EXTENSIONS:
            self._import_directory(path.parent)
        else:
            self._notify(tr("无法导入"), tr("请拖入装有音轨的文件夹、CUE 文件或 WAV / FLAC / APE 音轨。"))

    def _import_directory(self, directory: Path, cue: Path | None = None) -> None:
        """Imports a folder; ``cue`` picks one CUE image directly instead of asking when the folder has several."""
        if self.updating:
            return
        if cue is not None:
            try:
                sheet = parse_cue(cue)
            except CueError as exc:
                self._notify(tr("无法读取 CUE"), str(exc), "error")
                return
            if is_image_cue(sheet):
                self._import_cue(cue, sheet)
                return
            # 每首一个文件的 CUE：照常导入同一文件夹中的音轨。
        try:
            entries = [path for path in directory.iterdir() if path.is_file()]
        except OSError as exc:
            self._notify(tr("无法读取文件夹"), str(exc), "error")
            return
        files = [path for path in entries if path.suffix.lower() in IMAGE_EXTENSIONS]
        by_stem: dict[str, Path] = {}
        for path in files:
            stem = path.stem.casefold()
            existing = by_stem.get(stem)
            if existing is None or IMAGE_EXTENSIONS.index(path.suffix.lower()) < IMAGE_EXTENSIONS.index(
                existing.suffix.lower()
            ):
                by_stem[stem] = path
        files = sorted(by_stem.values(), key=natural_key)
        sheets = []
        cue_error: CueError | None = None
        for cue_path in sorted((path for path in entries if path.suffix.lower() == ".cue"), key=natural_key):
            try:
                sheet = parse_cue(cue_path)
            except CueError as exc:
                cue_error = cue_error or exc
                continue
            if is_image_cue(sheet):
                sheets.append((cue_path, sheet))
        if len(sheets) > 1:
            chosen = filedialog.askopenfilename(
                initialdir=str(directory), filetypes=[("CUE", "*.cue")], title=tr("选择要导入的 CUE 文件"), parent=self.root
            )
            if not chosen:
                return
            chosen_key = os.path.normcase(os.path.abspath(chosen))
            matches = [item for item in sheets if os.path.normcase(os.path.abspath(item[0])) == chosen_key]
            if not matches:
                try:
                    sheet = parse_cue(Path(chosen))
                except CueError as exc:
                    self._notify(tr("无法读取 CUE"), str(exc), "error")
                    return
                if not is_image_cue(sheet):
                    self._notify(tr("不是 CUE 整轨"), tr("所选 CUE 每首曲目对应一个文件，请直接导入这些音轨文件。"))
                    return
                matches = [(Path(chosen), sheet)]
            sheets = matches
        if sheets:
            self._import_cue(*sheets[0])
            return
        if not files:
            if cue_error is not None:
                self._notify(tr("无法读取 CUE"), str(cue_error), "error")
            else:
                self._notify(tr("没有音轨文件"), tr("所选文件夹中没有找到 WAV、FLAC、APE 音轨或 CUE 整轨。"))
            return
        sources = [SourceTrack(path) for path in files]
        self._replace_sources(sources, None)
        tags = read_album_tags(files[0])
        self._fill_album_fields(tags["album"], tags["artist"], tags["date"], tags["genre"])
        self.source_var.set(tr("{0}  ·  {1} 首", directory, len(files)))
        self._refresh_tracks()
        self.status_var.set(tr("已导入 {0} 个音轨文件", len(files)))
        self._warn_wav_decoding()
        self._auto_search(bool(tags["album"]))

    def _import_cue(self, cue_path: Path, sheet) -> None:
        sources = cue_sources(sheet, cue_path)
        toc = None
        image_paths = {source.key()[0] for source in sources}
        if len(image_paths) == 1:
            try:
                sample_rate, _bits, length = audio_info(sources[0].path)
            except AudioError:
                length = 0
            if length > 0:
                toc = cue_toc(sources, round(length * FRAMES_PER_SECOND))
        self._replace_sources(sources, toc)
        self._fill_album_fields(sheet.title, sheet.performer, sheet.date, sheet.genre)
        self.source_var.set(tr("{0}  ·  CUE 整轨 · {1} 首", cue_path.name, len(sources)))
        self._refresh_tracks()
        self.status_var.set(tr("已导入 CUE 整轨：{0} 首", len(sources)))
        self._warn_wav_decoding()
        self._auto_search(bool(sheet.title.strip()))

    def _fill_album_fields(self, album: str, artist: str, date: str, genre: str) -> None:
        """Copies album details found in the imported files (CUE or tags) into the search fields."""
        for variable, value in ((self.album_var, album), (self.artist_var, artist), (self.date_var, date), (self.genre_var, genre)):
            if value.strip():
                variable.set(value.strip())

    def _auto_search(self, imported_title: bool) -> None:
        """Searches right after an import when there is something to search for, so the user only has to confirm.

        That is an album name found in the files, or MusicBrainz with no name, which identifies the disc by
        track durations. A name left over from the previous CD is not searched, since it would match the wrong album.
        """
        source = self.metadata_source_var.get()
        if self.updating or (source == SOURCE_DISCOGS and not self.discogs_token_var.get().strip()):
            return
        if imported_title or (source == SOURCE_MUSICBRAINZ and not self.album_var.get().strip()):
            self._search()

    def _warn_wav_decoding(self) -> None:
        if self.format_var.get() == "wav" and any(source.path.suffix.lower() != ".wav" for source in self.sources):
            self._format_changed()

    def _replace_sources(self, sources: list[SourceTrack], toc: str | None) -> None:
        """Swaps in a newly imported set of tracks and resets everything that belonged to the old one."""
        self.preview.stop()
        self._clear_notice()
        # 导入后会自动搜索，左栏回到搜索页以便看到结果。
        self._show_search_page()
        self._invalidate_metadata_requests()
        self._reset_history()
        self.sources = sources
        self.cue_toc = toc
        self.source_durations = {source: source_duration(source) for source in sources}
        if self.result_markers:
            # 时长标记针对上一批音轨，换了音轨后不再成立。
            self.result_markers = {}
            selection = self.results_tree.selection()
            self._show_results()
            if selection:
                self.results_tree.selection_set(selection)
        self.album = None
        self.loaded_result_iid = None
        self.album_region = ""
        self.metadata_dirty = False
        self.cover_data = None
        self.album_info_var.set(tr("搜索并选择专辑，或进入手动模式"))
        self._clear_cover()

    def _source_duration(self, source: SourceTrack) -> float | None:
        if source not in self.source_durations:
            self.source_durations[source] = source_duration(source)
        return self.source_durations[source]

    def _manual_mode(self) -> None:
        if self.updating:
            return
        if not self.sources:
            self._notify(tr("请先导入音轨"), tr("手动模式需要本地音轨文件来建立曲目列表。"))
            return
        if not self.album_var.get().strip():
            self._notify(tr("缺少专辑名称"), tr("请先填写专辑名称。"), focus=self.album_entry)
            return
        if self.album and self.metadata_dirty:
            replace = messagebox.askyesno(tr("进入手动模式"), tr("这会覆盖当前的在线匹配和手动补曲，是否继续？"), parent=self.root)
            if not replace:
                return
        self._invalidate_metadata_requests()
        artist = self.artist_var.get().strip() or self.album_artist_var.get().strip() or tr("未知歌手")
        tracks = manual_tracks(self.sources, artist)
        self.album = AlbumMetadata(
            title=self.album_var.get().strip(),
            artist=artist,
            album_artist=self.album_artist_var.get().strip() or artist,
            release_date=self.date_var.get().strip(),
            genre=self.genre_var.get().strip(),
            tracks=tracks,
        )
        self.album_region = ""
        self.loaded_result_iid = None
        self.metadata_dirty = True
        self.album_artist_var.set(self.album.album_artist)
        self._reset_history()
        self._update_album_info()
        self._refresh_tracks()
        self.status_var.set(tr("手动资料已建立，双击歌曲名或歌手即可逐首修改"))

    def _update_album_info(self) -> None:
        if not self.album:
            return
        self.album_info_var.set(album_info_text(self.album, self.album_region))

    def _refresh_tracks(self) -> None:
        # 行会全部重建，正在编辑的单元格不再对应原来的行。
        self._cancel_cell_edit()
        self.tracks_tree.delete(*self.tracks_tree.get_children())
        tracks = self.album.tracks if self.album else []
        count = max(len(self.sources), len(tracks))
        duration_warnings = 0
        for index in range(count):
            source = self.sources[index] if index < len(self.sources) else None
            track = tracks[index] if index < len(tracks) else None
            number = track_label(track, index)
            title = track.title if track else (source_title(source) if source else "—")
            artist = track.artist if track else ((source.performer or self.artist_var.get()) if source else "—")
            local_duration = self._source_duration(source) if source else None
            duration = _duration(local_duration * 1000) if local_duration is not None else (_duration(track.duration_ms) if track else "—")
            mismatch = duration_mismatch(local_duration, track)
            if mismatch:
                duration_warnings += 1
            if track and track.origin in MANUAL_ORIGINS:
                tag = track.origin
            else:
                tag = "duration-warning" if mismatch else ""
            status = track_status(local_duration, track, source is not None, self.album is not None)
            is_playing = bool(source and self.preview.playing and self.preview.path == source)
            tags = (["playing"] if is_playing else []) + ([tag] if tag else [])
            # 没有本地音轨的行（在线曲目多于本地音轨）无法试听，不显示播放图标。
            preview_icon = ("■" if is_playing else "▶") if source else ""
            self.tracks_tree.insert(
                "", "end", iid=str(index),
                values=(preview_icon, number, source.name if source else "—", title, artist, duration, status), tags=tags,
            )
        if can_insert(self.album, len(self.sources)):
            self.insert_button.pack(side="left", padx=2, before=self.up_button)
            self.align_button.pack(side="left", padx=2, before=self.insert_button)
        else:
            self.align_button.pack_forget()
            self.insert_button.pack_forget()
        self.match_var.set(match_status(len(self.sources), self.album, duration_warnings))
        self._update_undo_button()
        self._update_empty_state()

    def _select_track(self, index: int) -> None:
        iid = str(index)
        if self.tracks_tree.exists(iid):
            self.tracks_tree.selection_set(iid)
            self.tracks_tree.focus(iid)
            self.tracks_tree.see(iid)

    def _track_clicked(self, event) -> str | None:
        if self.tracks_tree.identify_region(event.x, event.y) != "cell":
            return None
        if self.tracks_tree.identify_column(event.x) != "#1":
            return None
        row = self.tracks_tree.identify_row(event.y)
        if not row:
            return None
        self.tracks_tree.selection_set(row)
        self._toggle_playback(int(row))
        return "break"

    def _toggle_playback(self, index: int) -> None:
        if not 0 <= index < len(self.sources):
            return
        try:
            self.preview.toggle(self.sources[index])
        except RuntimeError as exc:
            self._notify(tr("无法试听"), str(exc), "error")

    def _playback_changed(self, playing: bool, path: SourceTrack) -> None:
        for iid in self.tracks_tree.get_children():
            index = int(iid)
            source = self.sources[index] if index < len(self.sources) else None
            is_playing = bool(playing and source == path)
            values = list(self.tracks_tree.item(iid, "values"))
            values[0] = ("■" if is_playing else "▶") if source else ""
            tags = [tag for tag in self.tracks_tree.item(iid, "tags") if tag != "playing"]
            if is_playing:
                tags.insert(0, "playing")
            self.tracks_tree.item(iid, values=values, tags=tags)
        if playing:
            self.status_var.set(tr("正在试听：{0}", path.name))
        elif self.status_var.get().startswith(tr("正在试听：{0}", "")):
            self.status_var.set(tr("试听已停止"))

    # ---- 撤销与重做 ----

    def _snapshot(self) -> tuple:
        return list(self.sources), copy.deepcopy(self.album.tracks) if self.album else None, self.metadata_dirty

    def _restore(self, state: tuple) -> None:
        sources, tracks, dirty = state
        self.sources = list(sources)
        if self.album is not None and tracks is not None:
            self.album.tracks = copy.deepcopy(tracks)
        self.metadata_dirty = dirty
        self._update_album_info()
        self._refresh_tracks()

    def _reset_history(self) -> None:
        """Starts a new undo history; called whenever a different album or set of tracks is loaded."""
        self.history.clear()
        self._update_undo_button()

    def _update_undo_button(self) -> None:
        button = getattr(self, "undo_button", None)
        if button is not None:
            button.configure(state="normal" if self.history.can_undo and not self.updating else "disabled")

    def _typing_in_field(self) -> bool:
        """True while the keyboard focus is in a text field, whose own Ctrl+Z / Ctrl+Y must not undo table edits."""
        try:
            focus = self.root.focus_get()
        except (KeyError, tk.TclError):
            return False
        return isinstance(focus, (tk.Entry, ttk.Entry, tk.Text))

    def _undo_key(self, event) -> str | None:
        if self._typing_in_field():
            return None
        # Shift+Ctrl+Z（macOS 为 ⇧⌘Z）是重做。
        (self._redo if event.state & 0x1 else self._undo)()
        return "break"

    def _redo_key(self, _event) -> str | None:
        if self._typing_in_field():
            return None
        self._redo()
        return "break"

    def _undo(self) -> None:
        self._step_history(undo=True)

    def _redo(self) -> None:
        self._step_history(undo=False)

    def _step_history(self, undo: bool) -> None:
        if self.updating:
            return
        self._cancel_cell_edit()
        selection = self.tracks_tree.selection()
        state = (self.history.undo if undo else self.history.redo)(self._snapshot())
        if state is None:
            return
        self._restore(state)
        if selection:
            self._select_track(int(selection[0]))
        self.status_var.set(tr("已撤销") if undo else tr("已重做"))

    # ---- 曲目操作 ----

    def _move_source(self, offset: int) -> None:
        if self.updating:
            return
        selection = self.tracks_tree.selection()
        if not selection or not self.sources:
            return
        index = int(selection[0])
        target = index + offset
        if index >= len(self.sources) or not 0 <= target < len(self.sources):
            return
        self.history.record(self._snapshot())
        self.sources[index], self.sources[target] = self.sources[target], self.sources[index]
        self.metadata_dirty = True
        self._refresh_tracks()
        self._select_track(target)

    def _smart_match_missing(self) -> str | None:
        if not can_insert(self.album, len(self.sources)):
            return None
        durations = [duration * 1000 if (duration := self._source_duration(path)) is not None else None for path in self.sources]
        before = self._snapshot()
        try:
            missing_positions = fill_missing_by_duration(self.album, durations, self.album_artist_var.get() or self.album.artist)
        except EditError as exc:
            message = str(exc)
            self.status_var.set(message)
            return message
        self.history.record(before)
        self.metadata_dirty = True
        self._update_album_info()
        self._refresh_tracks()
        self._select_track(missing_positions[0] - 1)
        positions = tr("、").join(f"{position:02d}" for position in missing_positions)
        message = tr("已按时长补出第 {0} 首并标为待确认；请查阅实体 CD 曲目表，双击歌曲名填写真实歌名", positions)
        self.status_var.set(message)
        return message

    def _insert_missing_track(self) -> None:
        if self.updating:
            return
        if not self.album or self.album.collection_id is None or len(self.sources) <= len(self.album.tracks):
            self._notify(tr("无需插入"), tr("当前没有可由手动缺曲补齐的数量差异。"), "info")
            return
        selection = self.tracks_tree.selection()
        # 选中的可能是本地多出的行（行号超出在线曲目数），需夹到可插入的范围内。
        default_position = default_insert_position(int(selection[0]) if selection else None, len(self.album.tracks))
        dialog = tk.Toplevel(self.root)
        dialog.title(tr("插入缺失曲目"))
        dialog.configure(bg=CARD)
        style_dialog(dialog)
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        frame = ttk.Frame(dialog, style="Card.TFrame", padding=self._px(22))
        frame.pack(fill="both", expand=True)
        position_var = tk.IntVar(value=default_position)
        title_var = tk.StringVar()
        artist_var = tk.StringVar(value=self.album_artist_var.get() or self.album.artist)
        ttk.Label(frame, text=tr("按实体 CD 补充缺失曲目"), style="Title.Card.TLabel").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
        ttk.Label(
            frame,
            text=tr("请查阅 CD 封底或内页的曲目表，确认正确曲序和歌名。\n后续在线曲目会自动顺移，歌曲名称保持不变。"),
            style="Muted.Card.TLabel",
            justify="left",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 14))
        ttk.Label(frame, text=tr("插入到 CD 曲序"), style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=5)
        ttk.Combobox(
            frame,
            textvariable=position_var,
            values=tuple(range(1, len(self.album.tracks) + 2)),
            state="readonly",
            width=8,
        ).grid(row=2, column=1, sticky="w", pady=5, padx=(12, 0))
        ttk.Label(frame, text=tr("歌曲名称"), style="Card.TLabel").grid(row=3, column=0, sticky="w", pady=5)
        title_entry = ttk.Entry(frame, textvariable=title_var, width=38)
        title_entry.grid(row=3, column=1, sticky="ew", pady=5, padx=(12, 0))
        ttk.Label(frame, text=tr("歌手"), style="Card.TLabel").grid(row=4, column=0, sticky="w", pady=5)
        ttk.Entry(frame, textvariable=artist_var, width=38).grid(row=4, column=1, sticky="ew", pady=5, padx=(12, 0))

        def save():
            if not title_var.get().strip():
                messagebox.showwarning(tr("缺少歌曲名"), tr("请按实体 CD 曲目表填写歌曲名称。"), parent=dialog)
                return
            if self._insert_track_at(position_var.get(), title_var.get(), artist_var.get()):
                dialog.destroy()

        buttons = ttk.Frame(frame, style="Card.TFrame")
        buttons.grid(row=5, column=0, columnspan=2, sticky="e", pady=(16, 0))
        ttk.Button(buttons, text=tr("取消"), command=dialog.destroy).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text=tr("插入并顺移"), style="Accent.TButton", command=save).pack(side="left")
        title_entry.focus_set()
        dialog.bind("<Return>", lambda _event: save())
        dialog.bind("<Escape>", lambda _event: dialog.destroy())
        dialog.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - dialog.winfo_width()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - dialog.winfo_height()) // 2
        dialog.geometry(f"+{x}+{y}")

    def _insert_track_at(self, position: int, title: str, artist: str = "") -> bool:
        if not self.album:
            return False
        before = self._snapshot()
        if not insert_manual_track(
            self.album, len(self.sources), position, title,
            artist.strip() or self.album_artist_var.get() or self.album.artist,
        ):
            return False
        self.history.record(before)
        self.metadata_dirty = True
        self._update_album_info()
        self._refresh_tracks()
        self._select_track(position - 1)
        self.status_var.set(tr("已在第 {0:02d} 首插入手动曲目，后续曲目已顺移", position))
        return True

    def _delete_manual_track(self, index: int) -> bool:
        if not self.album:
            return False
        before = self._snapshot()
        if not delete_manual_track(self.album, index):
            return False
        self.history.record(before)
        self.metadata_dirty = True
        self._update_album_info()
        self._refresh_tracks()
        if self.album.tracks:
            self._select_track(min(index, len(self.album.tracks) - 1))
        self.status_var.set(tr("已移除手动缺曲，后续曲目已恢复原位；{0} 可撤销", self._undo_key_text()))
        return True

    def _delete_selected_manual(self) -> None:
        if self.updating:
            return
        selection = self.tracks_tree.selection()
        if not selection or not self._is_manual_row(int(selection[0])):
            self.status_var.set(tr("只能删除手动插入或按时长补出的曲目"))
            return
        self._delete_manual_track(int(selection[0]))

    def _is_manual_row(self, index: int) -> bool:
        return bool(
            self.album
            and self.album.collection_id is not None
            and index < len(self.album.tracks)
            and self.album.tracks[index].origin in MANUAL_ORIGINS
        )

    @staticmethod
    def _undo_key_text() -> str:
        return shortcuts.display(shortcuts.resolve_default("Primary+Z"))

    @staticmethod
    def _redo_key_text() -> str:
        spec = "Primary+Shift+Z" if shortcuts.platform_key() == "darwin" else "Primary+Y"
        return shortcuts.display(shortcuts.resolve_default(spec))

    def _show_track_menu(self, event) -> str | None:
        row = self.tracks_tree.identify_row(event.y)
        if not row:
            return None
        self._finish_cell_edit()
        index = int(row)
        self._select_track(index)
        editable = bool(self.album and index < len(self.album.tracks) and not self.updating)
        menu = popup_menu(self.root)
        menu.add_command(label=tr("修改歌曲名"), command=lambda: self._begin_cell_edit(index, "title"),
                         state="normal" if editable else "disabled")
        menu.add_command(label=tr("修改歌手"), command=lambda: self._begin_cell_edit(index, "artist"),
                         state="normal" if editable else "disabled")
        delete_key = self.shortcut_map.get("delete_manual", "")
        menu.add_command(label=tr("删除手动曲目"), command=lambda: self._delete_manual_track(index),
                         accelerator=shortcuts.display(delete_key) if delete_key else "",
                         state="normal" if self._is_manual_row(index) and not self.updating else "disabled")
        menu.add_separator()
        menu.add_command(label=tr("撤销"), command=self._undo, accelerator=self._undo_key_text(),
                         state="normal" if self.history.can_undo and not self.updating else "disabled")
        menu.add_command(label=tr("重做"), command=self._redo, accelerator=self._redo_key_text(),
                         state="normal" if self.history.can_redo and not self.updating else "disabled")
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
        return "break"

    # ---- 表格内编辑 ----

    def _edit_track(self) -> None:
        """Edits the selected row's title in place (the Enter shortcut and the “编辑曲目” button)."""
        selection = self.tracks_tree.selection()
        if selection:
            self._begin_cell_edit(int(selection[0]), "title")

    def _track_double_clicked(self, event) -> str | None:
        tree = self.tracks_tree
        if tree.identify_region(event.x, event.y) != "cell":
            return None
        row, column = tree.identify_row(event.y), tree.identify_column(event.x)
        if not row or column == "#1":
            return "break"
        self._begin_cell_edit(int(row), EDITABLE_FIELDS.get(column, "title"))
        return "break"

    def _begin_cell_edit(self, index: int, field: str) -> None:
        if self.updating:
            return
        if not self.album:
            if self.sources:
                self._notify(tr("尚未匹配专辑"), tr("请先搜索并选择专辑，或进入手动模式，再修改歌曲名和歌手。"), "info")
            return
        if not 0 <= index < len(self.album.tracks):
            return
        self._finish_cell_edit()
        tree = self.tracks_tree
        iid = str(index)
        self._select_track(index)
        tree.update_idletasks()
        bbox = tree.bbox(iid, field)
        if not bbox:
            return
        x, y, width, height = bbox
        entry = ttk.Entry(tree, style="Cell.TEntry")
        entry.insert(0, getattr(self.album.tracks[index], field))
        entry.select_range(0, "end")
        entry.icursor("end")
        entry.place(x=x, y=y, width=width, height=height)
        entry.focus_set()
        self._cell_editor = (entry, index, field)
        for key in ("<Return>", "<KP_Enter>"):
            entry.bind(key, lambda _event: self._commit_cell_edit(move=0) or "break")
        entry.bind("<Tab>", lambda _event: self._commit_cell_edit(move=1) or "break")
        for key in ("<Shift-Tab>", "<ISO_Left_Tab>"):
            try:
                entry.bind(key, lambda _event: self._commit_cell_edit(move=-1) or "break")
            except tk.TclError:
                pass  # 不是所有平台都认识 ISO_Left_Tab。
        entry.bind("<Escape>", lambda _event: self._cancel_cell_edit(refocus=True) or "break")
        entry.bind("<FocusOut>", lambda _event, editor=entry: self._finish_cell_edit(editor))

    def _close_cell_editor(self) -> tuple | None:
        editor = getattr(self, "_cell_editor", None)
        self._cell_editor = None
        if editor is not None:
            try:
                editor[0].destroy()
            except tk.TclError:
                pass
        return editor

    def _cancel_cell_edit(self, refocus: bool = False) -> None:
        editor = self._close_cell_editor()
        if editor is not None and refocus:
            self._select_track(editor[1])
            self.tracks_tree.focus_set()

    def _finish_cell_edit(self, entry=None) -> None:
        """Saves an open cell editor without moving the focus (it lost focus, or the table is about to change)."""
        editor = getattr(self, "_cell_editor", None)
        if editor is not None and (entry is None or editor[0] is entry):
            self._commit_cell_edit(move=None)

    def _commit_cell_edit(self, move: int | None) -> None:
        """Saves the open cell editor. ``move`` 0 returns to the row, ±1 opens the next / previous cell, None leaves
        the focus where it is."""
        editor = getattr(self, "_cell_editor", None)
        if editor is None:
            return
        entry, index, field = editor
        value = entry.get()
        self._close_cell_editor()
        if self.album and index < len(self.album.tracks):
            track = self.album.tracks[index]
            before = self._snapshot()
            try:
                changed = edit_track_field(track, field, value, self.album.artist)
            except EditError as exc:
                self._notify(tr("未修改"), str(exc))
                changed = False
            if changed:
                self.history.record(before)
                self.metadata_dirty = True
                self._refresh_tracks()
        if move is None:
            return
        if move:
            # 按“歌曲名 → 歌手 → 下一行歌曲名”的顺序移动。
            order = ("title", "artist")
            position = index * 2 + order.index(field) + move
            target, target_field = divmod(position, 2)
            if self.album and 0 <= target < len(self.album.tracks):
                self._begin_cell_edit(target, order[target_field])
                return
        self._select_track(index)
        self.tracks_tree.focus_set()
