"""Preview canvas - centerpiece widget for image display with before/after
comparison slider, zoom, and pan.

States:
  - Empty: shows the DropZone
  - Input loaded: shows input image fit-to-canvas
  - Completed: before/after split-screen with draggable vertical divider
"""

import tkinter as tk
from typing import Any, Dict, List, Optional, Tuple

import cv2
import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFont, ImageTk

from gui.widgets.tooltip import ToolTip


class PreviewCanvas(ctk.CTkFrame):
    """Image preview area with before/after comparison.

    Parameters
    ----------
    master : widget
        Parent widget.
    """

    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.configure(fg_color="#121212", corner_radius=0)

        # State
        self._input_image: Optional[Image.Image] = None
        self._output_image: Optional[Image.Image] = None
        self._display_input: Optional[ImageTk.PhotoImage] = None
        self._display_output: Optional[ImageTk.PhotoImage] = None
        self._composite: Optional[ImageTk.PhotoImage] = None

        # Zoom / pan
        self._zoom: float = 1.0
        self._pan_x: float = 0.0
        self._pan_y: float = 0.0
        self._drag_start: Optional[Tuple[int, int]] = None

        # Before/after slider position (0.0 = full after, 1.0 = full before)
        self._slider_pos: float = 0.5
        self._dragging_slider: bool = False

        # Labels for before/after
        self._has_output = False

        # Video Playback State
        self._input_video_cap: Optional[cv2.VideoCapture] = None
        self._output_video_cap: Optional[cv2.VideoCapture] = None
        self._is_video = False
        self._video_loop_id: Optional[str] = None
        self._video_fps = 30.0
        self._top_bindings: List[Tuple[Any, str, str]] = []
        self._destroyed: bool = False

        # Canvas
        self._canvas = tk.Canvas(
            self,
            bg="#121212",
            highlightthickness=0,
            cursor="crosshair",
        )
        self._canvas.pack(fill="both", expand=True)

        # Zoom controls overlay (bottom-right)
        self._zoom_frame = ctk.CTkFrame(self, fg_color="#1e1e1e", corner_radius=6, height=28)
        self._zoom_frame.place(relx=1.0, rely=1.0, anchor="se", x=-8, y=-8)

        self._zoom_out_btn = ctk.CTkButton(
            self._zoom_frame,
            text="−",
            width=24,
            height=24,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="transparent",
            hover_color="#2b2b2b",
            cursor="hand2",
            command=lambda: self._zoom_step(-1),
        )
        self._zoom_out_btn.pack(side="left", padx=(2, 0), pady=2)
        self._tip_zoom_out = ToolTip(self._zoom_out_btn, "Zoom Out (Ctrl+-)")

        self._zoom_label = ctk.CTkButton(
            self._zoom_frame,
            text="100%",
            width=48,
            height=24,
            font=ctk.CTkFont(size=11),
            text_color="#a0a0a0",
            fg_color="transparent",
            hover_color="#2b2b2b",
            cursor="hand2",
            command=self._fit_to_canvas,
        )
        self._zoom_label.pack(side="left", padx=1, pady=2)
        self._tip_zoom_fit = ToolTip(self._zoom_label, "Fit to Canvas / Reset Zoom (Ctrl+0)")

        self._zoom_in_btn = ctk.CTkButton(
            self._zoom_frame,
            text="+",
            width=24,
            height=24,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="transparent",
            hover_color="#2b2b2b",
            cursor="hand2",
            command=lambda: self._zoom_step(1),
        )
        self._zoom_in_btn.pack(side="left", padx=(0, 2), pady=2)
        self._tip_zoom_in = ToolTip(self._zoom_in_btn, "Zoom In (Ctrl++)")

        # Video Controls (hidden by default)
        self._controls_frame = ctk.CTkFrame(self, height=40, corner_radius=0, fg_color="#1a1a1a")
        
        self._is_paused = True
        self._total_frames = 0
        self._current_frame = 0
        
        # Timeline
        self._slider_var = tk.DoubleVar(value=0.0)
        self._timeline_slider = ctk.CTkSlider(
            self._controls_frame,
            from_=0,
            to=1,
            variable=self._slider_var,
            command=self._on_timeline_seek,
            cursor="hand2",
        )
        self._timeline_slider.pack(side="top", fill="x", padx=10, pady=(5, 0))
        self._tip_timeline = ToolTip(self._timeline_slider, "Seek video playback position")

        # Buttons Frame
        btns_frame = ctk.CTkFrame(self._controls_frame, fg_color="transparent")
        btns_frame.pack(side="bottom", fill="x", pady=5, padx=10)

        self._prev_btn = ctk.CTkButton(
            btns_frame,
            text="⏮",
            width=40,
            command=self._step_backward,
            cursor="hand2",
        )
        self._prev_btn.pack(side="left", padx=5)
        self._tip_prev = ToolTip(self._prev_btn, "Step Backward 1 frame (Left Arrow)")

        self._play_btn = ctk.CTkButton(
            btns_frame,
            text="▶ Play",
            width=80,
            command=self._toggle_pause,
            fg_color="#10B981",
            hover_color="#059669",
            cursor="hand2",
        )
        self._play_btn.pack(side="left", padx=5)
        self._tip_play = ToolTip(
            self._play_btn,
            lambda: "Pause Video (Space)" if not self._is_paused else "Play Video (Space)",
        )

        self._next_btn = ctk.CTkButton(
            btns_frame,
            text="⏭",
            width=40,
            command=self._step_forward,
            cursor="hand2",
        )
        self._next_btn.pack(side="left", padx=5)
        self._tip_next = ToolTip(self._next_btn, "Step Forward 1 frame (Right Arrow)")

        self._time_label = ctk.CTkLabel(btns_frame, text="0:00 / 0:00", text_color="#a0a0a0")
        self._time_label.pack(side="right", padx=5)
        self._tip_time = ToolTip(self._time_label, "Current video playback time and total duration")

        # Bind events
        self._canvas.bind("<Configure>", self._on_resize)
        self._canvas.bind("<MouseWheel>", self._on_scroll)
        self._canvas.bind("<Button-1>", self._on_mouse_down)
        self._canvas.bind("<B1-Motion>", self._on_mouse_drag)
        self._canvas.bind("<ButtonRelease-1>", self._on_mouse_up)
        self._canvas.bind("<Button-2>", self._on_pan_start)
        self._canvas.bind("<B2-Motion>", self._on_pan_drag)
        self._canvas.bind("<Double-Button-1>", self._on_double_click)

        # Keyboard
        top = self.winfo_toplevel()
        for seq, handler in (
            ("<Control-equal>", self._on_zoom_in_shortcut),
            ("<Control-minus>", self._on_zoom_out_shortcut),
            ("<Control-0>", self._on_zoom_fit_shortcut),
            ("<Left>", self._nudge_slider_left),
            ("<Right>", self._nudge_slider_right),
            ("<space>", self._toggle_slider),
        ):
            funcid = top.bind(seq, handler, add="+")
            if funcid:
                self._top_bindings.append((top, seq, funcid))

    # ================================================================== #
    #  Public API                                                         #
    # ================================================================== #

    def set_input_image(self, img: Image.Image) -> None:
        """Set the input (before) image."""
        self._stop_video()
        self._is_video = False
        self._input_image = img.copy()
        self._output_image = None
        self._has_output = False
        self._slider_pos = 0.5
        self._fit_to_canvas()

    def set_output_image(self, img: Image.Image) -> None:
        """Set the output (after) image for comparison."""
        self._stop_video()
        self._is_video = False
        self._output_image = img.copy()
        self._has_output = True
        self._slider_pos = 0.5
        self._render()

    def set_input_video(self, path: str) -> None:
        """Set the input video and start paused."""
        self._stop_video()
        self._is_video = True
        self._is_paused = True
        self._input_image = None
        self._output_image = None
        self._has_output = False
        self._slider_pos = 0.5
        self._input_video_cap = cv2.VideoCapture(path)
        if self._input_video_cap.isOpened():
            fps = self._input_video_cap.get(cv2.CAP_PROP_FPS)
            self._video_fps = fps if fps > 0 else 30.0
            self._total_frames = int(self._input_video_cap.get(cv2.CAP_PROP_FRAME_COUNT))
            self._current_frame = 0
            
            # Read first frame to initialize canvas scaling
            self._read_and_render_once()
            self._fit_to_canvas()
            
            self._start_video()
            self._update_controls_ui()
        else:
            self._input_video_cap.release()
            self._input_video_cap = None
            self._is_video = False
            self._update_controls_ui()

    def set_output_video(self, path: str) -> None:
        """Set the output video for comparison and start paused."""
        if self._output_video_cap is not None:
            self._output_video_cap.release()
            self._output_video_cap = None

        cap = cv2.VideoCapture(path)
        if not cap.isOpened():
            cap.release()
            self._has_output = False
            self._output_image = None
            return

        self._is_video = True
        self._is_paused = True
        self._output_image = None
        self._has_output = True
        self._slider_pos = 0.5
        self._output_video_cap = cap
        
        # Sync input video to current frame
        if self._input_video_cap is not None:
            self._input_video_cap.set(cv2.CAP_PROP_POS_FRAMES, self._current_frame)
            
        self._read_and_render_once()
        self._start_video()
        self._update_controls_ui()

    def clear(self) -> None:
        """Clear both images/videos and reset state."""
        self._stop_video()
        self._is_video = False
        self._is_paused = True
        self._controls_frame.pack_forget()
        self._input_image = None
        self._output_image = None
        self._has_output = False
        self._composite = None
        self._display_input = None
        self._display_output = None
        self._zoom = 1.0
        self._pan_x = 0.0
        self._pan_y = 0.0
        self._canvas.delete("all")
        self._zoom_label.configure(text="100%")

    def get_zoom(self) -> float:
        return self._zoom

    # ================================================================== #
    #  Video Playback                                                     #
    # ================================================================== #

    def _start_video(self) -> None:
        """Start the video playback loop."""
        if self._video_loop_id is None:
            self._play_video_frame()

    def _stop_video(self) -> None:
        """Stop video playback and release captures."""
        if self._video_loop_id is not None:
            try:
                self.after_cancel(self._video_loop_id)
            except Exception:
                pass
            self._video_loop_id = None
            
        if self._input_video_cap is not None:
            self._input_video_cap.release()
            self._input_video_cap = None
            
        if self._output_video_cap is not None:
            self._output_video_cap.release()
            self._output_video_cap = None

    def _toggle_pause(self) -> None:
        """Toggle video play/pause state."""
        self._is_paused = not self._is_paused
        self._update_controls_ui()
        if self._is_video and not self._is_paused:
            self._start_video()

    def _update_controls_ui(self) -> None:
        """Update button state and visibility."""
        if not self._is_video:
            self._controls_frame.pack_forget()
            return
            
        self._controls_frame.pack(side="bottom", fill="x", before=self._canvas)
        if self._is_paused:
            self._play_btn.configure(text="▶ Play", fg_color="#10B981", hover_color="#059669")
        else:
            self._play_btn.configure(text="⏸ Pause", fg_color="#2563EB", hover_color="#1d4ed8")
            
        self._update_time_label()

    def _update_time_label(self):
        def format_time(frames, fps):
            seconds = int(frames / max(1, fps))
            return f"{seconds // 60}:{seconds % 60:02d}"
        
        cur = format_time(self._current_frame, self._video_fps)
        tot = format_time(self._total_frames, self._video_fps)
        self._time_label.configure(text=f"{cur} / {tot}")
        
        if self._total_frames > 0:
            self._slider_var.set(self._current_frame / self._total_frames)

    def _on_timeline_seek(self, value):
        if not self._is_video or self._total_frames == 0: return
        self._is_paused = True
        self._current_frame = int(float(value) * self._total_frames)
        self._sync_video_caps(self._current_frame)
        self._read_and_render_once()
        self._update_controls_ui()

    def _step_backward(self):
        if not self._is_video: return
        self._is_paused = True
        self._current_frame = max(0, self._current_frame - 1)
        self._sync_video_caps(self._current_frame)
        self._read_and_render_once()
        self._update_controls_ui()
        
    def _step_forward(self):
        if not self._is_video: return
        self._is_paused = True
        self._current_frame = min(max(0, self._total_frames - 1), self._current_frame + 1)
        self._sync_video_caps(self._current_frame)
        self._read_and_render_once()
        self._update_controls_ui()

    def _sync_video_caps(self, frame_idx):
        if self._input_video_cap is not None:
            self._input_video_cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
        if self._output_video_cap is not None:
            self._output_video_cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)

    def _read_and_render_once(self) -> bool:
        need_render = False
        
        if self._input_video_cap is not None:
            ret, frame = self._input_video_cap.read()
            if ret:
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                self._input_image = Image.fromarray(frame_rgb)
                need_render = True
            else:
                return False

        if self._has_output and self._output_video_cap is not None:
            ret, frame = self._output_video_cap.read()
            if ret:
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                self._output_image = Image.fromarray(frame_rgb)
                need_render = True
            else:
                return False

        if need_render:
            self._render()
            return True
        return False

    def _play_video_frame(self) -> None:
        """Read the next frame from videos, render, and schedule the next frame."""
        try:
            if not self.winfo_exists():
                self._video_loop_id = None
                return
        except tk.TclError:
            self._video_loop_id = None
            return

        if not self._is_video:
            self._video_loop_id = None
            return

        delay_ms = max(10, int(1000 / self._video_fps))

        try:
            if self._is_paused:
                self._video_loop_id = None
                return

            # Read frame
            if self._read_and_render_once():
                self._current_frame += 1
                self._update_time_label()
            else:
                # End of video -> loop back
                self._current_frame = 0
                self._sync_video_caps(0)
                self._read_and_render_once()
                self._update_time_label()

            if self.winfo_exists():
                self._video_loop_id = self.after(delay_ms, self._play_video_frame)
            else:
                self._video_loop_id = None
        except tk.TclError:
            self._video_loop_id = None

    # ================================================================== #
    #  Rendering                                                          #
    # ================================================================== #

    def _render(self) -> None:
        """Redraw the canvas content based on current state."""
        if self._destroyed:
            return
        try:
            if not self.winfo_exists() or not self._canvas.winfo_exists():
                return
            self._canvas.delete("all")

            cw = self._canvas.winfo_width()
            ch = self._canvas.winfo_height()
        except tk.TclError:
            return
        if cw <= 1 or ch <= 1:
            return

        if self._input_image is None:
            return

        if self._has_output and self._output_image is not None:
            self._render_comparison(cw, ch)
        else:
            self._render_single(cw, ch)

    def _render_single(self, cw: int, ch: int) -> None:
        """Render just the input image."""
        img = self._input_image
        if img is None:
            return

        display_img = self._transform_image(img, cw, ch)
        self._display_input = ImageTk.PhotoImage(display_img)
        cx = cw // 2 + int(self._pan_x)
        cy = ch // 2 + int(self._pan_y)
        self._canvas.create_image(cx, cy, image=self._display_input, anchor="center")

        # Label with dimensions
        iw, ih = self._input_image.size
        self._canvas.create_text(
            12, 12, text=f"Input  ·  {iw} × {ih}", fill="#AAAAAA",
            font=("Segoe UI", 11, "bold"), anchor="nw"
        )

    def _render_comparison(self, cw: int, ch: int) -> None:
        """Render before/after comparison with slider."""
        if self._input_image is None or self._output_image is None:
            return

        # Transform both images to canvas coordinates
        input_display = self._transform_image(self._input_image, cw, ch)
        output_display = self._transform_image(self._output_image, cw, ch)

        # Ensure same size
        w, h = input_display.size
        if output_display.size != (w, h):
            output_display = output_display.resize((w, h), Image.LANCZOS)

        # Split position in pixels
        split_x = int(self._slider_pos * w)

        # Create composite: left=before, right=after
        composite = Image.new("RGBA", (w, h), (0,0,0,0))
        # Left side (before / input)
        if split_x > 0:
            left_crop = input_display.crop((0, 0, split_x, h)).convert("RGBA")
            composite.paste(left_crop, (0, 0))
        # Right side (after / output)
        if split_x < w:
            right_crop = output_display.crop((split_x, 0, w, h)).convert("RGBA")
            composite.paste(right_crop, (split_x, 0))

        # Modern Slider Handle UI
        overlay = Image.new("RGBA", (w, h), (0,0,0,0))
        draw = ImageDraw.Draw(overlay)

        # Draw soft shadow for the line
        shadow_w = 4
        for i in range(shadow_w):
            alpha = int(100 * (1 - i/shadow_w))
            draw.line([(split_x - i, 0), (split_x - i, h)], fill=(0,0,0,alpha), width=1)
            draw.line([(split_x + i, 0), (split_x + i, h)], fill=(0,0,0,alpha), width=1)
            
        # Draw divider line (thicker)
        draw.line([(split_x, 0), (split_x, h)], fill=(255, 255, 255, 255), width=3)

        # Pill-shaped handle with shadow
        handle_y = h // 2
        handle_w, handle_h = 44, 28
        hx0, hy0 = split_x - handle_w // 2, handle_y - handle_h // 2
        hx1, hy1 = split_x + handle_w // 2, handle_y + handle_h // 2
        
        # Handle shadow
        for i in range(3):
            alpha = 60 - i * 20
            draw.rounded_rectangle([hx0-i, hy0-i, hx1+i, hy1+i], radius=14, fill=(0,0,0,alpha))

        # Handle body (white background, translucent edge)
        draw.rounded_rectangle([hx0, hy0, hx1, hy1], radius=14, fill=(255,255,255,255), outline=(37, 99, 235, 255), width=2)
        
        # Draw inner grip arrows
        try:
            # Simple text as fallback since custom font might fail
            font = ImageFont.truetype("arial.ttf", 12)
            draw.text((split_x - 14, handle_y - 8), "◀", fill=(37, 99, 235, 255), font=font)
            draw.text((split_x + 2, handle_y - 8), "▶", fill=(37, 99, 235, 255), font=font)
        except IOError:
            draw.text((split_x - 10, handle_y - 6), "<", fill=(37, 99, 235, 255))
            draw.text((split_x + 4, handle_y - 6), ">", fill=(37, 99, 235, 255))

        # Merge overlay onto composite
        composite = Image.alpha_composite(composite, overlay)

        self._composite = ImageTk.PhotoImage(composite.convert("RGB"))
        # Center in canvas, applying pan offsets
        cx = (cw - w) // 2 + int(self._pan_x)
        cy = (ch - h) // 2 + int(self._pan_y)
        self._canvas.create_image(cx, cy, image=self._composite, anchor="nw", tags="composite")

        # Labels with dimensions
        in_w, in_h = self._input_image.size
        out_w, out_h = self._output_image.size
        self._canvas.create_text(
            cx + 12, cy + 12, text=f"Before  ·  {in_w} × {in_h}", fill="#AAAAAA",
            font=("Segoe UI", 11, "bold"), anchor="nw"
        )
        self._canvas.create_text(
            cx + w - 12, cy + 12, text=f"After  ·  {out_w} × {out_h}", fill="#AAAAAA",
            font=("Segoe UI", 11, "bold"), anchor="ne"
        )

        # Store geometry for hit testing
        self._comp_x = cx
        self._comp_y = cy
        self._comp_w = w
        self._comp_h = h

    def _transform_image(self, img: Image.Image, cw: int, ch: int) -> Image.Image:
        """Apply zoom and fit-to-canvas transform."""
        iw, ih = img.size
        # Calculate scale to fit canvas
        base_scale = min(cw / iw, ch / ih, 1.0)
        scale = base_scale * self._zoom
        new_w = max(1, int(iw * scale))
        new_h = max(1, int(ih * scale))
        return img.resize((new_w, new_h), Image.LANCZOS)

    # ================================================================== #
    #  Zoom & Pan                                                         #
    # ================================================================== #

    def _on_zoom_in_shortcut(self, event=None) -> Optional[str]:
        if self._destroyed or not self.winfo_exists():
            return None
        self._zoom_step(1)
        return None

    def _on_zoom_out_shortcut(self, event=None) -> Optional[str]:
        if self._destroyed or not self.winfo_exists():
            return None
        self._zoom_step(-1)
        return None

    def _on_zoom_fit_shortcut(self, event=None) -> Optional[str]:
        if self._destroyed or not self.winfo_exists():
            return None
        self._fit_to_canvas()
        return None

    def _fit_to_canvas(self) -> None:
        """Reset zoom and pan to fit the image in canvas."""
        if self._destroyed or not self.winfo_exists():
            return
        self._zoom = 1.0
        self._pan_x = 0.0
        self._pan_y = 0.0
        try:
            self._zoom_label.configure(text="100%")
        except tk.TclError:
            return
        self._render()

    def _zoom_step(self, direction: int) -> None:
        """Zoom in (+1) or out (-1) by 0.25x steps."""
        if self._destroyed or not self.winfo_exists():
            return
        new_zoom = self._zoom + direction * 0.25
        new_zoom = max(0.25, min(8.0, new_zoom))
        self._zoom = new_zoom
        try:
            self._zoom_label.configure(text=f"{int(self._zoom * 100)}%")
        except tk.TclError:
            return
        self._render()

    def _on_scroll(self, event) -> None:
        direction = 1 if event.delta > 0 else -1
        self._zoom_step(direction)

    # ================================================================== #
    #  Slider interaction                                                 #
    # ================================================================== #

    def _on_mouse_down(self, event) -> None:
        if self._has_output and hasattr(self, "_comp_x"):
            # Check if near slider
            split_px = self._comp_x + int(self._slider_pos * self._comp_w)
            if abs(event.x - split_px) < 20:
                self._dragging_slider = True
                self._canvas.configure(cursor="size_we")
                return
        self._drag_start = (event.x, event.y)

    def _on_mouse_drag(self, event) -> None:
        if self._dragging_slider and hasattr(self, "_comp_x"):
            rel_x = event.x - self._comp_x
            self._slider_pos = max(0.02, min(0.98, rel_x / self._comp_w))
            self._render()
        elif self._drag_start:
            # Pan
            dx = event.x - self._drag_start[0]
            dy = event.y - self._drag_start[1]
            self._pan_x += dx
            self._pan_y += dy
            self._drag_start = (event.x, event.y)
            self._render()

    def _on_mouse_up(self, event) -> None:
        self._dragging_slider = False
        self._drag_start = None
        self._canvas.configure(cursor="crosshair")

    def _on_pan_start(self, event) -> None:
        self._drag_start = (event.x, event.y)
        self._canvas.configure(cursor="fleur")

    def _on_pan_drag(self, event) -> None:
        if self._drag_start:
            dx = event.x - self._drag_start[0]
            dy = event.y - self._drag_start[1]
            self._pan_x += dx
            self._pan_y += dy
            self._drag_start = (event.x, event.y)
            self._render()

    def _on_double_click(self, event) -> None:
        """Double-click resets slider to 50/50."""
        if self._has_output:
            self._slider_pos = 0.5
            self._render()

    def _is_text_entry_focused(self) -> bool:
        """Return True if focused widget is an active text input."""
        try:
            focused = self.focus_get()
            if focused is None:
                return False
            cls_name = focused.__class__.__name__.lower()
            winfo_cls = focused.winfo_class().lower() if hasattr(focused, "winfo_class") else ""
            return ("entry" in cls_name or "text" in cls_name or "spinbox" in cls_name or
                    "entry" in winfo_cls or "text" in winfo_cls or "spinbox" in winfo_cls)
        except Exception:
            return False

    def _is_alive(self) -> bool:
        if getattr(self, "_destroyed", False):
            return False
        try:
            return bool(self.winfo_exists())
        except tk.TclError:
            return False

    def _nudge_slider_left(self, event=None) -> Optional[str]:
        if not self._is_alive() or self._is_text_entry_focused():
            return None
        if self._has_output:
            self._slider_pos = max(0.02, self._slider_pos - 0.05)
            self._render()
            return "break"
        return None

    def _nudge_slider_right(self, event=None) -> Optional[str]:
        if not self._is_alive() or self._is_text_entry_focused():
            return None
        if self._has_output:
            self._slider_pos = min(0.98, self._slider_pos + 0.05)
            self._render()
            return "break"
        return None

    def _toggle_slider(self, event=None) -> Optional[str]:
        """Toggle between 50/50 and 0/100 (or play/pause if video)."""
        if not self._is_alive() or self._is_text_entry_focused():
            return None
        if self._is_video:
            self._toggle_pause()
            return "break"
        if self._has_output:
            if self._slider_pos > 0.1:
                self._slider_pos = 0.02
            else:
                self._slider_pos = 0.5
            self._render()
            return "break"
        return None

    # ================================================================== #
    #  Resize & Lifecycle                                                 #
    # ================================================================== #

    def _on_resize(self, event) -> None:
        self._render()

    # ------------------------------------------------------------------ #
    #  Public Properties & Query Helpers                                 #
    # ------------------------------------------------------------------ #

    @property
    def canvas(self) -> tk.Canvas:
        """Return the underlying rendering canvas widget."""
        return self._canvas

    @property
    def zoom_frame(self) -> ctk.CTkFrame:
        """Return the zoom controls container frame."""
        return self._zoom_frame

    @property
    def zoom_out_button(self) -> ctk.CTkButton:
        """Return the zoom out action button."""
        return self._zoom_out_btn

    @property
    def zoom_label(self) -> ctk.CTkButton:
        """Return the fit-to-canvas / zoom percentage label button."""
        return self._zoom_label

    @property
    def zoom_in_button(self) -> ctk.CTkButton:
        """Return the zoom in action button."""
        return self._zoom_in_btn

    @property
    def controls_frame(self) -> ctk.CTkFrame:
        """Return the video playback controls container frame."""
        return self._controls_frame

    @property
    def timeline_slider(self) -> ctk.CTkSlider:
        """Return the video timeline seek slider."""
        return self._timeline_slider

    @property
    def prev_button(self) -> ctk.CTkButton:
        """Return the step backward video action button."""
        return self._prev_btn

    @property
    def play_button(self) -> ctk.CTkButton:
        """Return the play / pause toggle video action button."""
        return self._play_btn

    @property
    def next_button(self) -> ctk.CTkButton:
        """Return the step forward video action button."""
        return self._next_btn

    @property
    def time_label(self) -> ctk.CTkLabel:
        """Return the playback time display label."""
        return self._time_label

    def has_input(self) -> bool:
        """Return True if an input image or video stream is currently loaded."""
        return self._input_image is not None or self._input_video_cap is not None

    def has_output(self) -> bool:
        """Return True if an output image or video stream is currently loaded."""
        return bool(self._has_output)

    def is_video(self) -> bool:
        """Return True if the current loaded media is a video."""
        return bool(self._is_video)

    def is_paused(self) -> bool:
        """Return True if video playback is currently paused."""
        return bool(self._is_paused)

    def slider_position(self) -> float:
        """Return the current before/after comparison slider position (0.0 to 1.0)."""
        return float(self._slider_pos)

    def current_frame(self) -> int:
        """Return the current frame index for video playback."""
        return int(self._current_frame)

    def total_frames(self) -> int:
        """Return the total frame count for the loaded video."""
        return int(self._total_frames)

    def time_text(self) -> str:
        """Return the formatted time text currently shown on the time label."""
        return str(self._time_label.cget("text"))

    def zoom_percent_text(self) -> str:
        """Return the percentage text currently displayed on the zoom button."""
        return str(self._zoom_label.cget("text"))

    def button_tooltips(self) -> Dict[str, str]:
        """Return dictionary mapping control names to their resolved tooltip text."""
        tips: Dict[str, str] = {}
        for name, tip_attr in (
            ("zoom_out", "_tip_zoom_out"),
            ("zoom_fit", "_tip_zoom_fit"),
            ("zoom_in", "_tip_zoom_in"),
            ("timeline", "_tip_timeline"),
            ("prev", "_tip_prev"),
            ("play", "_tip_play"),
            ("next", "_tip_next"),
            ("time", "_tip_time"),
        ):
            tip = getattr(self, tip_attr, None)
            if tip is not None and hasattr(tip, "_get_text"):
                tips[name] = tip._get_text()
        return tips

    def destroy(self) -> None:
        """Clean up video captures, toplevel bindings, and child tooltips on widget destruction."""
        self._destroyed = True
        for top, seq, funcid in getattr(self, "_top_bindings", []):
            try:
                if top.winfo_exists():
                    top.unbind(seq, funcid)
            except Exception:
                pass
        if hasattr(self, "_top_bindings"):
            self._top_bindings.clear()
        self._stop_video()
        for tip_attr in (
            "_tip_zoom_out",
            "_tip_zoom_fit",
            "_tip_zoom_in",
            "_tip_timeline",
            "_tip_prev",
            "_tip_play",
            "_tip_next",
            "_tip_time",
        ):
            tip = getattr(self, tip_attr, None)
            if tip is not None and hasattr(tip, "destroy"):
                try:
                    tip.destroy()
                except Exception:
                    pass
        super().destroy()
    def trigger_zoom_in(self) -> None:
        """Trigger zoom step in."""
        self._zoom_step(1)

    def trigger_zoom_out(self) -> None:
        """Trigger zoom step out."""
        self._zoom_step(-1)

    def trigger_zoom_fit(self) -> None:
        """Trigger fit to canvas / zoom reset."""
        self._fit_to_canvas()

    def set_slider_position(self, pos: float) -> None:
        """Set before/after slider position between 0.0 and 1.0 and redraw."""
        self._slider_pos = max(0.0, min(1.0, float(pos)))
        if self._has_output and self._input_image and self._output_image:
            self._render()

    def trigger_toggle_pause(self) -> None:
        """Trigger video play/pause toggle."""
        self._toggle_pause()

    def trigger_step_backward(self) -> None:
        """Step one frame backward in video playback."""
        self._step_backward()

    def trigger_step_forward(self) -> None:
        """Step one frame forward in video playback."""
        self._step_forward()

    def trigger_seek(self, frame: int) -> None:
        """Seek video playback to specified frame index."""
        self._on_timeline_seek(frame)

    def trigger_nudge_slider_left(self) -> None:
        """Nudge before/after comparison slider to the left."""
        self._nudge_slider_left()

    def trigger_nudge_slider_right(self) -> None:
        """Nudge before/after comparison slider to the right."""
        self._nudge_slider_right()

    def trigger_toggle_slider(self) -> None:
        """Toggle before/after comparison slider between 0.0 and 1.0."""
        self._toggle_slider()

