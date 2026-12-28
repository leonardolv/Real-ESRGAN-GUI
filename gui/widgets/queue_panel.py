"""Queue panel - left-hand sidebar showing the batch processing queue.

Each item displays filename, dimensions, size, and processing status.
Supports selection, removal, and reordering.
"""

import os
import subprocess
import sys
import tkinter as tk
from enum import Enum, auto
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Optional

import customtkinter as ctk

from gui.utils.image_utils import (
    format_file_size,
    format_dimensions,
    get_image_info,
    is_image_file,
    is_video_file,
)
from gui.utils.video_utils import format_duration, get_video_info
from gui.widgets.tooltip import ThumbnailToolTip, ToolTip


class ItemStatus(Enum):
    QUEUED = auto()
    PROCESSING = auto()
    COMPLETED = auto()
    ERROR = auto()


@dataclass
class QueueItem:
    """Represents a single file in the processing queue."""
    path: str
    filename: str = ""
    width: int = 0
    height: int = 0
    size_bytes: int = 0
    is_video: bool = False
    fps: float = 0
    duration_s: float = 0
    status: ItemStatus = ItemStatus.QUEUED
    progress: float = 0  # 0-100 for processing
    output_path: Optional[str] = None
    error: Optional[str] = None

    def __post_init__(self):
        self.filename = os.path.basename(self.path)


class QueuePanel(ctk.CTkFrame):
    """Left sidebar showing the file queue.

    Parameters
    ----------
    on_item_selected : callable
        ``(QueueItem) -> None`` when user clicks an item.
    on_add_files : callable
        ``() -> None`` to trigger file browser.
    on_queue_cleared : callable
        ``() -> None`` when queue is emptied.
    """

    def __init__(
        self,
        master,
        on_item_selected: Optional[Callable] = None,
        on_add_files: Optional[Callable] = None,
        on_queue_cleared: Optional[Callable] = None,
        on_files_dropped: Optional[Callable] = None,
        **kwargs,
    ):
        super().__init__(master, width=220, **kwargs)
        self.configure(fg_color="#1e1e1e", border_width=1, border_color="#2b2b2b")

        self._items: List[QueueItem] = []
        self._selected_idx: int = -1
        self._on_item_selected = on_item_selected
        self._on_add_files = on_add_files
        self._on_queue_cleared = on_queue_cleared
        self._on_files_dropped = on_files_dropped
        self._is_drag_active: bool = False
        self._active_tooltips: List[ToolTip] = []
        self._button_tooltips: List[ToolTip] = []
        self._context_menu: Optional[tk.Menu] = None

        # Header
        header = ctk.CTkFrame(self, fg_color="transparent", height=36)
        header.pack(fill="x", padx=8, pady=(8, 4))
        header.pack_propagate(False)
        ctk.CTkLabel(
            header,
            text="Queue",
            font=ctk.CTkFont(size=14, weight="bold"),
        ).pack(side="left")
        self._count_label = ctk.CTkLabel(
            header,
            text="0 files",
            font=ctk.CTkFont(size=11),
            text_color="#a0a0a0",
        )
        self._count_label.pack(side="right")

        # Drop indicator banner container (positioned between header and list)
        self._banner_container = ctk.CTkFrame(self, fg_color="transparent")
        self._banner_container.pack(fill="x", padx=6, pady=0)

        self._drop_banner = ctk.CTkFrame(
            self._banner_container,
            fg_color="#1e3a5f",
            border_width=1,
            border_color="#3b82f6",
            height=28,
            corner_radius=4,
        )
        self._drop_banner_label = ctk.CTkLabel(
            self._drop_banner,
            text="⬇ Drop files here to add",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#93c5fd",
        )
        self._drop_banner_label.pack(expand=True, fill="both")

        # Scrollable list
        self._list_frame = ctk.CTkScrollableFrame(
            self,
            fg_color="transparent",
        )
        self._list_frame.pack(fill="both", expand=True, padx=4, pady=4)

        # Drag-and-drop setup
        self._setup_dnd()

        # Keyboard navigation
        self._bind_keyboard_navigation()

        # Bottom buttons
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill="x", padx=8, pady=(4, 8))

        self._add_files_btn = ctk.CTkButton(
            btn_frame,
            text="+ Add Files",
            height=30,
            font=ctk.CTkFont(size=12),
            fg_color="#2b2b2b",
            hover_color="#3b3b3b",
            cursor="hand2",
            command=self._on_add_click,
        )
        self._add_files_btn.pack(fill="x", pady=(0, 4))
        self._button_tooltips.append(
            ToolTip(self._add_files_btn, "Open file dialog to add images or videos to queue (Ctrl+O)")
        )

        self._process_all_btn = ctk.CTkButton(
            btn_frame,
            text="▸ Process All",
            height=30,
            font=ctk.CTkFont(size=12),
            fg_color="#2563eb",
            hover_color="#1d4ed8",
            cursor="hand2",
        )
        self._process_all_btn.pack(fill="x", pady=(0, 4))
        self._button_tooltips.append(
            ToolTip(self._process_all_btn, "Start upscaling all items currently in queue (Ctrl+P / Ctrl+Enter)")
        )

        self._clear_all_btn = ctk.CTkButton(
            btn_frame,
            text="✕ Clear All",
            height=30,
            font=ctk.CTkFont(size=12),
            fg_color="transparent",
            hover_color="#2b2b2b",
            text_color="#a0a0a0",
            cursor="hand2",
            command=self.clear,
        )
        self._clear_all_btn.pack(fill="x")
        self._button_tooltips.append(
            ToolTip(self._clear_all_btn, "Remove all files from the queue")
        )

        # Initial render of empty state
        self._rebuild_list()

    # ------------------------------------------------------------------ #
    #  Public API                                                         #
    # ------------------------------------------------------------------ #

    def add_files(self, paths: List[str]) -> None:
        """Add files to the queue, collecting metadata."""
        for p in paths:
            if any(item.path == p for item in self._items):
                continue  # skip duplicates

            item = QueueItem(path=p)

            if is_image_file(p):
                info = get_image_info(p)
                item.width = info.get("width", 0)
                item.height = info.get("height", 0)
                item.size_bytes = info.get("size_bytes", 0)
            elif is_video_file(p):
                item.is_video = True
                vinfo = get_video_info(p)
                item.width = vinfo.get("width", 0)
                item.height = vinfo.get("height", 0)
                item.fps = vinfo.get("fps", 0)
                item.duration_s = vinfo.get("duration_s", 0)
                item.size_bytes = Path(p).stat().st_size
            else:
                continue  # unsupported

            self._items.append(item)

        self._rebuild_list()

        # Auto-select first item if none selected
        if self._selected_idx < 0 and self._items:
            self.select(0)

    def add_item(self, item: QueueItem) -> None:
        """Add a single QueueItem directly to the queue."""
        self._items.append(item)
        self._rebuild_list()
        if self._selected_idx < 0 and self._items:
            self.select(0)

    def clear(self) -> None:
        """Remove all items from the queue."""
        self._items.clear()
        self._selected_idx = -1
        self._rebuild_list()
        if self._on_queue_cleared:
            self._on_queue_cleared()

    def remove(self, idx: int) -> None:
        """Remove item at index."""
        if 0 <= idx < len(self._items):
            self._items.pop(idx)
            if not self._items:
                self._selected_idx = -1
                self._rebuild_list()
                if self._on_queue_cleared:
                    self._on_queue_cleared()
            else:
                if self._selected_idx >= len(self._items):
                    self._selected_idx = len(self._items) - 1
                self._rebuild_list()
                if self._on_item_selected and self._selected_idx >= 0:
                    self._on_item_selected(self._items[self._selected_idx])

    def select(self, idx: int) -> None:
        """Select and highlight item at index."""
        if 0 <= idx < len(self._items):
            self._selected_idx = idx
            self._rebuild_list()
            if self._on_item_selected:
                self._on_item_selected(self._items[idx])

    def move_up(self, idx: int) -> bool:
        """Move item at index one position up in the queue."""
        if 0 < idx < len(self._items):
            self._items[idx - 1], self._items[idx] = self._items[idx], self._items[idx - 1]
            if self._selected_idx == idx:
                self._selected_idx = idx - 1
            elif self._selected_idx == idx - 1:
                self._selected_idx = idx
            self._rebuild_list()
            return True
        return False

    def move_down(self, idx: int) -> bool:
        """Move item at index one position down in the queue."""
        if 0 <= idx < len(self._items) - 1:
            self._items[idx + 1], self._items[idx] = self._items[idx], self._items[idx + 1]
            if self._selected_idx == idx:
                self._selected_idx = idx + 1
            elif self._selected_idx == idx + 1:
                self._selected_idx = idx
            self._rebuild_list()
            return True
        return False

    def update_item_status(
        self,
        idx: int,
        status: ItemStatus,
        progress: float = 0,
        output_path: str = "",
        error: Optional[str] = None,
    ) -> None:
        """Update the status of a queue item."""
        if 0 <= idx < len(self._items):
            self._items[idx].status = status
            self._items[idx].progress = progress
            if output_path:
                self._items[idx].output_path = output_path
            if status == ItemStatus.ERROR:
                if error is not None:
                    self._items[idx].error = error
            else:
                self._items[idx].error = None
            self._rebuild_list()

    def get_items(self) -> List[QueueItem]:
        """Return all queue items."""
        return list(self._items)

    def index_of(self, item: QueueItem) -> int:
        """Return the current row of this exact item, or -1 if it is gone."""
        return next((i for i, other in enumerate(self._items) if other is item), -1)

    def get_selected(self) -> Optional[QueueItem]:
        """Return the currently selected item."""
        if 0 <= self._selected_idx < len(self._items):
            return self._items[self._selected_idx]
        return None

    def get_selected_index(self) -> int:
        return self._selected_idx

    def set_process_all_command(self, command: Callable) -> None:
        """Set the callback for the 'Process All' button."""
        self._process_all_btn.configure(command=command)

    @property
    def count(self) -> int:
        return len(self._items)

    # ------------------------------------------------------------------ #
    #  Internal                                                           #
    # ------------------------------------------------------------------ #

    def _cleanup_tooltips(self) -> None:
        """Dismiss and clean up any active queue item tooltips."""
        for tip in getattr(self, "_active_tooltips", []):
            try:
                tip.destroy()
            except Exception:
                pass
        self._active_tooltips = []

    def _destroy_context_menu(self) -> None:
        """Destroy any previously created queue context menu to avoid Win32 HMENU leaks."""
        menu = getattr(self, "_context_menu", None)
        if menu is not None:
            try:
                menu.destroy()
            except Exception:
                pass
            self._context_menu = None

    def destroy(self) -> None:
        """Clean up tooltips, menus, and destroy widget."""
        self._destroy_context_menu()
        self._cleanup_tooltips()
        for tip in getattr(self, "_button_tooltips", []):
            try:
                tip.destroy()
            except Exception:
                pass
        self._button_tooltips = []
        super().destroy()

    def _rebuild_list(self) -> None:
        """Rebuild the visual list of queue items."""
        self._cleanup_tooltips()
        # Clear existing widgets
        for w in self._list_frame.winfo_children():
            w.destroy()

        self._count_label.configure(text=f"{len(self._items)} file{'s' if len(self._items) != 1 else ''}")

        if not self._items:
            empty_frame = ctk.CTkFrame(self._list_frame, fg_color="transparent")
            empty_frame.pack(fill="both", expand=True, pady=30)
            ctk.CTkLabel(
                empty_frame,
                text="📂",
                font=ctk.CTkFont(size=24),
                text_color="#606060",
            ).pack(pady=(0, 4))
            ctk.CTkLabel(
                empty_frame,
                text="Queue is empty",
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color="#808080",
            ).pack()
            ctk.CTkLabel(
                empty_frame,
                text="Click '+ Add Files'\nor drag images here",
                font=ctk.CTkFont(size=11),
                text_color="#606060",
                justify="center",
            ).pack(pady=(2, 0))
            return

        for i, item in enumerate(self._items):
            selected = i == self._selected_idx
            self._create_item_widget(i, item, selected)

    def _create_item_widget(self, idx: int, item: QueueItem, selected: bool) -> None:
        """Create a single queue item card."""
        fg = "#2a2d35" if selected else "transparent"
        card = ctk.CTkFrame(self._list_frame, fg_color=fg, corner_radius=6, height=56, cursor="hand2")
        card.pack(fill="x", pady=2, padx=2)
        card.pack_propagate(False)
        card.bind("<Button-1>", lambda e, i=idx: (self._set_panel_focus(), self.select(i)))
        card.bind("<Button-3>", lambda e, i=idx: self._show_context_menu(e, i))

        # Icon + filename
        icon = "🎬" if item.is_video else "🖼"
        name_label = ctk.CTkLabel(
            card,
            text=f"{icon}  {item.filename}",
            font=ctk.CTkFont(size=12, weight="bold" if selected else "normal"),
            anchor="w",
            cursor="hand2",
        )
        name_label.pack(anchor="w", padx=8, pady=(6, 0))
        name_label.bind("<Button-1>", lambda e, i=idx: (self._set_panel_focus(), self.select(i)))
        name_label.bind("<Button-3>", lambda e, i=idx: self._show_context_menu(e, i))

        # Metadata line
        if item.is_video:
            meta = f"{format_dimensions(item.width, item.height)} · {item.fps:.0f}fps · {format_duration(item.duration_s)}"
        else:
            meta = f"{format_dimensions(item.width, item.height)} · {format_file_size(item.size_bytes)}"

        # Status
        status_map = {
            ItemStatus.QUEUED: ("○ Queued", "#808080"),
            ItemStatus.PROCESSING: (f"◐ Processing… {int(item.progress)}%", "#3b82f6"),
            ItemStatus.COMPLETED: ("● Done ✓", "#4ade80"),
            ItemStatus.ERROR: ("● Error ✗", "#ef4444"),
        }
        status_text, status_color = status_map.get(
            item.status, ("○ Queued", "#808080")
        )

        info_text = f"{meta}  ·  {status_text}"
        info_label = ctk.CTkLabel(
            card,
            text=info_text,
            font=ctk.CTkFont(size=10),
            text_color=status_color,
            anchor="w",
            cursor="hand2",
        )
        info_label.pack(anchor="w", padx=8, pady=(0, 4))
        info_label.bind("<Button-1>", lambda e, i=idx: (self._set_panel_focus(), self.select(i)))
        info_label.bind("<Button-3>", lambda e, i=idx: self._show_context_menu(e, i))

        # Attach hover preview tooltip (thumbnail for completed/queued images, diagnostics for error)
        if item.status == ItemStatus.COMPLETED and (item.output_path or item.path):
            preview_file = item.output_path if (item.output_path and os.path.exists(item.output_path)) else item.path
            out_name = os.path.basename(preview_file)
            if is_image_file(preview_file):
                info = get_image_info(preview_file)
                dim_str = format_dimensions(info.get("width", 0), info.get("height", 0))
                size_str = format_file_size(info.get("size_bytes", 0))
                details = f"Upscaled: {dim_str} · {size_str}"
            else:
                details = f"Output: {out_name}"

            tip = ThumbnailToolTip(
                widget=card,
                image_path=preview_file,
                title=f"✓ Done: {out_name}",
                details=details,
                max_size=150,
                delay_ms=350,
            )
            tip.bind_widget(name_label)
            tip.bind_widget(info_label)
            self._active_tooltips.append(tip)
            card._tooltip = tip

        elif item.status == ItemStatus.ERROR:
            err_msg = item.error or "Upscale failed. Right-click to retry or reset status."
            tip = ThumbnailToolTip(
                widget=card,
                image_path="",
                title=f"✗ Failed: {item.filename}",
                error=err_msg,
                delay_ms=350,
            )
            tip.bind_widget(name_label)
            tip.bind_widget(info_label)
            self._active_tooltips.append(tip)
            card._tooltip = tip

        elif item.status == ItemStatus.QUEUED and is_image_file(item.path):
            details = f"Source: {format_dimensions(item.width, item.height)} · {format_file_size(item.size_bytes)}"
            tip = ThumbnailToolTip(
                widget=card,
                image_path=item.path,
                title=f"Original: {item.filename}",
                details=details,
                max_size=150,
                delay_ms=350,
            )
            tip.bind_widget(name_label)
            tip.bind_widget(info_label)
            self._active_tooltips.append(tip)
            card._tooltip = tip

    def _show_context_menu(self, event, idx: int) -> None:
        """Display right-click context menu for a queue item."""
        if not (0 <= idx < len(self._items)):
            return
        self.select(idx)
        item = self._items[idx]

        self._destroy_context_menu()
        menu = tk.Menu(self, tearoff=0)
        self._context_menu = menu
        menu.add_command(
            label="Open File Location",
            command=lambda: self._open_file_in_explorer(item.path),
        )
        if item.output_path and os.path.exists(item.output_path):
            menu.add_command(
                label="Open Output File Location",
                command=lambda: self._open_file_in_explorer(item.output_path),
            )

        if idx > 0:
            menu.add_command(
                label="Move Up",
                command=lambda: self.move_up(idx),
            )
        if idx < len(self._items) - 1:
            menu.add_command(
                label="Move Down",
                command=lambda: self.move_down(idx),
            )

        menu.add_separator()

        if item.status in (ItemStatus.COMPLETED, ItemStatus.ERROR):
            menu.add_command(
                label="Reset Status to Queued",
                command=lambda: self.trigger_reset_item_status(idx),
            )

        menu.add_command(
            label="Remove from Queue",
            command=lambda: self.remove(idx),
        )
        menu.add_separator()
        menu.add_command(
            label="Clear All",
            command=self.clear,
        )

        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _open_file_in_explorer(self, path: str) -> None:
        """Highlight or open file in system file manager."""
        if not path:
            return
        abs_p = Path(path).resolve()
        if not abs_p.exists():
            return
        if os.environ.get("QT_QPA_PLATFORM") == "offscreen" or "PYTEST_CURRENT_TEST" in os.environ:
            return
        if sys.platform == "win32":
            subprocess.run(["explorer", f"/select,{str(abs_p)}"], check=False)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", str(abs_p)])
        else:
            subprocess.Popen(["xdg-open", str(abs_p.parent)])

    def _on_add_click(self) -> None:
        if self._on_add_files:
            self._on_add_files()

    # ------------------------------------------------------------------ #
    #  Drag-and-Drop Visual Indicator & Handling                          #
    # ------------------------------------------------------------------ #

    def set_drag_highlight(self, active: bool) -> None:
        """Update visual indicator border and banner when dragging files over queue."""
        if self._is_drag_active == active:
            return
        self._is_drag_active = active
        if active:
            self.configure(border_color="#3b82f6", border_width=2)
            self._drop_banner.pack(fill="x", pady=(0, 4))
        else:
            self.configure(border_color="#2b2b2b", border_width=1)
            self._drop_banner.pack_forget()

    def _setup_dnd(self) -> None:
        """Register drag-and-drop handlers if tkinterdnd2 is available."""
        try:
            if hasattr(self, "drop_target_register"):
                self.drop_target_register("DND_Files")
                self.dnd_bind("<<Drop>>", self._on_dnd_drop)
                self.dnd_bind("<<DragEnter>>", self._on_drag_enter)
                self.dnd_bind("<<DragLeave>>", self._on_drag_leave)
        except Exception:
            pass

    def _on_drag_enter(self, event=None) -> None:
        self.set_drag_highlight(True)

    def _on_drag_leave(self, event=None) -> None:
        self.set_drag_highlight(False)

    def _on_dnd_drop(self, event) -> None:
        self.set_drag_highlight(False)
        raw = getattr(event, "data", "")
        paths = self._parse_dnd_data(raw)
        valid = [p for p in paths if is_image_file(p) or is_video_file(p)]
        if valid:
            self.add_files(valid)
            if self._on_files_dropped:
                self._on_files_dropped(valid)

    def _parse_dnd_data(self, data: str) -> List[str]:
        """Parse tkdnd drop data which may contain brace-wrapped paths."""
        paths = []
        in_brace = False
        current = []
        for char in data:
            if char == "{" and not in_brace:
                in_brace = True
            elif char == "}" and in_brace:
                in_brace = False
                paths.append("".join(current).strip())
                current = []
            elif char == " " and not in_brace:
                if current:
                    paths.append("".join(current).strip())
                    current = []
            else:
                current.append(char)
        if current:
            paths.append("".join(current).strip())
        return [p for p in paths if p]

    # ------------------------------------------------------------------ #
    #  Keyboard Navigation                                                #
    # ------------------------------------------------------------------ #

    def _set_panel_focus(self) -> None:
        """Focus the panel to capture keyboard events."""
        try:
            self.focus_set()
        except Exception:
            pass

    def _bind_keyboard_navigation(self) -> None:
        """Bind Up, Down, Delete, and BackSpace keys for queue item navigation."""
        targets = [self, self._list_frame]
        if hasattr(self._list_frame, "_parent_canvas"):
            targets.append(self._list_frame._parent_canvas)
        for target in targets:
            try:
                target.bind("<Up>", self._on_key_up, add="+")
                target.bind("<Down>", self._on_key_down, add="+")
                target.bind("<Delete>", self._on_key_delete, add="+")
                target.bind("<BackSpace>", self._on_key_delete, add="+")
                target.bind("<Alt-Up>", self._on_key_move_up, add="+")
                target.bind("<Alt-Down>", self._on_key_move_down, add="+")
            except Exception:
                pass

    def _is_text_entry_focused(self) -> bool:
        """Return True if focused widget is an active text input."""
        try:
            focused = self.focus_get()
            if focused is None:
                return False
            cls_name = focused.__class__.__name__.lower()
            return "entry" in cls_name or "text" in cls_name or "spinbox" in cls_name
        except Exception:
            return False

    def _on_key_up(self, event=None) -> Optional[str]:
        """Navigate to previous item in the queue."""
        if self._is_text_entry_focused() or not self._items:
            return None
        new_idx = max(0, self._selected_idx - 1) if self._selected_idx > 0 else 0
        self.select(new_idx)
        return "break"

    def _on_key_down(self, event=None) -> Optional[str]:
        """Navigate to next item in the queue."""
        if self._is_text_entry_focused() or not self._items:
            return None
        if self._selected_idx < 0:
            new_idx = 0
        else:
            new_idx = min(len(self._items) - 1, self._selected_idx + 1)
        self.select(new_idx)
        return "break"

    def _on_key_delete(self, event=None) -> Optional[str]:
        """Remove the currently selected item from the queue."""
        if self._is_text_entry_focused() or not self._items or self._selected_idx < 0:
            return None
        self.remove(self._selected_idx)
        return "break"

    def _on_key_move_up(self, event=None) -> Optional[str]:
        """Move the currently selected item up in the queue."""
        if self._is_text_entry_focused() or not self._items or self._selected_idx <= 0:
            return None
        self.move_up(self._selected_idx)
        return "break"

    def _on_key_move_down(self, event=None) -> Optional[str]:
        """Move the currently selected item down in the queue."""
        if (
            self._is_text_entry_focused()
            or not self._items
            or self._selected_idx < 0
            or self._selected_idx >= len(self._items) - 1
        ):
            return None
        self.move_down(self._selected_idx)
        return "break"



    # ------------------------------------------------------------------ #
    #  Public Properties & Query Helpers                                 #
    # ------------------------------------------------------------------ #

    @property
    def count_label(self) -> ctk.CTkLabel:
        """Return the queue count label widget."""
        return self._count_label

    @property
    def drop_banner(self) -> ctk.CTkFrame:
        """Return the drop banner frame widget."""
        return self._drop_banner

    @property
    def drop_banner_label(self) -> ctk.CTkLabel:
        """Return the drop banner label widget."""
        return self._drop_banner_label

    @property
    def list_frame(self) -> ctk.CTkScrollableFrame:
        """Return the scrollable list container."""
        return self._list_frame

    @property
    def add_files_button(self) -> ctk.CTkButton:
        """Return the + Add Files action button."""
        return self._add_files_btn

    @property
    def process_all_button(self) -> ctk.CTkButton:
        """Return the Process All action button."""
        return self._process_all_btn

    @property
    def clear_all_button(self) -> ctk.CTkButton:
        """Return the Clear All action button."""
        return self._clear_all_btn

    def item_count(self) -> int:
        """Return the number of files currently in the queue."""
        return len(self._items)

    def is_empty(self) -> bool:
        """Return True if the queue is empty."""
        return len(self._items) == 0

    def selected_index(self) -> int:
        """Return the currently selected item index or -1 if none."""
        return self._selected_idx

    def selected_item(self) -> Optional[QueueItem]:
        """Return the currently selected QueueItem or None."""
        if 0 <= self._selected_idx < len(self._items):
            return self._items[self._selected_idx]
        return None

    def is_drag_active(self) -> bool:
        """Return True if a drag-over interaction is currently active."""
        return bool(self._is_drag_active)

    def button_tooltips(self) -> List[ToolTip]:
        """Return list of active tooltips on panel buttons."""
        return list(self._button_tooltips)

    def count_text(self) -> str:
        """Return text currently displayed in the queue count label."""
        return self._count_label.cget("text")

    def drop_banner_text(self) -> str:
        """Return text currently displayed in the drop banner label."""
        return self._drop_banner_label.cget("text")

    def is_drop_banner_visible(self) -> bool:
        """Return True if the drag-and-drop banner is currently displayed."""
        try:
            return bool(self._drop_banner.winfo_ismapped())
        except Exception:
            return False

    def item_paths(self) -> List[str]:
        """Return file paths of all items currently in the queue."""
        return [item.path for item in self._items]

    def item_filenames(self) -> List[str]:
        """Return base filenames of all items currently in the queue."""
        return [item.filename for item in self._items]

    def item_status(self, idx: int) -> Optional[ItemStatus]:
        """Return status enum of the item at index, or None."""
        if 0 <= idx < len(self._items):
            return self._items[idx].status
        return None

    def is_item_video(self, idx: int) -> bool:
        """Return True if item at index is a video file."""
        if 0 <= idx < len(self._items):
            return bool(self._items[idx].is_video)
        return False

    def is_item_completed(self, idx: int) -> bool:
        """Return True if item at index has completed status."""
        return self.item_status(idx) == ItemStatus.COMPLETED

    def is_item_error(self, idx: int) -> bool:
        """Return True if item at index has error status."""
        return self.item_status(idx) == ItemStatus.ERROR

    def is_item_queued(self, idx: int) -> bool:
        """Return True if item at index is currently queued."""
        return self.item_status(idx) == ItemStatus.QUEUED

    def is_item_processing(self, idx: int) -> bool:
        """Return True if item at index is currently processing."""
        return self.item_status(idx) == ItemStatus.PROCESSING

    def trigger_reset_item_status(self, idx: int) -> bool:
        """Programmatically reset item status at index back to queued."""
        if 0 <= idx < len(self._items):
            self.update_item_status(idx, ItemStatus.QUEUED, 0)
            if self._selected_idx == idx and self._on_item_selected:
                self._on_item_selected(self._items[idx])
            return True
        return False

    def trigger_open_file_in_explorer(self, idx: int) -> bool:
        """Programmatically trigger opening item file location in explorer."""
        if 0 <= idx < len(self._items):
            item = self._items[idx]
            self._open_file_in_explorer(item.path)
            return True
        return False

    def trigger_add_files(self) -> None:
        """Programmatically trigger add files file dialog action."""
        self._on_add_click()

    def trigger_process_all(self) -> None:
        """Programmatically trigger the process all action button."""
        self._process_all_btn.invoke()

    def trigger_clear_all(self) -> None:
        """Programmatically trigger the clear all action button."""
        self._clear_all_btn.invoke()

    def trigger_select(self, idx: int) -> bool:
        """Programmatically select item at index."""
        if 0 <= idx < len(self._items):
            self.select(idx)
            return True
        return False

    def trigger_remove(self, idx: int) -> bool:
        """Programmatically remove item at index."""
        if 0 <= idx < len(self._items):
            self.remove(idx)
            return True
        return False

    def trigger_move_up(self, idx: int) -> bool:
        """Programmatically move item at index one position up."""
        return self.move_up(idx)

    def trigger_move_down(self, idx: int) -> bool:
        """Programmatically move item at index one position down."""
        return self.move_down(idx)
