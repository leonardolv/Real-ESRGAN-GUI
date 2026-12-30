import gc
import os
import sys
import tempfile
from pathlib import Path
from PIL import Image
import pytest
import customtkinter as ctk

from gui.utils.config import Config
from gui.utils.image_utils import (
    is_image_file,
    is_supported_file,
    generate_thumbnail,
    IMAGE_EXTENSIONS,
    VIDEO_EXTENSIONS,
)
from gui.controllers.model_manager import ModelManager
from gui.controllers.upscale_controller import UpscaleJob, UpscaleController, MsgType
from gui.widgets.queue_panel import QueuePanel, ItemStatus
from gui.widgets.settings_panel import SettingsPanel
from gui.widgets.progress_bar import ProgressPanel
from gui.widgets.preview_canvas import PreviewCanvas
from gui.widgets.tooltip import ToolTip, ThumbnailToolTip
from gui.widgets.toolbar import Toolbar


class TestImageUtils:
    def test_image_extensions_detection(self):
        assert is_image_file('photo.png') is True
        assert is_image_file('photo.JPG') is True
        assert is_image_file('photo.webp') is True
        assert is_image_file('doc.pdf') is False
        assert is_image_file('script.py') is False

    def test_supported_extensions(self):
        assert is_supported_file('video.mp4') is True
        assert is_supported_file('clip.MKV') is True
        assert is_supported_file('image.png') is True
        assert is_supported_file('archive.zip') is False

    def test_generate_thumbnail(self, tmp_path):
        img_path = tmp_path / 'test_sample.png'
        img = Image.new('RGB', (200, 100), color='blue')
        img.save(img_path)

        thumb = generate_thumbnail(str(img_path), max_size=50)
        assert thumb is not None
        assert max(thumb.size) <= 50


class TestConfigManagement:
    def test_default_config(self):
        cfg = Config()
        assert cfg.get('last_model') == 'RealESRGAN_x4plus'
        assert cfg.get('last_scale') == 4.0
        assert cfg.get('last_tile') == 0
        assert cfg.get('theme') == 'system'

    def test_config_save_and_load(self, tmp_path):
        cfg_file = tmp_path / 'settings.json'
        cfg = Config(path=Path(cfg_file))
        cfg.set('last_model', 'RealESRNet_x4plus')
        cfg.set('last_scale', 2.0)

        loaded = Config(path=Path(cfg_file))
        assert loaded.get('last_model') == 'RealESRNet_x4plus'
        assert loaded.get('last_scale') == 2.0


class TestModelManager:
    def test_model_manager_initialization(self):
        mm = ModelManager()
        model_names = [m.name for m in mm.list_all()]
        assert 'RealESRGAN_x4plus' in model_names
        assert 'RealESRNet_x4plus' in model_names
        assert len(mm.categories()) > 0
        assert mm.weights_dir.exists()


class TestUpscaleControllerQueue:
    def test_upscale_job_creation(self):
        job = UpscaleJob(
            input_path='input.png',
            output_path='output.png',
            model_name='RealESRGAN_x4plus',
            outscale=4.0,
            denoise_strength=0.5,
            tile=0,
            face_enhance=False,
        )
        assert job.input_path == 'input.png'
        assert job.output_path == 'output.png'
        assert job.model_name == 'RealESRGAN_x4plus'
        assert job.tile == 0

    def test_controller_state(self):
        mm = ModelManager()
        ctrl = UpscaleController(mm)
        assert ctrl.is_busy is False

    def test_upscale_job_with_item_index(self):
        job = UpscaleJob(
            input_path='input.png',
            output_path='output.png',
            model_name='RealESRGAN_x4plus',
            item_index=3,
        )
        assert job.item_index == 3

    def test_batch_progress_and_cancellation(self):
        mm = ModelManager()
        ctrl = UpscaleController(mm)
        job1 = UpscaleJob("in1.png", "out1.png", "RealESRGAN_x4plus", item_index=0)
        job2 = UpscaleJob("in2.png", "out2.png", "RealESRGAN_x4plus", item_index=1)

        # Signal cancellation
        ctrl.cancel()
        assert ctrl._cancelled() is True

        # Run batch with cancelled flag set
        ctrl._run_batch([job1, job2])
        messages = ctrl.poll()
        log_msgs = [m for m in messages if m.type == MsgType.LOG]
        assert any("cancelled" in str(m.data).lower() for m in log_msgs)

    def test_batch_complete_emission(self, monkeypatch):
        mm = ModelManager()
        ctrl = UpscaleController(mm)
        job1 = UpscaleJob("in1.png", "out1.png", "RealESRGAN_x4plus", item_index=0)
        job2 = UpscaleJob("in2.png", "out2.png", "RealESRGAN_x4plus", item_index=1)

        # Mock _run_job so it does not execute real inference
        monkeypatch.setattr(ctrl, "_run_job", lambda job: None)

        ctrl._run_batch([job1, job2])
        messages = ctrl.poll()
        batch_completes = [m for m in messages if m.type == MsgType.BATCH_COMPLETE]
        assert len(batch_completes) == 1
        assert batch_completes[0].data["total"] == 2


class TestGUIWidgetsHeadless:
    @pytest.fixture(scope="class")
    @classmethod
    def ctk_root(cls):
        root = ctk.CTk()
        root.withdraw()
        yield root
        try:
            root.destroy()
        except Exception:
            pass

    @pytest.fixture(autouse=True)
    def clean_root(self, ctk_root):
        yield
        for child in ctk_root.winfo_children():
            try:
                child.destroy()
            except Exception:
                pass

    def test_widgets_instantiation_and_lifecycle(self, ctk_root, tmp_path):
        mm = ModelManager()
        # Settings panel
        settings = SettingsPanel(ctk_root, model_manager=mm)
        settings.pack()
        current_settings = settings.get_settings()
        assert 'model_name' in current_settings
        assert current_settings['outscale'] >= 1.0

        # Progress panel
        progress = ProgressPanel(ctk_root)
        progress.pack()
        progress.update_progress(0.75, "Processing 75%")
        ctk_root.update_idletasks()

        # Queue panel
        queue = QueuePanel(ctk_root)
        queue.pack()
        sample_img = tmp_path / "item.png"
        Image.new('RGB', (10, 10), color='red').save(sample_img)
        queue.add_files([str(sample_img)])
        items = queue.get_items()
        assert len(items) == 1
        assert items[0].status == ItemStatus.QUEUED

    def test_queue_panel_lifecycle_and_clear_callback(self, ctk_root, tmp_path):
        cleared = []
        queue = QueuePanel(ctk_root, on_queue_cleared=lambda: cleared.append(True))
        queue.pack()
        img1 = tmp_path / "img1.png"
        img2 = tmp_path / "img2.png"
        Image.new('RGB', (10, 10)).save(img1)
        Image.new('RGB', (10, 10)).save(img2)
        queue.add_files([str(img1), str(img2)])
        assert queue.count == 2
        assert len(cleared) == 0

        # Remove first item
        queue.remove(0)
        assert queue.count == 1
        assert len(cleared) == 0

        # Remove second item (queue becomes empty)
        queue.remove(0)
        assert queue.count == 0
        assert len(cleared) == 1

        # Add and clear
        queue.add_files([str(img1)])
        assert queue.count == 1
        queue.clear()
        assert queue.count == 0
        assert len(cleared) == 2

    def test_queue_panel_context_menu_and_status_reset(self, ctk_root, tmp_path):
        queue = QueuePanel(ctk_root)
        queue.pack()
        img = tmp_path / "reset_test.png"
        Image.new('RGB', (10, 10)).save(img)
        queue.add_files([str(img)])
        queue.update_item_status(0, ItemStatus.ERROR, 0.5)
        assert queue.get_items()[0].status == ItemStatus.ERROR

        # Reset status via update_item_status (as done by context menu option)
        queue.update_item_status(0, ItemStatus.QUEUED, 0)
        assert queue.get_items()[0].status == ItemStatus.QUEUED

    def test_settings_panel_padding_and_denoise(self, ctk_root):
        mm = ModelManager()
        settings = SettingsPanel(ctk_root, model_manager=mm)
        settings.pack()
        s = settings.get_settings()
        assert 'tile_pad' in s
        assert 'pre_pad' in s

        settings.load_settings({"tile_pad": 20, "pre_pad": 5})
        s2 = settings.get_settings()
        assert s2['tile_pad'] == 20
        assert s2['pre_pad'] == 5

    def test_settings_panel_reset_to_defaults_and_tooltips(self, ctk_root):
        emitted_changes = {}
        mm = ModelManager()
        settings = SettingsPanel(
            ctk_root,
            model_manager=mm,
            on_settings_changed=lambda k, v: emitted_changes.update({k: v}),
        )
        settings.pack()
        settings.add_upscale_button(lambda: None)

        # Modify values
        settings.load_settings({
            "tile_pad": 42,
            "pre_pad": 16,
            "output_suffix": "test_suffix",
            "output_folder": "custom_dir",
        })
        s_custom = settings.get_settings()
        assert s_custom["tile_pad"] == 42
        assert s_custom["pre_pad"] == 16
        assert s_custom["suffix"] == "test_suffix"
        assert s_custom["output_folder"] == "custom_dir"

        # Verify tooltips populated
        assert len(settings._tooltips) >= 10

        # Trigger reset
        settings.reset_to_defaults()
        s_default = settings.get_settings()
        assert s_default["model_name"] == "RealESRGAN_x4plus"
        assert s_default["outscale"] == 4.0
        assert s_default["tile"] == 0
        assert s_default["tile_pad"] == 10
        assert s_default["pre_pad"] == 0
        assert s_default["suffix"] == "out"
        assert s_default["output_folder"] == "results"

        # Clean destruction
        settings.destroy()
        assert len(settings._tooltips) == 0

    def test_settings_panel_action_buttons_and_open_folder(self, ctk_root, tmp_path):
        mm = ModelManager()
        settings = SettingsPanel(ctk_root, model_manager=mm)
        settings.pack()
        settings.add_upscale_button(lambda: None)

        # Action buttons exist with hand2 cursors
        assert settings._browse_btn.cget("cursor") == "hand2"
        assert settings._open_folder_btn.cget("cursor") == "hand2"
        assert settings._reset_btn.cget("cursor") == "hand2"
        assert settings._upscale_btn.cget("cursor") == "hand2"
        assert settings._download_btn.cget("cursor") == "hand2"

        # Controls affordances: radios, dropdowns, checkboxes, and slider have hand2 cursors
        assert len(settings._category_radios) > 0
        for rb in settings._category_radios:
            assert rb.cget("cursor") == "hand2"

        assert settings._model_dropdown.cget("cursor") == "hand2"
        assert settings._scale_dropdown.cget("cursor") == "hand2"
        assert settings._tile_dropdown.cget("cursor") == "hand2"
        assert settings._alpha_dropdown.cget("cursor") == "hand2"
        assert settings._ext_dropdown.cget("cursor") == "hand2"
        assert settings._face_check.cget("cursor") == "hand2"
        assert settings._fp32_check.cget("cursor") == "hand2"
        assert settings._denoise_slider.cget("cursor") == "hand2"

        # Verify tooltips include shortcut hints
        upscale_tips = [t.text for t in settings._tooltips if "Return" in t.text]
        assert len(upscale_tips) >= 1
        open_folder_tips = [t.text for t in settings._tooltips if "Ctrl+Shift+O" in t.text]
        assert len(open_folder_tips) >= 1

        # Verify open folder action creates dir and executes cleanly under headless guard
        custom_out = tmp_path / "custom_output"
        settings._output_dir_var.set(str(custom_out))
        settings._open_output_folder_in_os()
        assert custom_out.exists()

        settings.destroy()

    def test_toolbar_and_tooltip(self, ctk_root):
        from gui.widgets.toolbar import Toolbar
        toolbar = Toolbar(
            ctk_root,
            on_open=lambda: None,
            on_save=lambda: None,
            on_open_output=lambda: None,
        )
        toolbar.pack()

        # Attribute exposure and cursors
        assert hasattr(toolbar, "_open_btn")
        assert hasattr(toolbar, "_save_btn")
        assert hasattr(toolbar, "_output_btn")
        assert hasattr(toolbar, "_about_btn")

        for btn in (toolbar._open_btn, toolbar._output_btn, toolbar._about_btn):
            assert btn.cget("cursor") == "hand2"

        # Tooltips tracking
        assert len(toolbar._tooltips) >= 4

        # Property accessors and save query
        assert toolbar.open_button is toolbar._open_btn
        assert toolbar.save_button is toolbar._save_btn
        assert toolbar.output_button is toolbar._output_btn
        assert toolbar.about_button is toolbar._about_btn
        assert not toolbar.is_save_enabled()

        # Save enabled/disabled and cursor state
        assert toolbar._save_btn.cget("state") == "disabled"
        toolbar.set_save_enabled(True)
        assert toolbar.is_save_enabled()
        assert toolbar._save_btn.cget("state") == "normal"
        assert toolbar._save_btn.cget("cursor") == "hand2"
        toolbar.set_save_enabled(False)
        assert toolbar._save_btn.cget("state") == "disabled"

        # About dialog creation, query, button attributes, and close helper
        assert not toolbar.is_about_open()
        toolbar._show_about()
        assert toolbar.is_about_open()
        assert toolbar._about_dialog is not None
        assert toolbar._about_dialog.winfo_exists()
        assert hasattr(toolbar._about_dialog, "_close_btn")
        assert hasattr(toolbar._about_dialog, "_gh_btn")
        assert hasattr(toolbar._about_dialog, "_upstream_btn")
        assert toolbar._about_dialog.bind("<Return>") is not None
        assert toolbar._about_dialog.bind("<Escape>") is not None
        toolbar.close_about()
        assert not toolbar.is_about_open()

        # Clean destruction
        toolbar.destroy()
        assert len(toolbar._tooltips) == 0

    def test_queue_panel_drag_and_drop_visual_indicator(self, ctk_root, tmp_path):
        dropped_files = []
        queue = QueuePanel(ctk_root, on_files_dropped=lambda files: dropped_files.extend(files))
        queue.pack()

        # Initially inactive
        assert not queue._is_drag_active
        assert queue.cget("border_color") == "#2b2b2b"

        # Drag enter activates indicator
        queue._on_drag_enter()
        assert queue._is_drag_active
        assert queue.cget("border_color") == "#3b82f6"
        assert queue._drop_banner.winfo_manager() == "pack"

        # Drag leave clears indicator
        queue._on_drag_leave()
        assert not queue._is_drag_active
        assert queue.cget("border_color") == "#2b2b2b"
        assert queue._drop_banner.winfo_manager() == ""

        # Drop files event
        img = tmp_path / "drop_test.png"
        Image.new('RGB', (10, 10)).save(img)

        class MockDndEvent:
            data = str(img)

        queue.set_drag_highlight(True)
        assert queue._is_drag_active
        queue._on_dnd_drop(MockDndEvent())
        assert not queue._is_drag_active
        assert queue.count == 1
        assert len(dropped_files) == 1
        assert dropped_files[0] == str(img)

    def test_tooltip_lifecycle(self, ctk_root):
        btn = ctk.CTkButton(ctk_root, text="Hover me")
        btn.pack()
        tip = ToolTip(btn, text="Helpful tip", delay_ms=50)
        assert tip.tip_window is None
        assert tip._after_id is None

        # Simulate enter
        tip._on_enter()
        assert tip._after_id is not None

        # Cancel timer on leave
        tip._on_leave()
        assert tip._after_id is None
        assert tip.tip_window is None

        # Show tip directly
        tip.show_tip()
        assert tip.tip_window is not None
        assert tip.tip_window.winfo_exists()

        # Hide tip
        tip.hide_tip()
        assert tip.tip_window is None
        tip.destroy()

    def test_thumbnail_tooltip_completed_and_error(self, ctk_root, tmp_path):
        out_img = tmp_path / "upscaled.png"
        Image.new("RGB", (64, 64), color="green").save(out_img)

        btn = ctk.CTkButton(ctk_root, text="Card")
        btn.pack()

        # Completed item thumbnail tooltip
        tip = ThumbnailToolTip(
            widget=btn,
            image_path=str(out_img),
            title="✓ Done: upscaled.png",
            details="Upscaled: 64 × 64 · 1 KB",
            delay_ms=50,
        )
        tip.show_tip()
        assert tip.tip_window is not None
        assert tip._cached_photo is not None
        tip.hide_tip()
        assert tip.tip_window is None
        tip.destroy()

        # Error diagnostic tooltip
        err_tip = ThumbnailToolTip(
            widget=btn,
            image_path="",
            title="✗ Failed: bad.png",
            error="Out of CUDA memory",
            delay_ms=50,
        )
        err_tip.show_tip()
        assert err_tip.tip_window is not None
        err_tip.hide_tip()
        assert err_tip.tip_window is None
        err_tip.destroy()

    def test_queue_panel_item_tooltip_integration(self, ctk_root, tmp_path):
        in_img = tmp_path / "input.png"
        Image.new("RGB", (32, 32), color="red").save(in_img)

        out_img = tmp_path / "output_upscaled.png"
        Image.new("RGB", (128, 128), color="green").save(out_img)

        queue = QueuePanel(ctk_root)
        queue.pack()
        queue.add_files([str(in_img)])

        # Queued item card and labels have pointer cursor affordance
        cards = [w for w in queue._list_frame.winfo_children() if isinstance(w, ctk.CTkFrame)]
        assert len(cards) >= 1
        assert cards[0].cget("cursor") == "hand2"
        for child in cards[0].winfo_children():
            if isinstance(child, ctk.CTkLabel):
                assert child.cget("cursor") == "hand2"

        # Queued item has tooltip
        assert len(queue._active_tooltips) == 1
        card_tip = queue._active_tooltips[0]
        assert isinstance(card_tip, ThumbnailToolTip)
        assert card_tip.title == f"Original: {in_img.name}"

        # Update to completed with output_path
        queue.update_item_status(0, ItemStatus.COMPLETED, 100.0, output_path=str(out_img))
        assert len(queue._active_tooltips) == 1
        completed_tip = queue._active_tooltips[0]
        assert isinstance(completed_tip, ThumbnailToolTip)
        assert "Done" in completed_tip.title
        assert "128" in completed_tip.details

        # Trigger show_tip
        completed_tip.show_tip()
        assert completed_tip.tip_window is not None

        # Clearing queue dismisses all tooltips
        queue.clear()
        assert len(queue._active_tooltips) == 0
        assert completed_tip.tip_window is None

    def test_queue_panel_keyboard_navigation(self, ctk_root, tmp_path, monkeypatch):
        f1 = tmp_path / "img1.png"
        f2 = tmp_path / "img2.png"
        f3 = tmp_path / "img3.png"
        for f in (f1, f2, f3):
            Image.new("RGB", (10, 10)).save(f)

        selected_events = []
        queue = QueuePanel(ctk_root, on_item_selected=lambda item: selected_events.append(item.filename))
        queue.pack()
        queue.add_files([str(f1), str(f2), str(f3)])
        assert queue.count == 3
        # First item is auto-selected when adding to an empty queue
        assert queue._selected_idx == 0
        assert len(selected_events) == 1
        assert selected_events[-1] == "img1.png"

        # Key down moves to next item
        queue._on_key_down()
        assert queue._selected_idx == 1
        assert selected_events[-1] == "img2.png"

        queue._on_key_down()
        assert queue._selected_idx == 2
        assert selected_events[-1] == "img3.png"

        # Key down at end stays at end
        queue._on_key_down()
        assert queue._selected_idx == 2

        # Key up moves back
        res = queue._on_key_up()
        assert res == "break"
        assert queue._selected_idx == 1
        assert selected_events[-1] == "img2.png"

        queue._on_key_up()
        assert queue._selected_idx == 0
        assert selected_events[-1] == "img1.png"

        # Key up at start stays at start
        queue._on_key_up()
        assert queue._selected_idx == 0

        # Delete removes current selected item
        res = queue._on_key_delete()
        assert res == "break"
        assert queue.count == 2
        # Remaining files are f2 and f3

        # Test text entry focused guard
        entry = ctk.CTkEntry(ctk_root)
        entry.pack()
        monkeypatch.setattr(queue, "focus_get", lambda: getattr(entry, "_entry", entry))
        assert queue._is_text_entry_focused()
        # When text entry is focused, navigation returns None without modifying selection
        prev_idx = queue._selected_idx
        assert queue._on_key_down() is None
        assert queue._selected_idx == prev_idx
        assert queue._on_key_delete() is None
        assert queue.count == 2

    def test_progress_panel_time_formatting(self):
        assert ProgressPanel._fmt_time(0) == "0s"
        assert ProgressPanel._fmt_time(45) == "45s"
        assert ProgressPanel._fmt_time(65) == "1m 05s"
        assert ProgressPanel._fmt_time(120) == "2m"
        assert ProgressPanel._fmt_time(3665) == "1h 01m"
        assert ProgressPanel._fmt_time(7200) == "2h 00m"
        assert ProgressPanel._fmt_time(-5) == "0s"
        assert ProgressPanel._fmt_time("invalid") == "0s"
        assert ProgressPanel._fmt_time(None) == "0s"

    def test_progress_panel_batch_progress_and_eta(self, ctk_root):
        progress = ProgressPanel(ctk_root)
        progress.pack()

        # Start batch with 3 items
        progress.start(cancel_callback=lambda: None, batch_total=3)
        assert progress._pct_label.cget("text") == "0%"
        assert progress._status_label.cget("text") == "Starting…"
        assert progress._batch_total == 3
        assert progress._batch_current == 1

        # Item 1 progress update (50% of item 1 in 3-item batch = 16.66% -> "16%")
        progress.update_batch(1, 3, "file1.png")
        progress.update_progress(50.0, "Upscaling…")
        assert progress._pct_label.cget("text") == "16%"
        assert "[1/3] file1.png: Upscaling…" in progress._status_label.cget("text")

        # Complete item 1 and record duration
        progress._item_durations.append(10.0)
        progress.item_finished()

        # Item 2 progress update ((1 + 0.5) / 3 = 50%)
        progress.update_batch(2, 3, "file2.png")
        progress.update_progress(50.0, "Upscaling…")
        assert progress._pct_label.cget("text") == "50%"
        assert "[2/3] file2.png: Upscaling…" in progress._status_label.cget("text")
        eta_text = progress._eta_label.cget("text")
        assert "ETA " in eta_text
        assert "/item)" in eta_text

        # Finish batch
        progress.finish("✓ Batch complete")
        assert progress._pct_label.cget("text") == "100%"
        assert progress._status_label.cget("text") == "✓ Batch complete"
        assert "Done in" in progress._eta_label.cget("text")

        # Reset
        progress.reset()
        assert progress._status_label.cget("text") == "Ready"
        assert progress._pct_label.cget("text") == ""
        assert progress._eta_label.cget("text") == ""
        assert len(progress._item_durations) == 0
        assert progress._batch_total == 1

    def test_progress_panel_cancel_button_cursor_tooltip_and_lifecycle(self, ctk_root):
        cancelled = []
        progress = ProgressPanel(ctk_root)
        progress.pack()

        # Verify cursor and tooltip
        assert progress._cancel_btn.cget("cursor") == "hand2"
        assert hasattr(progress, "_tooltips")
        assert len(progress._tooltips) >= 3
        assert hasattr(progress, "_status_tooltip")
        assert "status" in progress._status_tooltip.text.lower()
        assert hasattr(progress, "_bar_tooltip")
        assert "progress" in progress._bar_tooltip.text.lower()
        assert hasattr(progress, "_eta_tooltip")
        assert "estimated" in progress._eta_tooltip.text.lower()
        assert hasattr(progress, "_pct_tooltip")
        assert "percentage" in progress._pct_tooltip.text.lower()
        assert "cancel" in progress._cancel_tooltip.text.lower()
        assert len(progress._tooltips) >= 5

        # Verify public properties and initial query helpers
        assert progress.status_label is progress._status_label
        assert progress.eta_label is progress._eta_label
        assert progress.percent_label is progress._pct_label
        assert progress.progress_bar is progress._bar
        assert progress.cancel_button is progress._cancel_btn
        assert progress.is_active() is False
        assert progress.is_cancelling() is False
        assert progress.current_percent() == 0.0
        assert progress.batch_info() == (1, 1)
        assert progress.status_text() == "Ready"

        # Start with callback
        progress.start(cancel_callback=lambda: cancelled.append(True), batch_total=2)
        assert progress._cancel_btn.cget("state") == "normal"
        assert progress.is_active() is True
        assert progress.batch_info() == (1, 2)

        # Trigger cancel
        progress._on_cancel()
        assert cancelled == [True]
        assert progress._cancel_btn.cget("state") == "disabled"
        assert "Cancelling" in progress._status_label.cget("text")
        assert progress.is_cancelling() is True
        assert "Cancelling" in progress.status_text()

        # Reset restores normal state
        progress.reset()
        assert progress._cancel_btn.cget("state") == "normal"

        # Start also restores normal state
        progress._cancel_btn.configure(state="disabled")
        progress.start(cancel_callback=lambda: None)
        assert progress._cancel_btn.cget("state") == "normal"

        # Destroy cleans up tooltips
        progress.destroy()
        assert len(progress._tooltips) == 0

    def test_preview_canvas_zoom_controls_and_input_guards(self, ctk_root, monkeypatch):

        canvas = PreviewCanvas(ctk_root)
        canvas.pack()

        # Verify zoom controls
        assert hasattr(canvas, "_zoom_out_btn")
        assert hasattr(canvas, "_zoom_in_btn")
        assert hasattr(canvas, "_zoom_label")
        assert canvas._zoom_out_btn.cget("cursor") == "hand2"
        assert canvas._zoom_in_btn.cget("cursor") == "hand2"
        assert canvas._zoom_label.cget("cursor") == "hand2"
        assert canvas._zoom == 1.0
        assert canvas._zoom_label.cget("text") == "100%"

        # Zoom in
        canvas._zoom_in_btn.invoke()
        assert canvas._zoom == 1.25
        assert canvas._zoom_label.cget("text") == "125%"

        # Zoom out
        canvas._zoom_out_btn.invoke()
        assert canvas._zoom == 1.0

        # Load dummy input and output image
        img = Image.new("RGB", (100, 100), color="red")
        canvas.set_input_image(img)
        canvas.set_output_image(img)
        assert canvas._has_output is True
        initial_slider = canvas._slider_pos

        # Nudge without text focus
        res = canvas._nudge_slider_right()
        assert res == "break"
        assert canvas._slider_pos > initial_slider

        # Create text entry and focus it
        entry = ctk.CTkEntry(ctk_root)
        entry.pack()
        monkeypatch.setattr(canvas, "focus_get", lambda: getattr(entry, "_entry", entry))
        assert canvas._is_text_entry_focused() is True

        # When focused in text entry, slider nudges and toggle return None (no-op)
        assert canvas._nudge_slider_left() is None
        assert canvas._nudge_slider_right() is None
        assert canvas._toggle_slider() is None

        # Clean up
        canvas.destroy()
        entry.destroy()

    def test_preview_canvas_video_controls_cursors_and_tooltips(self, ctk_root):
        canvas = PreviewCanvas(ctk_root)
        canvas.pack()

        # Check cursor affordances on video controls
        assert canvas._timeline_slider.cget("cursor") == "hand2"
        assert canvas._prev_btn.cget("cursor") == "hand2"
        assert canvas._play_btn.cget("cursor") == "hand2"
        assert canvas._next_btn.cget("cursor") == "hand2"

        # Check tooltips attached
        assert hasattr(canvas, "_tip_timeline")
        assert "seek" in canvas._tip_timeline._get_text().lower()
        assert hasattr(canvas, "_tip_prev")
        assert "backward" in canvas._tip_prev._get_text().lower()
        assert hasattr(canvas, "_tip_next")
        assert "forward" in canvas._tip_next._get_text().lower()

        # Check dynamic play/pause tooltip text
        assert hasattr(canvas, "_tip_play")
        assert canvas._is_paused is True
        assert "play" in canvas._tip_play._get_text().lower()
        canvas._is_paused = False
        assert "pause" in canvas._tip_play._get_text().lower()

        # Check time label tooltip
        assert hasattr(canvas, "_tip_time")
        assert "playback time" in canvas._tip_time._get_text().lower()

        # Clean destruction
        canvas.destroy()

    def test_drop_zone_keyboard_focus_and_tooltips(self, ctk_root, monkeypatch):
        from gui.widgets.drop_zone import DropZone

        dropped_files = []
        dz = DropZone(ctk_root, on_files_dropped=lambda f: dropped_files.extend(f))
        dz.pack()

        assert dz.cget("cursor") == "hand2"
        assert dz._tooltip is not None
        assert "drag and drop" in dz.tooltip_text().lower()

        # Check child label properties
        assert dz.icon_label is dz._icon_label
        assert dz.title_label is dz._title_label
        assert dz.subtitle_label is dz._subtitle_label
        assert dz.formats_label is dz._formats_label

        # Focus in / out
        assert not dz.is_focused()
        dz._on_focus_in()
        assert dz._is_focused is True
        assert dz.is_focused() is True
        assert dz.cget("border_color") == "#3b82f6"

        dz._on_focus_out()
        assert dz._is_focused is False
        assert dz.is_focused() is False
        assert dz.cget("border_color") == "#444444"

        # Hover in / out
        dz._on_hover_enter()
        assert dz.cget("border_color") == "#666666"

        dz._on_hover_leave()
        assert dz.cget("border_color") == "#444444"

        # Keyboard activation via Return / Space
        clicked = {"count": 0}
        monkeypatch.setattr(dz, "_on_click", lambda: clicked.__setitem__("count", clicked["count"] + 1))
        res = dz._on_key_activate()
        assert res == "break"
        assert clicked["count"] == 1

        # Drag enter / leave
        assert not dz.is_dragging()
        dz._on_drag_enter(None)
        assert dz._is_dragging is True
        assert dz.is_dragging() is True
        assert dz.cget("border_color") == "#3b82f6"

        dz._on_drag_leave(None)
        assert dz._is_dragging is False
        assert dz.is_dragging() is False
        assert dz.cget("border_color") == "#444444"

        tt = dz._tooltip
        dz.destroy()
        assert dz._tooltip is None
        assert tt._bound_widgets == []

    def test_queue_panel_empty_state_and_button_tooltips(self, ctk_root, tmp_path):
        queue = QueuePanel(ctk_root)
        queue.pack()

        # Check action buttons attributes and cursors
        assert queue._add_files_btn.cget("cursor") == "hand2"
        assert queue._process_all_btn.cget("cursor") == "hand2"
        assert queue._clear_all_btn.cget("cursor") == "hand2"

        # Check tooltips attached to buttons
        assert len(queue._button_tooltips) == 3
        for tip in queue._button_tooltips:
            assert tip.text != ""

        # Check empty state placeholder rendered
        children = queue._list_frame.winfo_children()
        assert len(children) >= 1  # empty_frame present

        # Add a file, verify item card replaces empty placeholder
        img = tmp_path / "test_empty_state.png"
        Image.new('RGB', (10, 10)).save(img)
        queue.add_files([str(img)])
        assert queue.count == 1
        children_after_add = queue._list_frame.winfo_children()
        assert len(children_after_add) == 1  # 1 card

        # Clear queue, verify empty state restored
        queue.clear()
        assert queue.count == 0
        children_after_clear = queue._list_frame.winfo_children()
        assert len(children_after_clear) >= 1

        queue.destroy()

    def test_queue_panel_properties_and_query_helpers(self, ctk_root, tmp_path):
        queue = QueuePanel(ctk_root)
        queue.pack()

        # Check property exposure
        assert queue.count_label is queue._count_label
        assert queue.drop_banner is queue._drop_banner
        assert queue.drop_banner_label is queue._drop_banner_label
        assert queue.list_frame is queue._list_frame
        assert queue.add_files_button is queue._add_files_btn
        assert queue.process_all_button is queue._process_all_btn
        assert queue.clear_all_button is queue._clear_all_btn

        # Initial state queries
        assert queue.item_count() == 0
        assert queue.is_empty() is True
        assert queue.selected_index() == -1
        assert queue.selected_item() is None
        assert queue.is_drag_active() is False
        assert len(queue.button_tooltips()) == 3

        # Add files and query
        img1 = tmp_path / "panel_test1.png"
        img2 = tmp_path / "panel_test2.png"
        Image.new('RGB', (10, 10)).save(img1)
        Image.new('RGB', (10, 10)).save(img2)
        queue.add_files([str(img1), str(img2)])

        assert queue.item_count() == 2
        assert queue.is_empty() is False

        # Selection queries
        queue.select(1)
        assert queue.selected_index() == 1
        sel = queue.selected_item()
        assert sel is not None
        assert sel.path == str(img2)

        # Drag state
        queue.set_drag_highlight(True)
        assert queue.is_drag_active() is True
        queue.set_drag_highlight(False)
        assert queue.is_drag_active() is False

        queue.destroy()

    def test_queue_and_toolbar_shortcuts_and_explorer_guards(self, ctk_root, tmp_path):
        from unittest.mock import patch

        queue = QueuePanel(ctk_root)
        queue.pack()

        # Check button tooltips reflect shortcut hints
        tips = {btn: tip.text for btn, tip in zip([queue._add_files_btn, queue._process_all_btn, queue._clear_all_btn], queue._button_tooltips)}
        assert "Ctrl+O" in tips[queue._add_files_btn]
        assert "Ctrl+P" in tips[queue._process_all_btn] or "Ctrl+Enter" in tips[queue._process_all_btn]

        # Verify explorer headless guard does not launch subprocess
        test_file = tmp_path / "test_file.png"
        test_file.write_text("dummy", encoding="utf-8")
        with patch("subprocess.run") as mock_subproc, patch("subprocess.Popen") as mock_popen:
            queue._open_file_in_explorer(str(test_file))
            mock_subproc.assert_not_called()
            mock_popen.assert_not_called()

        queue.destroy()

        from gui.widgets.toolbar import Toolbar
        toolbar = Toolbar(ctk_root, on_open=lambda: None, on_save=lambda: None, on_open_output=lambda: None)
        toolbar.pack()
        tb_tips = [t.text for t in toolbar._tooltips]
        assert any("Ctrl+Shift+O" in t for t in tb_tips)
        assert any("F1" in t for t in tb_tips)

        # Verify about dialog tooltip tracking and cleanup
        toolbar._show_about()
        assert toolbar._about_dialog is not None
        assert len(toolbar._about_tooltips) == 3
        toolbar._about_dialog.destroy()
        ctk_root.update_idletasks()
        assert len(toolbar._about_tooltips) == 0

        toolbar.destroy()


    def test_real_esrgan_app_properties_and_query_helpers(self, monkeypatch):
        """Test RealESRGANApp public status widget properties and operational query helpers."""
        from unittest.mock import MagicMock, patch
        from gui.app import RealESRGANApp

        with patch("gui.app.ModelManager"), \
             patch("gui.app.UpscaleController") as mock_ctrl_cls:
            mock_ctrl = MagicMock()
            mock_ctrl.get_gpu_info.return_value = {
                "name": "NVIDIA GeForce RTX",
                "total_vram_gb": 8.0,
                "used_vram_gb": 2.0,
                "device": "cuda",
            }
            mock_ctrl.is_busy = False
            mock_ctrl_cls.return_value = mock_ctrl

            app = RealESRGANApp()
            app.withdraw()
            try:
                # Property accessors
                assert app.status_label is not None
                assert app.gpu_label is not None
                assert app.status_tooltip is not None
                assert app.gpu_tooltip is not None

                # Query helpers
                assert "Ready" in app.status_message()
                assert "NVIDIA" in app.gpu_info_text()
                assert app.is_batch_mode() is False
                assert app.is_upscaling() is False
                assert app.queue_count() == 0
                assert app.has_queue_items() is False

                # Changing states reflected in helpers
                mock_ctrl.is_busy = True
                assert app.is_upscaling() is True
                mock_ctrl.is_busy = False

                app._is_batch = True
                assert app.is_batch_mode() is True
                app._is_batch = False

                app.status_label.configure(text="Processing test image...")
                assert app.status_message() == "Processing test image..."
            finally:
                app._on_close()
                gc.collect()

    def test_real_esrgan_app_panel_properties_and_operational_helpers(self, tmp_path):
        """Test RealESRGANApp panel properties, drop zone visibility, and queue query helpers."""
        from unittest.mock import MagicMock, patch
        from gui.app import RealESRGANApp

        with patch("gui.app.ModelManager"), \
             patch("gui.app.UpscaleController") as mock_ctrl_cls:
            mock_ctrl = MagicMock()
            mock_ctrl.get_gpu_info.return_value = {
                "name": "NVIDIA GeForce RTX",
                "total_vram_gb": 8.0,
                "used_vram_gb": 2.0,
                "device": "cuda",
            }
            mock_ctrl.is_busy = False
            mock_ctrl_cls.return_value = mock_ctrl

            app = RealESRGANApp()
            app.withdraw()
            try:
                # Panel and widget properties
                assert app.upscale_button is not None
                assert app.toolbar_widget is not None
                assert app.queue_widget is not None
                assert app.settings_widget is not None
                assert app.preview_widget is not None
                assert app.progress_widget is not None
                assert app.drop_zone_widget is not None

                # Drop zone visibility state
                assert app.is_drop_zone_visible() is True
                app._hide_drop_zone()
                assert app.is_drop_zone_visible() is False
                app._show_drop_zone()
                assert app.is_drop_zone_visible() is True

                # Queue queries when empty
                assert app.selected_queue_item() is None
                assert app.selected_queue_index() == -1
                assert app.can_start_upscale() is False

                # Add dummy image file to queue
                img_path = tmp_path / "test_item.png"
                img = Image.new("RGB", (64, 64), color="green")
                img.save(img_path)

                app._on_files_received([str(img_path)])
                assert app.queue_count() == 1
                assert app.has_queue_items() is True
                assert app.is_drop_zone_visible() is False

                # Select the added item
                app.queue_widget.select(0)
                assert app.selected_queue_index() == 0
                item = app.selected_queue_item()
                assert item is not None
                assert item.filename == "test_item.png"
                assert app.can_start_upscale() is True

                # When upscale controller is busy, cannot start upscale
                mock_ctrl.is_busy = True
                assert app.can_start_upscale() is False
                mock_ctrl.is_busy = False
                assert app.can_start_upscale() is True
            finally:
                app._on_close()

    def test_app_shortcuts_and_status_bar_tooltips(self, monkeypatch):
        from unittest.mock import MagicMock, patch
        from gui.app import RealESRGANApp

        with patch("gui.app.ModelManager"), \
             patch("gui.app.UpscaleController") as mock_ctrl_cls:
            mock_ctrl = MagicMock()
            mock_ctrl.get_gpu_info.return_value = {
                "name": "NVIDIA GeForce RTX",
                "total_vram_gb": 8.0,
                "used_vram_gb": 2.0,
                "device": "cuda",
            }
            mock_ctrl.is_busy = False
            mock_ctrl_cls.return_value = mock_ctrl

            app = RealESRGANApp()
            app.withdraw()
            try:
                # Status bar tooltips exist
                assert hasattr(app, "_status_tooltip")
                assert app._status_tooltip is not None
                assert "status" in app._status_tooltip.text.lower()

                assert hasattr(app, "_gpu_tooltip")
                assert app._gpu_tooltip is not None
                assert "hardware" in app._gpu_tooltip.text.lower() or "vram" in app._gpu_tooltip.text.lower()

                # Process all shortcut handler
                processed = []
                monkeypatch.setattr(app, "_process_all", lambda: processed.append(True))
                app._on_process_all_shortcut()
                assert len(processed) == 1

                # Headless output folder guard does not call os.startfile
                with patch("os.startfile") as mock_startfile, patch("subprocess.Popen") as mock_popen:
                    app._open_output_folder()
                    mock_startfile.assert_not_called()
                    mock_popen.assert_not_called()
            finally:
                app._on_close()

    def test_settings_panel_properties_and_query_helpers(self, ctk_root):
        """Test SettingsPanel public widget properties and ergonomic query helpers."""
        mm = ModelManager()
        settings = SettingsPanel(ctk_root, model_manager=mm)
        settings.pack()
        settings.add_upscale_button(lambda: None)

        # Widget properties exist
        assert settings.upscale_button is not None
        assert settings.reset_button is not None
        assert settings.model_dropdown is not None
        assert len(settings.category_radios) >= 2
        assert settings.download_button is not None
        assert settings.browse_button is not None
        assert settings.open_folder_button is not None
        assert settings.scale_dropdown is not None
        assert settings.face_enhance_switch is not None
        assert settings.denoise_slider is not None
        assert settings.extension_dropdown is not None
        assert settings.tile_dropdown is not None

        # Query helpers
        assert settings.current_category() == "General"
        assert settings.current_model() != ""
        assert settings.current_scale() in (2.0, 4.0, 8.0)
        assert settings.is_face_enhance_enabled() is False
        assert isinstance(settings.is_denoise_enabled(), bool)
        assert isinstance(settings.denoise_strength(), float)
        assert settings.output_extension() == "auto"
        assert settings.is_upscale_enabled() is True

        # Toggle upscale enabled
        settings.set_upscale_button_state(False)
        assert settings.is_upscale_enabled() is False
        settings.set_upscale_button_state(True)
        assert settings.is_upscale_enabled() is True

    def test_preview_canvas_properties_and_query_helpers(self, ctk_root):
        """Test PreviewCanvas public widget properties, query helpers, and operational state."""
        canvas = PreviewCanvas(ctk_root)
        canvas.pack()

        # Widget properties exist
        assert canvas.canvas is not None
        assert canvas.zoom_frame is not None
        assert canvas.zoom_out_button is not None
        assert canvas.zoom_label is not None
        assert canvas.zoom_in_button is not None
        assert canvas.controls_frame is not None
        assert canvas.timeline_slider is not None
        assert canvas.prev_button is not None
        assert canvas.play_button is not None
        assert canvas.next_button is not None
        assert canvas.time_label is not None

        # Initial state query helpers
        assert canvas.has_input() is False
        assert canvas.has_output() is False
        assert canvas.is_video() is False
        assert canvas.is_paused() is True
        assert canvas.slider_position() == 0.5
        assert canvas.current_frame() == 0
        assert canvas.total_frames() == 0
        assert canvas.time_text() == "0:00 / 0:00"
        assert "100" in canvas.zoom_percent_text()

        # Tooltips dictionary query
        tips = canvas.button_tooltips()
        assert "zoom_out" in tips and "Ctrl+-" in tips["zoom_out"]
        assert "zoom_fit" in tips and "Ctrl+0" in tips["zoom_fit"]
        assert "zoom_in" in tips and "Ctrl++" in tips["zoom_in"]
        assert "timeline" in tips
        assert "prev" in tips
        assert "play" in tips
        assert "next" in tips
        assert "time" in tips

        # Load input image
        img_in = Image.new("RGB", (100, 100), color="blue")
        canvas.set_input_image(img_in)
        assert canvas.has_input() is True
        assert canvas.has_output() is False
        assert canvas.is_video() is False

        # Load output image
        img_out = Image.new("RGB", (200, 200), color="red")
        canvas.set_output_image(img_out)
        assert canvas.has_input() is True
        assert canvas.has_output() is True
        assert canvas.slider_position() == 0.5

        # Clear canvas
        canvas.clear()
        assert canvas.has_input() is False
        assert canvas.has_output() is False
        assert canvas.is_video() is False
        assert canvas.get_zoom() == 1.0

        canvas.destroy()

    def test_toolbar_button_texts_and_app_settings_query_helpers(self, monkeypatch):
        """Test toolbar button texts dictionary and app settings query accessors."""
        from unittest.mock import MagicMock, patch
        from gui.app import RealESRGANApp

        with patch("gui.app.ModelManager"), patch("gui.app.UpscaleController") as mock_ctrl_cls:
            mock_ctrl = MagicMock()
            mock_ctrl.get_gpu_info.return_value = {
                "name": "NVIDIA GeForce RTX 3080",
                "device": "cuda:0",
                "used_vram_gb": 2.1,
                "total_vram_gb": 10.0,
            }
            mock_ctrl.is_busy = False
            mock_ctrl_cls.return_value = mock_ctrl

            app = RealESRGANApp()
            app.withdraw()
            try:
                tb = app.toolbar_widget
                assert tb is not None

                texts = tb.get_button_texts()
                assert "open" in texts and len(texts["open"]) > 0
                assert "save" in texts and len(texts["save"]) > 0
                assert "output" in texts and len(texts["output"]) > 0
                assert "about" in texts and len(texts["about"]) > 0

                # Query helpers on RealESRGANApp
                model = app.selected_model()
                assert isinstance(model, str) and len(model) > 0

                category = app.selected_category()
                assert isinstance(category, str) and len(category) > 0

                scale = app.selected_scale()
                assert isinstance(scale, (int, float)) and scale > 0

                out_dir = app.output_directory()
                assert isinstance(out_dir, str)

                assert isinstance(app.is_face_enhance_enabled(), bool)
                assert isinstance(app.is_denoise_enabled(), bool)
            finally:
                app._on_close()
                gc.collect()

    def test_real_esrgan_app_fullscreen_and_action_triggers(self):
        """Verify RealESRGANApp fullscreen, settings accessors, and action triggers."""
        import gc
        from gui.app import RealESRGANApp
        from gui.widgets.queue_panel import QueueItem
        from unittest.mock import patch, MagicMock

        with patch("gui.app.ModelManager"), patch("gui.app.UpscaleController") as mock_ctrl_cls:
            mock_ctrl = MagicMock()
            mock_ctrl.get_gpu_info.return_value = {
                "name": "NVIDIA GeForce RTX 3080",
                "device": "cuda:0",
                "used_vram_gb": 2.1,
                "total_vram_gb": 10.0,
            }
            mock_ctrl.is_busy = False
            mock_ctrl_cls.return_value = mock_ctrl

            app = RealESRGANApp()
            app.withdraw()
            try:
                # Settings accessors
                assert isinstance(app.denoise_strength(), (int, float))
                assert isinstance(app.output_extension(), str)
                assert len(app.output_extension()) > 0

                # Fullscreen
                initial_fs = app.is_fullscreen()
                assert isinstance(initial_fs, bool)
                new_fs = app.trigger_toggle_fullscreen()
                assert new_fs != initial_fs
                toggled_back = app.trigger_toggle_fullscreen()
                assert toggled_back == initial_fs

                # Triggers on empty queue
                assert app.trigger_delete_selected() is False
                assert app.trigger_clear_queue() is False
                assert app.trigger_upscale() is False
                assert app.trigger_process_all() is False

                # Add items to queue
                item1 = QueueItem(path="C:/dummy/test1.png")
                item2 = QueueItem(path="C:/dummy/test2.png")
                app.queue_panel.add_item(item1)
                app.queue_panel.add_item(item2)
                assert app.queue_count() == 2
                assert app.has_queue_items() is True

                # Select and delete item
                app.queue_panel.select(0)
                assert app.selected_queue_index() == 0
                assert app.trigger_delete_selected() is True
                assert app.queue_count() == 1

                # Clear queue
                assert app.trigger_clear_queue() is True
                assert app.queue_count() == 0
                assert app.has_queue_items() is False

                # Test trigger_upscale and trigger_process_all when items present
                app.queue_panel.add_item(item1)
                app.queue_panel.select(0)
                with patch.object(app, "_start_upscale") as mock_start:
                    assert app.trigger_upscale() is True
                    mock_start.assert_called_once()

                with patch.object(app, "_process_all") as mock_batch:
                    assert app.trigger_process_all() is True
                    mock_batch.assert_called_once()
            finally:
                app._on_close()
                gc.collect()


    def test_real_esrgan_settings_panel_and_preview_canvas_helpers(self):
        """Test SettingsPanel setters, PreviewCanvas zoom/slider helpers, and App forwarded methods."""
        import gc
        from unittest.mock import patch, MagicMock
        from gui.app import RealESRGANApp

        with patch("gui.app.ModelManager"), patch("gui.app.UpscaleController") as mock_ctrl_cls:
            mock_ctrl = MagicMock()
            mock_ctrl.get_gpu_info.return_value = {
                "name": "NVIDIA GeForce RTX 3080",
                "device": "cuda:0",
                "used_vram_gb": 2.1,
                "total_vram_gb": 10.0,
            }
            mock_ctrl.is_busy = False
            mock_ctrl_cls.return_value = mock_ctrl

            app = RealESRGANApp()
            app.withdraw()
            try:
                # 1. Preview canvas zoom & slider helpers
                assert app.preview_has_input() is False
                assert app.preview_has_output() is False
                assert app.preview_slider_position() == 0.5
                assert "100%" in app.preview_zoom_percent_text()

                app.trigger_preview_zoom_in()
                app.trigger_preview_zoom_out()
                app.trigger_preview_zoom_fit()
                assert "100%" in app.preview_zoom_percent_text()

                app.set_preview_slider_position(0.25)
                assert app.preview_slider_position() == 0.25
                app.set_preview_slider_position(0.8)
                assert app.preview_slider_position() == 0.8

                # 2. Settings setters on App
                app.select_category("Anime")
                assert app.selected_category() == "Anime"

                app.select_category("General")
                assert app.selected_category() == "General"

                app.select_scale(2.0)
                assert app.selected_scale() == 2.0

                app.set_face_enhance(True)
                assert app.is_face_enhance_enabled() is True
                app.set_face_enhance(False)
                assert app.is_face_enhance_enabled() is False

                app.set_denoise_strength(0.75)
                assert app.denoise_strength() == 0.75

                app.select_output_extension("png")
                assert app.output_extension() == "png"

                # Reset settings
                app.trigger_reset_settings()
                assert app.selected_scale() == 4.0
            finally:
                app._on_close()
                gc.collect()

    def test_progress_panel_cancel_trigger_and_app_progress_helpers(self):
        """Test ProgressPanel cancel trigger and RealESRGANApp progress accessors."""
        import gc
        from unittest.mock import MagicMock, patch
        from gui.app import RealESRGANApp
        from gui.widgets.progress_bar import ProgressPanel
        import customtkinter as ctk

        root = ctk.CTk()
        root.withdraw()
        try:
            panel = ProgressPanel(root)
            cancelled = []
            panel.start(cancel_callback=lambda: cancelled.append(True), batch_total=2)
            assert panel.is_active() is True
            assert panel.is_cancelling() is False
            assert panel.trigger_cancel() is True
            assert len(cancelled) == 1
            assert panel.is_cancelling() is True
            assert panel.trigger_cancel() is False
            panel.destroy()
        finally:
            root.destroy()
            gc.collect()

        with patch("gui.app.ModelManager"), \
             patch("gui.app.UpscaleController") as mock_ctrl_cls:
            mock_ctrl = MagicMock()
            mock_ctrl.get_gpu_info.return_value = {
                "name": "NVIDIA GeForce RTX",
                "total_vram_gb": 8.0,
                "used_vram_gb": 2.0,
                "device": "cuda",
            }
            mock_ctrl.is_busy = False
            mock_ctrl_cls.return_value = mock_ctrl

            app = RealESRGANApp()
            app.withdraw()
            try:
                assert app.is_progress_active() is False
                assert app.progress_percent() == 0.0
                assert app.progress_status_text() == "Ready"
                assert app.progress_eta_text() == ""
                assert app.progress_percent_text() == ""

                # Simulate progress update
                app.progress.start(batch_total=1)
                assert app.is_progress_active() is True
                app.progress.update_progress(50.0, "Upscaling image...")
                assert app.progress_percent() == 50.0
                assert "Upscaling" in app.progress_status_text()
                assert "50%" in app.progress_percent_text()

                # Trigger cancel
                assert app.trigger_cancel_progress() is False  # not busy
                mock_ctrl.is_busy = True
                assert app.trigger_cancel_progress() is True
                mock_ctrl.cancel.assert_called_once()
            finally:
                app._on_close()
                gc.collect()

    def test_toolbar_and_drop_zone_triggers_and_app_helpers(self, tmp_path):
        """Test Toolbar and DropZone triggers, text inspection, and RealESRGANApp integration."""
        import gc
        from pathlib import Path
        from unittest.mock import MagicMock, patch
        from gui.app import RealESRGANApp
        from gui.widgets.toolbar import Toolbar
        from gui.widgets.drop_zone import DropZone
        import customtkinter as ctk

        root = ctk.CTk()
        root.withdraw()
        try:
            # DropZone tests
            dropped_files = []
            dz = DropZone(root, on_files_dropped=lambda f: dropped_files.extend(f))
            dz.pack()

            assert "📁" in dz.icon_text()
            assert "Drop images" in dz.title_text()
            assert "browse" in dz.subtitle_text()
            assert "Images:" in dz.formats_text()

            # trigger_browse safely no-ops in headless mode
            dz.trigger_browse()

            # trigger_drop_files
            test_img = str(tmp_path / "sample.png")
            Path(test_img).touch()
            assert dz.trigger_drop_files(["invalid_file.xyz"]) is False
            assert len(dropped_files) == 0

            assert dz.trigger_drop_files([test_img]) is True
            assert len(dropped_files) == 1
            assert dropped_files[0] == test_img

            dz.destroy()

            # Toolbar tests
            opened = []
            saved = []
            output_opened = []
            tb = Toolbar(
                root,
                on_open=lambda: opened.append(True),
                on_save=lambda: saved.append(True),
                on_open_output=lambda: output_opened.append(True),
            )
            tb.pack()

            tb.trigger_open()
            assert len(opened) == 1

            assert tb.is_save_enabled() is False
            assert tb.trigger_save() is False
            tb.set_save_enabled(True)
            assert tb.is_save_enabled() is True
            assert tb.trigger_save() is True
            assert len(saved) == 1

            tb.trigger_output_folder()
            assert len(output_opened) == 1

            assert tb.is_about_open() is False
            assert tb.about_dialog is None
            tb.trigger_about()
            assert tb.is_about_open() is True
            assert tb.about_dialog is not None
            tb.close_about()
            assert tb.is_about_open() is False

            tb.destroy()
        finally:
            root.destroy()
            gc.collect()

        # RealESRGANApp integration
        with patch("gui.app.ModelManager"), \
             patch("gui.app.UpscaleController") as mock_ctrl_cls:
            mock_ctrl = MagicMock()
            mock_ctrl.get_gpu_info.return_value = {
                "name": "NVIDIA GeForce RTX",
                "total_vram_gb": 8.0,
                "used_vram_gb": 2.0,
                "device": "cuda",
            }
            mock_ctrl.is_busy = False
            mock_ctrl_cls.return_value = mock_ctrl

            app = RealESRGANApp()
            app.withdraw()
            try:
                # Toolbar triggers
                app.trigger_open()
                app.trigger_open_output_folder()

                assert app.is_save_enabled() is False
                assert app.trigger_save() is False
                app.set_save_enabled(True)
                assert app.is_save_enabled() is True
                app.set_save_enabled(False)

                # About dialog triggers
                assert app.is_about_dialog_open() is False
                assert app.trigger_close_about() is False
                app.trigger_show_about()
                assert app.is_about_dialog_open() is True
                assert app.trigger_close_about() is True
                assert app.is_about_dialog_open() is False

                # Drop files trigger
                test_sample = str(tmp_path / "app_drop.png")
                Path(test_sample).touch()
                assert app.trigger_drop_files([test_sample]) is True
                assert app.queue_count() == 1
            finally:
                app._on_close()
                gc.collect()

    def test_queue_panel_reordering_triggers_and_app_queue_helpers(self, ctk_root, tmp_path):
        """Test QueuePanel item reordering (move_up, move_down), context menu, and app helpers."""
        from unittest.mock import MagicMock, patch
        from gui.widgets.queue_panel import QueuePanel, ItemStatus, QueueItem
        from gui.app import RealESRGANApp
        import gc

        # 1. Direct QueuePanel reordering and trigger tests
        panel = QueuePanel(ctk_root)
        try:
            assert panel.count_text() == "0 files"
            assert panel.item_count() == 0
            assert panel.item_paths() == []
            assert panel.item_filenames() == []
            assert panel.is_empty() is True

            f1 = str(tmp_path / "img1.png")
            f2 = str(tmp_path / "img2.png")
            f3 = str(tmp_path / "img3.png")
            Path(f1).touch()
            Path(f2).touch()
            Path(f3).touch()

            panel.add_files([f1, f2, f3])
            assert panel.item_count() == 3
            assert panel.item_paths() == [f1, f2, f3]
            assert panel.item_filenames() == ["img1.png", "img2.png", "img3.png"]
            assert panel.count_text() == "3 files"
            assert panel.item_status(0) == ItemStatus.QUEUED
            assert panel.is_item_video(0) is False

            # Selection triggers
            assert panel.trigger_select(1) is True
            assert panel.selected_index() == 1
            assert panel.trigger_select(99) is False

            # Move Up / Down
            assert panel.trigger_move_up(0) is False  # Cannot move top item up
            assert panel.trigger_move_up(1) is True
            assert panel.item_filenames() == ["img2.png", "img1.png", "img3.png"]
            assert panel.selected_index() == 0  # Selected index followed the item

            assert panel.trigger_move_down(2) is False  # Cannot move bottom item down
            assert panel.trigger_move_down(0) is True
            assert panel.item_filenames() == ["img1.png", "img2.png", "img3.png"]
            assert panel.selected_index() == 1

            # Keyboard navigation handlers
            assert panel._on_key_move_up() == "break"
            assert panel.selected_index() == 0
            assert panel._on_key_move_up() is None  # At top

            assert panel._on_key_move_down() == "break"
            assert panel.selected_index() == 1

            # Removal trigger
            assert panel.trigger_remove(1) is True
            assert panel.item_count() == 2
            assert panel.item_filenames() == ["img1.png", "img3.png"]

            # Action triggers
            panel.trigger_clear_all()
            assert panel.is_empty() is True
            assert panel.item_count() == 0
        finally:
            panel.destroy()
            gc.collect()

        # 2. RealESRGANApp queue integration helpers
        with patch("gui.app.ModelManager"),              patch("gui.app.UpscaleController") as mock_ctrl_cls:
            mock_ctrl = MagicMock()
            mock_ctrl.get_gpu_info.return_value = {
                "name": "NVIDIA GeForce RTX",
                "total_vram_gb": 8.0,
                "used_vram_gb": 2.0,
                "device": "cuda",
            }
            mock_ctrl.is_busy = False
            mock_ctrl_cls.return_value = mock_ctrl

            app = RealESRGANApp()
            app.withdraw()
            try:
                p1 = str(tmp_path / "a.png")
                p2 = str(tmp_path / "b.png")
                Path(p1).touch()
                Path(p2).touch()

                app.trigger_drop_files([p1, p2])
                assert app.queue_count() == 2
                assert app.queue_count_text() == "2 files"
                assert app.queue_item_filenames() == ["a.png", "b.png"]

                # App selection & move triggers
                assert app.trigger_select_queue_index(1) is True
                assert app.selected_queue_index() == 1

                assert app.trigger_move_queue_item_up(1) is True
                assert app.queue_item_filenames() == ["b.png", "a.png"]
                assert app.selected_queue_index() == 0

                assert app.trigger_move_queue_item_down(0) is True
                assert app.queue_item_filenames() == ["a.png", "b.png"]
                assert app.selected_queue_index() == 1

                assert app.trigger_remove_queue_index(0) is True
                assert app.queue_count() == 1
                assert app.queue_item_filenames() == ["b.png"]

                assert app.trigger_clear_queue() is True
                assert app.queue_count() == 0
            finally:
                app._on_close()
                gc.collect()

    def test_settings_panel_advanced_setters_and_about_dialog_triggers(self, ctk_root, tmp_path):
        """Test SettingsPanel advanced setters/triggers and About dialog action triggers."""
        from unittest.mock import MagicMock, patch
        from gui.widgets.settings_panel import SettingsPanel
        from gui.widgets.toolbar import Toolbar
        from gui.app import RealESRGANApp
        from gui.controllers.model_manager import ModelManager
        import gc

        # 1. SettingsPanel advanced queries, setters, and triggers
        mm = ModelManager()
        sp = SettingsPanel(ctk_root, mm)
        try:
            # Tile size
            assert sp.tile_size() == 256
            sp.set_tile_size(512)
            assert sp.tile_size() == 512
            sp.set_tile_size(0)
            assert sp.tile_size() == 0

            # Tile padding & pre padding
            assert sp.tile_padding() == 10
            sp.set_tile_padding(20)
            assert sp.tile_padding() == 20

            assert sp.pre_padding() == 0
            sp.set_pre_padding(5)
            assert sp.pre_padding() == 5

            # Output folder
            sp.set_output_folder(str(tmp_path))
            assert sp.output_folder() == str(tmp_path)

            # Suffix
            assert sp.suffix() == "out"
            sp.set_suffix("enhanced")
            assert sp.suffix() == "enhanced"

            # FP32 precision
            assert sp.is_fp32_enabled() is False
            sp.set_fp32_enabled(True)
            assert sp.is_fp32_enabled() is True

            # Headless triggers
            sp.trigger_browse_output_folder()  # Headless guard prevents blocking popup
            sp.trigger_open_output_folder()    # Headless guard prevents OS explorer spawn

            # Upscale trigger
            sp.add_upscale_button(lambda: None)
            sp.set_upscale_button_state(True)
            assert sp.is_upscale_enabled() is True
            # Upscale trigger invokes upscale button callback
            upscale_called = []
            sp._upscale_btn.configure(command=lambda: upscale_called.append(True))
            assert sp.trigger_upscale() is True
            assert len(upscale_called) == 1

            sp.set_upscale_button_state(False)
            assert sp.is_upscale_enabled() is False
            assert sp.trigger_upscale() is False
        finally:
            sp.destroy()
            gc.collect()

        # 2. Toolbar About dialog action triggers
        tb = Toolbar(
            ctk_root,
            on_open=lambda: None,
            on_save=lambda: None,
            on_open_output=lambda: None,
        )
        try:
            assert tb.is_about_open() is False
            assert tb.trigger_about_github() is False
            assert tb.trigger_about_upstream() is False
            assert tb.trigger_about_close() is False

            tb.trigger_about()
            assert tb.is_about_open() is True
            assert tb.about_dialog is not None

            # Test triggers with mocked browser open
            with patch("webbrowser.open_new_tab") as mock_browser:
                assert tb.trigger_about_github() is True
                assert tb.trigger_about_upstream() is True

            # Trigger close button
            assert tb.trigger_about_close() is True
            assert tb.is_about_open() is False
        finally:
            tb.destroy()
            gc.collect()

        # 3. RealESRGANApp integration helpers
        with patch("gui.app.ModelManager"), patch("gui.app.UpscaleController") as mock_ctrl_cls:
            mock_ctrl = MagicMock()
            mock_ctrl.get_gpu_info.return_value = {
                "name": "NVIDIA GeForce RTX",
                "total_vram_gb": 8.0,
                "used_vram_gb": 2.0,
                "device": "cuda",
            }
            mock_ctrl.is_busy = False
            mock_ctrl_cls.return_value = mock_ctrl

            app = RealESRGANApp()
            app.withdraw()
            try:
                # App tile size and output folder
                app.set_tile_size(128)
                assert app.tile_size() == 128

                custom_out = str(tmp_path / "app_out")
                app.set_output_folder(custom_out)
                assert app.output_folder() == custom_out
                app.trigger_browse_output_folder()

                # App about triggers
                assert app.is_about_dialog_open() is False
                assert app.trigger_about_github() is False
                app.trigger_show_about()
                assert app.is_about_dialog_open() is True

                with patch("webbrowser.open_new_tab"):
                    assert app.trigger_about_github() is True
                    assert app.trigger_about_upstream() is True

                assert app.trigger_about_close() is True
                assert app.is_about_dialog_open() is False
            finally:
                app._on_close()
                gc.collect()

    def test_settings_panel_download_model_error_recovery(self, ctk_root):
        """Ensure download errors surface cleanly without NameError and re-enable retry."""
        import threading
        import time
        from unittest.mock import patch

        mm = ModelManager()
        sp = SettingsPanel(ctk_root, mm)
        sp.pack()

        callback_errors = []
        orig_report = ctk_root.report_callback_exception
        ctk_root.report_callback_exception = lambda exc, val, tb: callback_errors.append(val)

        try:
            done_event = threading.Event()

            def _failing_download(name: str) -> str:
                try:
                    raise RuntimeError("Network timeout")
                finally:
                    done_event.set()

            with patch.object(mm, "download_model", side_effect=_failing_download):
                sp.trigger_download_model()
                assert done_event.wait(timeout=3.0)
                deadline = time.monotonic() + 2.0
                while time.monotonic() < deadline:
                    ctk_root.update()
                    if "Network timeout" in sp._model_status.cget("text"):
                        break
                    time.sleep(0.02)

            assert callback_errors == []
            assert "Network timeout" in sp._model_status.cget("text")
            assert sp._download_btn.cget("state") == "normal"

            # Verify subsequent retry success updates model status cleanly
            success_event = threading.Event()
            info = mm.get(sp._model_var.get())
            assert info is not None

            def _ok_download(name: str) -> str:
                info.downloaded = True
                success_event.set()
                return "ok.pth"

            with patch.object(mm, "download_model", side_effect=_ok_download):
                sp.trigger_download_model()
                assert success_event.wait(timeout=3.0)
                deadline = time.monotonic() + 2.0
                while time.monotonic() < deadline:
                    ctk_root.update()
                    if "Downloaded" in sp._model_status.cget("text"):
                        break
                    time.sleep(0.02)

            assert callback_errors == []
            assert "Downloaded" in sp._model_status.cget("text")
        finally:
            ctk_root.report_callback_exception = orig_report
            sp.destroy()

    def test_settings_panel_download_poll_cancel_and_model_switch_guard(self, ctk_root):
        """Ensure model switching ignores stale download errors and destroy cancels polling."""
        import threading
        import time
        from unittest.mock import patch

        mm = ModelManager()
        sp = SettingsPanel(ctk_root, mm)
        sp.pack()
        try:
            gate = threading.Event()
            done_event = threading.Event()

            def _slow_failing_download(name: str) -> str:
                gate.wait(timeout=3.0)
                try:
                    raise RuntimeError("Old model failed")
                finally:
                    done_event.set()

            with patch.object(mm, "download_model", side_effect=_slow_failing_download):
                sp.trigger_download_model()
                assert sp._download_poll_id is not None

                # Switch to another model while download is still in flight
                other_models = [m for m in mm.list_all() if m.name != sp._model_var.get()]
                assert other_models
                sp._on_model_changed(other_models[0].display_name)
                expected_status = sp._model_status.cget("text")

                gate.set()
                assert done_event.wait(timeout=3.0)
                deadline = time.monotonic() + 2.0
                while time.monotonic() < deadline and sp._download_poll_id is not None:
                    ctk_root.update()
                    time.sleep(0.02)

                assert "Old model failed" not in sp._model_status.cget("text")
                assert sp._model_status.cget("text") == expected_status

            # Destroying while a poll is pending must cancel _download_poll_id
            block_event = threading.Event()
            with patch.object(mm, "download_model", side_effect=lambda _n: block_event.wait(timeout=1.0)):
                sp.trigger_download_model()
                assert sp._download_poll_id is not None
                sp.destroy()
                assert sp._download_poll_id is None
                block_event.set()
        finally:
            try:
                if sp.winfo_exists():
                    sp.destroy()
            except Exception:
                pass

    def test_preview_canvas_play_video_frame_stops_when_destroyed(self, ctk_root, monkeypatch):
        """Ensure _play_video_frame stops cleanly without TclError when canvas is destroyed."""
        canvas = PreviewCanvas(ctk_root)
        canvas.pack()
        canvas._is_video = True
        canvas._is_paused = True
        canvas._video_fps = 30
        canvas._video_loop_id = "fake-id"

        monkeypatch.setattr(canvas, "winfo_exists", lambda: False)
        canvas._play_video_frame()
        assert canvas._video_loop_id is None

    def test_paused_video_does_not_spin_after_loop_and_context_menu_cleans_up(self, ctk_root, tmp_path, monkeypatch):
        """Ensure paused PreviewCanvas stops timer ticks, QueuePanel tracks/destroys context menus, and ToolTip unbinds."""
        canvas = PreviewCanvas(ctk_root)
        canvas.pack()
        canvas._is_video = True
        canvas._is_paused = True
        canvas._video_fps = 30
        canvas._play_video_frame()
        assert canvas._video_loop_id is None

        queue = QueuePanel(ctk_root)
        queue.pack()
        img = tmp_path / "menu_test.png"
        Image.new("RGB", (10, 10)).save(img)
        queue.add_files([str(img)])
        monkeypatch.setattr("tkinter.Menu.tk_popup", lambda self, x, y: None)
        event = type("E", (), {"x_root": 10, "y_root": 10})()
        queue._show_context_menu(event, 0)
        first_menu = queue._context_menu
        assert first_menu is not None
        assert first_menu.winfo_exists()
        queue._show_context_menu(event, 0)
        assert not first_menu.winfo_exists()
        assert queue._context_menu is not None
        queue.destroy()
        assert queue._context_menu is None

        tip = ToolTip(ctk_root, "hello")
        tip.destroy()
        assert tip._bound_widgets == []


def test_preview_canvas_playback_and_slider_triggers(tmp_path):
    from unittest.mock import patch, MagicMock
    from gui.app import RealESRGANApp
    with patch("gui.app.ModelManager"), patch("gui.app.UpscaleController") as mock_ctrl_cls:
        mock_ctrl = MagicMock()
        mock_ctrl.get_gpu_info.return_value = {
            "name": "NVIDIA GeForce RTX",
            "total_vram_gb": 8.0,
            "used_vram_gb": 2.0,
            "device": "cuda",
        }
        mock_ctrl.is_busy = False
        mock_ctrl_cls.return_value = mock_ctrl

        app = RealESRGANApp()
        app.withdraw()
        try:
            canvas = app.preview_widget
            # Slider triggers
            canvas.set_slider_position(0.5)
            assert canvas.slider_position() == 0.5
            assert app.preview_slider_position() == 0.5

            app.set_preview_slider_position(0.75)
            assert canvas.slider_position() == 0.75

            # With output enabled, nudge slider
            canvas._has_output = True
            initial_pos = canvas.slider_position()
            app.trigger_preview_nudge_slider_left()
            assert canvas.slider_position() < initial_pos

            app.trigger_preview_nudge_slider_right()
            assert canvas.slider_position() == initial_pos

            # Toggle slider trigger
            canvas.set_slider_position(0.5)
            app.trigger_preview_toggle_slider()
            assert canvas.slider_position() == 0.02
            app.trigger_preview_toggle_slider()
            assert canvas.slider_position() == 0.5

            # Video playback triggers (when idle/no video, they execute safely without crashing)
            app.trigger_preview_play_pause()
            app.trigger_preview_step_backward()
            app.trigger_preview_step_forward()
            canvas.trigger_seek(0)
        finally:
            app._on_close()
            gc.collect()


def test_advanced_settings_queue_status_and_app_file_save_triggers(tmp_path):
    """Test alpha upsampler settings, queue item status queries/triggers, and app file open/save triggers."""
    from unittest.mock import MagicMock, patch
    from gui.app import RealESRGANApp
    from gui.widgets.queue_panel import ItemStatus

    with patch("gui.app.ModelManager"), \
         patch("gui.app.UpscaleController") as mock_ctrl_cls:
        mock_ctrl = MagicMock()
        mock_ctrl.get_gpu_info.return_value = {
            "name": "NVIDIA GeForce RTX",
            "total_vram_gb": 8.0,
            "used_vram_gb": 2.0,
            "device": "cuda",
        }
        mock_ctrl.is_busy = False
        mock_ctrl_cls.return_value = mock_ctrl

        app = RealESRGANApp()
        app.withdraw()
        try:
            # SettingsPanel alpha_dropdown and alpha_upsampler
            assert app.settings_widget.alpha_dropdown is not None
            assert app.alpha_upsampler() == "realesrgan"
            app.set_alpha_upsampler("bicubic")
            assert app.alpha_upsampler() == "bicubic"
            assert app.settings_widget.alpha_upsampler() == "bicubic"

            # Advanced settings helpers on app
            assert app.suffix() == "out"
            app.set_suffix("enhanced")
            assert app.suffix() == "enhanced"

            assert app.tile_padding() == 10
            app.set_tile_padding(16)
            assert app.tile_padding() == 16

            assert app.pre_padding() == 0
            app.set_pre_padding(8)
            assert app.pre_padding() == 8

            assert app.is_fp32_enabled() is False
            app.set_fp32_enabled(True)
            assert app.is_fp32_enabled() is True

            # Ingest image using trigger_open_files
            test_img = tmp_path / "sample_test.png"
            Image.new("RGB", (64, 64), color="cyan").save(test_img)
            app.trigger_open_files([str(test_img)])

            assert app.queue_count() == 1
            queue = app.queue_widget
            assert queue.is_item_queued(0) is True
            assert queue.is_item_completed(0) is False
            assert queue.is_item_error(0) is False
            assert queue.is_item_processing(0) is False

            # Update item status to completed
            queue.update_item_status(0, ItemStatus.COMPLETED, 100)
            assert queue.is_item_completed(0) is True
            assert queue.is_item_queued(0) is False

            # Programmatically reset queue status
            assert app.trigger_reset_queue_item_status(0) is True
            assert queue.is_item_queued(0) is True
            assert queue.is_item_completed(0) is False

            # Programmatically trigger explorer opening (headless-safe)
            assert app.trigger_open_queue_item_in_explorer(0) is True

            # Programmatically trigger save output
            out_img = tmp_path / "sample_test_out.png"
            Image.new("RGB", (128, 128), color="blue").save(out_img)
            item = queue.get_selected()
            assert item is not None
            queue.update_item_status(0, ItemStatus.COMPLETED, 100, str(out_img))

            saved_dest = tmp_path / "saved_export.png"
            assert app.trigger_save_output(str(saved_dest)) is True
            assert saved_dest.exists()
        finally:
            app._on_close()
            gc.collect()


def test_worker_error_batch_completion_and_selection_save_sync(tmp_path):
    """Verify error propagation, batch completion state preservation, and selection Save As sync."""
    from unittest.mock import MagicMock, patch
    from gui.app import RealESRGANApp
    from gui.controllers.upscale_controller import MsgType, WorkerMessage

    with patch("gui.app.ModelManager"), \
         patch("gui.app.UpscaleController") as mock_ctrl_cls, \
         patch("tkinter.messagebox.showwarning") as mock_warn:
        mock_ctrl = MagicMock()
        mock_ctrl.get_gpu_info.return_value = {
            "name": "NVIDIA GeForce RTX",
            "total_vram_gb": 8.0,
            "used_vram_gb": 2.0,
            "device": "cuda",
        }
        mock_ctrl.is_busy = False
        mock_ctrl_cls.return_value = mock_ctrl

        app = RealESRGANApp()
        app.withdraw()
        try:
            img1 = tmp_path / "first.png"
            img2 = tmp_path / "second.png"
            out1 = tmp_path / "first_out.png"
            Image.new("RGB", (32, 32), color="red").save(img1)
            Image.new("RGB", (32, 32), color="green").save(img2)
            Image.new("RGB", (64, 64), color="blue").save(out1)

            app.trigger_open_files([str(img1), str(img2)])
            assert app.queue_count() == 2

            # 1. Single-item batch failure must preserve error state after BATCH_COMPLETE
            app._is_batch = False
            app._batch_total = 1
            app._batch_completed_count = 0
            app._batch_error_count = 0
            app._last_error_text = ""
            app.settings_panel.set_upscale_button_state(False)
            app.progress.start(batch_total=1)

            oom_msg = "GPU out of memory! Try setting Tile Size to 256."
            app._on_worker_message(WorkerMessage(MsgType.ERROR, {"error": oom_msg, "item_index": 0}))
            app._on_worker_message(WorkerMessage(MsgType.BATCH_COMPLETE, {"total": 1}))

            mock_warn.assert_not_called()
            assert app.progress_status_text().startswith("❌")
            assert "out of memory" in app.progress_status_text().lower()
            assert app.is_save_enabled() is False
            assert app.settings_panel.is_upscale_enabled() is True
            assert app.queue_widget.is_item_error(0) is True
            assert app.queue_widget.get_items()[0].error == oom_msg

            # Resetting status clears item.error
            assert app.trigger_reset_queue_item_status(0) is True
            assert app.queue_widget.is_item_queued(0) is True
            assert app.queue_widget.get_items()[0].error is None

            # 2. Multi-item batch partial failure reports exact succeeded/failed counts
            app._is_batch = True
            app._batch_total = 2
            app._batch_completed_count = 0
            app._batch_error_count = 0
            app._last_error_text = ""
            app.settings_panel.set_upscale_button_state(False)
            app.progress.start(batch_total=2)

            app._on_worker_message(
                WorkerMessage(
                    MsgType.COMPLETE,
                    {"input_path": str(img1), "output_path": str(out1), "item_index": 0},
                )
            )
            app._on_worker_message(
                WorkerMessage(
                    MsgType.ERROR,
                    {"error": "Corrupt frame", "item_index": 1},
                )
            )
            app._on_worker_message(WorkerMessage(MsgType.BATCH_COMPLETE, {"total": 2}))

            assert app.is_batch_mode() is False
            assert app.settings_panel.is_upscale_enabled() is True
            assert "1/2 succeeded, 1 failed" in app.progress_status_text()
            assert "1/2 succeeded, 1 failed" in app.status_message()
            assert app.queue_widget.is_item_completed(0) is True
            assert app.queue_widget.is_item_error(1) is True
            assert app.queue_widget.get_items()[1].error == "Corrupt frame"

            # 3. Selection switches sync Save As state and clear preview on missing input
            assert app.trigger_select_queue_index(0) is True
            assert app.is_save_enabled() is True
            assert app.preview_has_input() is True
            assert app.preview_has_output() is True

            assert app.trigger_select_queue_index(1) is True
            assert app.is_save_enabled() is False
            assert app.preview_has_output() is False

            # Missing source file clears preview instead of leaving stale image
            img2.unlink()
            assert app.trigger_select_queue_index(1) is True
            assert app.preview_has_input() is False
            assert app.is_save_enabled() is False

            # Previewing completed files releases image handles immediately (no Windows lock leak)
            # and polling stops cleanly if the window is destroyed mid-poll.
            assert app.trigger_select_queue_index(0) is True
            assert app.preview_has_input() is True
            assert app.preview_has_output() is True
            img1.unlink()
            out1.unlink()
            assert not img1.exists()
            assert not out1.exists()

            app.upscale_ctrl.poll.side_effect = lambda: app.destroy()
            app._poll_worker()
            assert app._poll_id is None
        finally:
            try:
                if app.winfo_exists():
                    app._on_close()
            except Exception:
                pass
            gc.collect()


def test_preview_canvas_unbinds_toplevel_shortcuts_and_releases_failed_video(monkeypatch, tmp_path):
    """Destroying PreviewCanvas unbinds toplevel shortcuts and failed VideoCapture handles are released."""
    from unittest.mock import MagicMock
    from gui.widgets import preview_canvas as pc_mod

    root = ctk.CTk()
    root.withdraw()
    try:
        sentinel_id = root.bind("<space>", lambda e: None, add="+")
        canvas = PreviewCanvas(root)
        bindings = list(canvas._top_bindings)
        assert len(bindings) == 6
        assert all(fid in root.bind(seq) for _t, seq, fid in bindings)

        # Failed VideoCapture is released and video state resets cleanly
        failed_cap = MagicMock()
        failed_cap.isOpened.return_value = False
        monkeypatch.setattr(pc_mod.cv2, "VideoCapture", lambda *_a, **_kw: failed_cap)
        canvas.set_input_video(str(tmp_path / "missing.mp4"))
        assert failed_cap.release.called
        assert canvas._input_video_cap is None
        assert canvas._is_video is False

        canvas.set_output_video(str(tmp_path / "missing_out.mp4"))
        assert canvas._output_video_cap is None
        assert canvas._has_output is False

        # _step_forward on 0-frame video never goes negative
        canvas._is_video = True
        canvas._total_frames = 0
        canvas._current_frame = 0
        canvas._step_forward()
        assert canvas.current_frame() == 0

        # Destroying PreviewCanvas unbinds its toplevel shortcuts while preserving caller bindings
        canvas.destroy()
        assert canvas._top_bindings == []
        assert all(fid not in root.bind(seq) for _t, seq, fid in bindings)
        assert sentinel_id in root.bind("<space>")
        canvas._on_zoom_in_shortcut()
        canvas._on_zoom_out_shortcut()
        canvas._on_zoom_fit_shortcut()
        canvas._nudge_slider_left()
        canvas._nudge_slider_right()
        canvas._toggle_slider()
        root.unbind("<space>", sentinel_id)
    finally:
        root.destroy()

