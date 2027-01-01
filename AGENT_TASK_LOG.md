# Agent Task Log - Continuous Improvement

Shared continuity file for automated maintenance runs. Multiple agents may work this file; always append, never overwrite another agent's entries. Agent should roll over to a new file weekly.

## Summary (update every run)

- 2026-12-30: GUI-20261230-accented-paths - photos in folders or files with accents now open and save on Windows. See GUI_UX_TASK_LOG.md. PR #15, reviewed again and merged 2026-12-31 (3c3c992).

- 2026-12-30T15:22:00Z: Unbound `PreviewCanvas` toplevel keyboard shortcuts in `destroy()`, guarded shortcut/render handlers after destruction, released failed `VideoCapture` handles and clamped empty-video `_step_forward()` in `gui/widgets/preview_canvas.py`, cleaned up status/GPU tooltips in `RealESRGANApp.destroy()` (`gui/app.py`), and verified in `tests/test_gui.py`. See `GUI_UX_TASK_LOG.md`.

- 2026-12-28T20:27:00Z: Stopped paused `PreviewCanvas` timer spinning in `gui/widgets/preview_canvas.py`, tracked and destroyed `QueuePanel` right-click `tk.Menu` handles in `gui/widgets/queue_panel.py`, cleaned up all `ToolTip` event bindings and `ThumbnailToolTip` cached images in `gui/widgets/tooltip.py`, and verified in `tests/test_gui.py`. See `GUI_UX_TASK_LOG.md`.

- 2026-12-23T22:23:00Z: Closed `PIL.Image` file handles immediately via context managers in `RealESRGANApp._on_worker_message()` and `_on_queue_item_selected()`, hardened `_poll_worker()`, `_on_close()`, and `PreviewCanvas._stop_video()` teardown timer handling, and verified immediate Windows file release in `tests/test_gui.py`. See `GUI_UX_TASK_LOG.md`.

- 2026-12-23: Guarded `PreviewCanvas._play_video_frame()` against destroyed widgets (`winfo_exists()` / `tk.TclError`), removed unused `F401` imports in `gui/app.py`, `gui/controllers/model_manager.py`, and `gui/widgets/preview_canvas.py`, and added regression test in `tests/test_gui.py`. See `GUI_UX_TASK_LOG.md`.

- 2026-12-22: GUI-20261222-same-name - files with the same name no longer replace each other's result. See GUI_UX_TASK_LOG.md.
- 2026-12-21: GUI-20261221-queue-results - upscale results stay with their own file when the queue is edited during a run. See GUI_UX_TASK_LOG.md.
- 2026-12-08: Tracked and cancelled SettingsPanel._download_poll_id on destroy and model switches, guarded stale download callbacks, and widened torchvision compatibility shim error handling. 49 passed in tests/test_gui.py.
- 2026-12-05: Fixed worker error and batch completion state handling in RealESRGANApp, propagated QueueItem.error diagnostics in QueuePanel, guarded OOM warning dialog in headless runs, and synced PreviewCanvas/Save As state on queue selection. All 51 non-CUDA tests passed (3 skipped).
- 2026-12-05: Fixed SettingsPanel._on_download_model NameError on exception closure, moved worker-to-UI notification to thread-safe Queue polling, re-enabled Download button on failure, and added error-recovery unit test. All 50 non-CUDA tests passed (3 skipped).
- 2026-12-21: ModelManager now treats the DNI model (realesr-general-x4v3) as downloaded only when its wdn companion weight is present, and downloads just the missing files. 3 new tests.
- 2026-12-20: Upscale controller now rebuilds its cached upsampler when tile size, padding, precision, GPU or denoise strength change (they were silently ignored after the first job). 8 new tests.
- 2026-12-18: Fixed video metadata for MKV/WebM - no frame count (progress ran past 100 %, "Frame 57/1") and any "N/A" ffprobe value failed the whole video job. 12 new tests; 63 passed, 2 pre-existing env failures.
- 2026-12-17: Hardened Config persistence - shared mutable defaults (recent files leaking, reset not clearing), crash on non-object JSON, wrong-typed values, and non-atomic save that truncated config.json on a failed write. 53 GUI/config tests run, 51 passed, 2 pre-existing env failures.
- 2026-11-18: Added SettingsPanel alpha upsampler property & queries/setters, QueuePanel item status queries and reset/explorer triggers, RealESRGANApp programmatic open/save triggers & advanced settings helpers, and hardened Windows CRT stdio limits (8192 ucrtbase / 2048 msvcrt). All 46 tests passed.
- 2026-11-17: Added PreviewCanvas video playback triggers, comparison slider nudge and toggle triggers, set_slider_position render fix, and RealESRGANApp preview helpers. All 45 tests passed.
- 2026-11-17: Added SettingsPanel advanced setters and triggers, Toolbar About dialog triggers, headless browser/folder dialog guards, and conftest config isolation. All 44 tests passed.
- 2026-11-08: Added QueuePanel item reordering (move_up, move_down), context menu actions, Alt+Up/Down keyboard navigation, programmatic triggers, and RealESRGANApp queue helper methods. All 43 tests passed.
- 2026-11-08: Added ProgressPanel cancel trigger and RealESRGANApp progress query accessors and cancellation trigger; hardened Windows Tcl/Tk stdio file descriptor allocation with ucrtbase maxstdio and test garbage collection. All 41 tests passed.
- 2026-11-08: Added SettingsPanel and PreviewCanvas ergonomic setters, triggers, and RealESRGANApp preview helpers. All 43 tests passed (3 skipped).
- 2026-11-07: Added RealESRGANApp fullscreen, queue triggers, upscale actions, settings accessors, and unit tests. All 42 tests passed (3 skipped).
- 2026-11-07: Hardened RealESRGANApp timer lifecycle with polling handle cancellation on destroy, normalized Tcl/Tk paths with forward slashes, and raised Windows stdio limit. All 41 tests passed (3 skipped).
- 2026-11-05: Added Toolbar button texts accessor, RealESRGANApp settings query helpers, and unit tests. All 38 GUI tests passed.
- 2026-11-05: Enhanced RealESRGANApp with panel widget properties, drop zone visibility checks, and queue query helpers. All 37 GUI tests passed.
- 2026-11-05: Enhanced RealESRGANApp with public status widget properties, operational state query helpers, and unit tests. All 39 tests passed (3 skipped).
- 2026-11-04: Enhanced PreviewCanvas with public widget properties, playback and zoom state query helpers, and button tooltips dictionary. All 38 tests passed (3 skipped).
- 2026-11-04: Enhanced Toolbar with public child widget properties and is_save_enabled query helper. All 34 GUI tests passed.
- 2026-11-04: Enhanced QueuePanel with public child widget properties and operational state query helpers. All 33 GUI tests passed.
- 2026-10-26: Enhanced ProgressPanel with public child widget properties and operational state query helpers. All 32 GUI tests passed.

- 2026-10-26: Enhanced DropZone with focus/drag state queries, child label properties, and tooltip accessor. All 32 GUI tests passed.

- 2026-10-26: Enhanced Toolbar About dialog query and close helpers, button attributes, and shortcut tooltips. All 32 GUI tests passed.

- 2026-10-25: Added ProgressPanel ETA and percentage label tooltips and expanded unit test coverage. All 32 GUI tests passed.

- 2026-10-22: Enhanced DropZone tooltip disposal lifecycle, added ToolTip hide alias, and standardized em/en dashes across all modules. All 32 GUI tests passed.

- 2026-10-22: Added ProgressPanel status label and progress bar tooltips, hardened time formatting against non-numeric values, and standardized hyphens. All 32 GUI tests passed.

- 2026-10-20: Enhanced QueuePanel item cards and labels with pointer cursors, added Return key shortcut to AboutDialog, and guarded modal grab_set and browser launch in headless test environments. All 32 GUI tests passed.

- 2026-10-14: Enhanced SettingsPanel option menus, radio buttons, checkboxes, and slider with pointer affordances, added Return and Ctrl+Shift+O shortcut hints, and standardized hyphens. All 32 GUI tests passed.

- 2026-10-14: Added Process All shortcuts, F1 help, status bar tooltips, and headless file explorer guards. All 32 GUI tests passed.

- 2026-10-06: Added pointer hand cursors and descriptive tooltips to video playback controls in PreviewCanvas with clean lifecycle disposal. All 30 GUI tests passed.

## Needs human

## In Progress
- 2027-01-01T00:24Z | Claude | GUI-20270101-alpha-setting | claude/epic-hawking-letatc | base b99352e | The Alpha Channel choice in Settings has no effect. See GUI log.

## Completed

- 2026-12-22T22:17:00Z | Dot | GUI-20261222-safe-save-as | base f1430fa | protect sources and existing file bytes during Save As; CI pending.
  [Reconciled 2026-12-31 by Claude: PR #12 merged]

- 2026-12-27 | Claude | GUI-20261222-safe-save-as | review with master 193ff461 and #13 on Linux: confirmed master can overwrite a queued original through Save As, and this branch refuses it. Fixed: saved copies became private (0600) on Linux and macOS, now they keep the permissions of the result. New test fails without the fix. Linux suite: only 2 tests fail, also on master (need `os.startfile` and a window manager). Drag and drop was off in these runs.
  [Reconciled 2026-12-31 by Claude: PR #12 merged]

### 2026-12-20 - Preview thumbnails: transparency and 16-bit images (gui/utils/image_utils.py)
Status: in progress (Claude) - see Completed.
  [Reconciled 2026-12-31 by Claude: the entry itself points to its Completed record]

- 2026-12-28T00:40:00Z | Claude | GUI-20261228-phone-rotation | base 7f94030 | claude/epic-hawking-1dwmh1 | Rotation of phone photos and videos. See GUI_UX_TASK_LOG.md. Implemented, PR waits for a second-run review.

- 2026-12-22T23:44:00Z | Dot | PACKAGE-20261222-gui-install | base f1430fa | Correct fork installation and invalid package requirement metadata. Baseline wheel metadata failed on pip extra-index directive; fixed wheel builds and all 13 metadata dependencies verified locally. Windows clean install/launch CI pending; no model inference, release or merge.

### 2026-12-08 UTC - Track SettingsPanel download poll timer, isolate model switches, and widen torchvision shim guard
Status: **done** (Antigravity)
- gui/widgets/settings_panel.py: Added _download_poll_id, _download_generation, and _cancel_download_poll() called before new downloads and in destroy(); ignored stale download results when the user switches models mid-download.
- gui/controllers/upscale_controller.py & tests/conftest.py: Widened torchvision.transforms.functional compatibility shim catch to (ImportError, RuntimeError, OSError).
- tests/test_gui.py: Added test_settings_panel_download_poll_cancel_and_model_switch_guard.
- Validation: ruff check clean; QT_QPA_PLATFORM=offscreen python -m pytest tests/test_gui.py -q --tb=short (49 passed in 47.35s, 0 errors).

### 2026-12-05 UTC - Fix worker error and batch completion state handling, queue error diagnostics propagation, and selection preview/Save As sync
Status: **done** (Antigravity)
- gui/widgets/queue_panel.py: Added optional error parameter to update_item_status() so ItemStatus.ERROR stores error diagnostics on QueueItem.error and non-error statuses clear it.
- gui/app.py: Tracked _batch_error_count and _last_error_text across _start_upscale() and _process_all(); updated _on_worker_message() so BATCH_COMPLETE preserves ERROR state on failed runs, reports exact succeeded/failed counts on partial batches, passes error text to QueuePanel, and guards OOM warning popups in headless runs; updated _on_queue_item_selected() to sync Save As state and clear stale previews for missing files.
- tests/test_gui.py: Added test_worker_error_batch_completion_and_selection_save_sync covering single-item error preservation, partial batch reporting, QueueItem.error propagation/reset, headless OOM guard, and selection Save As/preview sync.
- Validation: ruff check gui/ tests/ --select F821,F822,F823,E9,F63,F7,B023 passed; pytest tests/ -v --tb=short passed (51 passed, 3 skipped).

### 2026-12-05 UTC - Fix SettingsPanel model download error callback NameError and locked retry button
Status: **done** (Antigravity)
- gui/widgets/settings_panel.py: Added wraplength=240 to _model_status; refactored _on_download_model() to communicate background thread outcomes via queue.Queue + main-thread after() polling, displaying errors in #ef4444 and re-enabling _download_btn on failure.
- tests/test_gui.py: Added test_settings_panel_download_model_error_recovery asserting zero Tk callback exceptions, error message rendering, retry button state restoration, and subsequent retry success.
- Validation: ruff check gui/ tests/ --select F821,F822,F823,E9,F63,F7,B023 passed; pytest tests/ -v passed (50 passed, 3 skipped).

### 2026-12-21 - General v3 model reported downloaded without its denoise companion (gui/controllers/model_manager.py)
Status: **done** (Claude) - PR: see GitHub (branch claude/epic-hawking-ct00vn)
- Root cause: `refresh()` marked a model downloaded if `<name>.pth` existed; realesr-general-x4v3 also needs realesr-general-wdn-x4v3.pth for any denoise strength != 1 (default 0.5), so with only the main file the job skipped the download and failed on the missing wdn path.
- Solution: `missing_files()` checks every URL's target; `refresh()` requires all present; `download_model` fetches only missing files.
- Validation: tests/test_model_manager.py (3 new) plus config/image/video/upsampler-cache tests: 27 passed, 1 skipped. tests/test_gui.py not runnable here (no tkinter), torch absent.

### 2026-12-20 - Stale upsampler cache ignored changed settings (gui/controllers/upscale_controller.py)
Status: **done** (Claude) - PR link: https://github.com/leonardolv/Real-ESRGAN-GUI/pull/3
- Root cause: `_get_upsampler` reused the cached RealESRGANer whenever the model name matched, and `app.py` only invalidated the cache on a model change. Tile size, tile padding, pre-pad, FP32/half, GPU id and (for realesr-general-x4v3) denoise strength are baked in at construction, so after the first job in a session changing them had no effect (e.g. setting Tile 256 after an out-of-memory error still ran untiled and failed again).
- Solution: cache key `_upsampler_key(job)` over all construction-time settings (denoise only for the DNI model); cache is reused only when the key matches.
- Validation: new tests/test_upsampler_cache.py (8 tests, 6 fail on the old code). test_config_store + test_video_utils + new file: pass. tests/test_gui.py could not run here (no tkinter in this sandbox); torch is stubbed in the new test when absent.

### 2026-12-20 - Preview thumbnails for transparent palette/LA and 16-bit images (gui/utils/image_utils.py)
Status: **done** (Claude) - PR: see GitHub (branch claude/epic-hawking-y4cj8t)
- Root cause: `generate_thumbnail` only composited RGBA onto the dark background. LA and palette images with a `transparency` entry showed the colour hidden under transparent pixels (white / red squares), 16-bit greyscale PNG/TIFF went through `convert("RGB")`, which clips everything above 255 (most of the image white), and the file handle stayed open until GC (locks the file on Windows).
- Solution: `_to_preview_rgb` composites any transparency onto the preview background and scales 16-bit/float greyscale to 8 bit; the file is opened in a `with` block and uses JPEG `draft` for fast large-photo thumbnails.
- Validation: new tests/test_image_utils.py (5 tests, 3 fail on old code); with test_video_utils and test_config_store: 24 passed. GUI tests (tests/test_gui.py) could not run: this sandbox has no tkinter/torch/basicsr.

### 2026-12-18 - Video metadata for MKV/WebM and "N/A" ffprobe values (gui/utils/video_utils.py)
Status: **done** (Claude) - PR link: https://github.com/leonardolv/Real-ESRGAN-GUI/pull/2
- Root cause: `get_video_info` read the frame count only from the stream's `nb_frames`, which Matroska/WebM never write (reproduced with ffmpeg-generated clips: mp4 48 frames, mkv/webm 0). The controller then used a total of 1 frame, so video progress went 5 %, 95 %, 185 %... and the status read "Frame 57/1". Any "N/A" value (nb_frames, duration) raised inside the `try` and returned `{}`, so the job failed with "Cannot read video metadata" and the queue card lost its size/fps/duration.
- Solution: tolerant number/rate/timestamp parsing; fps falls back to `r_frame_rate`; duration falls back to the stream duration and the Matroska `DURATION` tag; frame count falls back to the `NUMBER_OF_FRAMES` tag, then to duration x fps. New `video_frame_progress()` caps the percentage at 95 and never shows a total smaller than the frames done (or shows only "Frame N" when there is no estimate); `_run_video_job` uses it.
- Validation: new tests/test_video_utils.py (12 tests incl. real mp4/mkv/webm clips via ffmpeg; 7 of the 9 parsing tests fail on the old code). `xvfb-run pytest tests/test_gui.py tests/test_config_store.py tests/test_video_utils.py` (Python 3.12, torch stubbed because the PyTorch index is unreachable here): 63 passed, 2 failed - the same 2 environmental failures as before the change (Windows-only `os.startfile`, fullscreen without a window manager).

### 2026-12-17T10:30Z - Config persistence robustness (gui/utils/config.py)
Status: **done** (Claude) - see PR #1 (https://github.com/leonardolv/Real-ESRGAN-GUI/pull/1)
- Root cause: `dict(_DEFAULTS)` was a shallow copy, so the `recent_files` list was the module-level default list. `add_recent_file` mutated it in place: recent files leaked into every later Config instance and `reset()` did not clear them. `_load` merged `{**_DEFAULTS, **stored}` without checking that the JSON was an object (a list crashed the app at startup) or that values had sane types (e.g. `"last_scale": "four"` crashed `SettingsPanel.load_settings`). `_save` opened config.json with "w" and then wrote; a failed `json.dump` left a truncated file and every setting was lost on next launch.
- Solution: deep-copied defaults, per-key type validation on load (int accepted for float, bool never accepted as a number, None-default keys accept anything), atomic save via temp file + `os.replace` with temp cleanup, `data` returns a deep copy, an RLock backs the "thread-safe" docstring.
- Validation: new tests/test_config_store.py (7 tests; 6 fail on the old code, all pass now). `xvfb-run pytest tests/test_gui.py tests/test_config_store.py`: 51 passed, 2 failed - both pre-existing and environmental on Linux (patching Windows-only `os.startfile`; fullscreen toggle under a bare Xvfb without a window manager), identical before and after. test_utils/test_model/test_dataset/test_discriminator_arch could not be collected (basicsr not installable here).

### 2026-11-18 UTC - SettingsPanel Alpha Upsampler, QueuePanel Status Queries/Triggers, and RealESRGANApp File/Save Triggers & Helpers
Status: **done** (Antigravity)
- tests/conftest.py: Hardened Windows C runtime stdio file descriptor limits across runtimes (8192 on ucrtbase, 2048 on msvcrt) and ensured re-application during config isolation, resolving intermittent Tcl fopen exhaustion.
- gui/widgets/settings_panel.py: Exposed alpha_dropdown property; added alpha_upsampler() query and set_alpha_upsampler() setter.
- gui/widgets/queue_panel.py: Added item status helpers (is_item_completed, is_item_error, is_item_queued, is_item_processing); added programmatic action triggers (trigger_reset_item_status, trigger_open_file_in_explorer).
- gui/app.py: Enhanced _open_files and _save_output to accept optional target paths for headless/programmatic file ingestion and saving; added trigger_open_files and trigger_save_output action triggers; added trigger_reset_queue_item_status and trigger_open_queue_item_in_explorer triggers; added forwarded settings helpers (alpha_upsampler, set_alpha_upsampler, suffix, set_suffix, tile_padding, set_tile_padding, pre_padding, set_pre_padding, is_fp32_enabled, set_fp32_enabled).
- tests/test_gui.py: Added unit test test_advanced_settings_queue_status_and_app_file_save_triggers verifying all new properties, queries, setters, and triggers.
- Validation: Verified headlessly with python -m pytest tests/test_gui.py -v (46 passed in 23.29s, 0 errors).

### 2026-11-17 UTC - PreviewCanvas Video Playback Triggers, Slider Nudge/Toggle Actions, and RealESRGANApp Preview Integration
Status: **done** (Antigravity)
- gui/widgets/preview_canvas.py: Fixed typo in set_slider_position (_redraw -> _render); added programmatic triggers for video playback and comparison slider navigation (trigger_toggle_pause, trigger_step_backward, trigger_step_forward, trigger_seek, trigger_nudge_slider_left, trigger_nudge_slider_right, trigger_toggle_slider).
- gui/app.py: Added forwarded preview helpers on RealESRGANApp (trigger_preview_play_pause, trigger_preview_step_backward, trigger_preview_step_forward, trigger_preview_nudge_slider_left, trigger_preview_nudge_slider_right, trigger_preview_toggle_slider).
- tests/test_gui.py: Added unit test test_preview_canvas_playback_and_slider_triggers verifying preview playback triggers, comparison slider nudging/toggling, and RealESRGANApp forwarded helpers.
- Validation: Verified headlessly with python -m pytest tests/test_gui.py -v (45 passed in 21.68s, 0 errors).

### 2026-11-17 UTC - SettingsPanel Advanced Setters and Triggers, About Dialog Actions, and Test Isolation
Status: **done** (Antigravity)
- tests/conftest.py: Added autouse _isolate_config fixture isolating config file to test-specific temporary paths, preventing pollution of user configuration and preserving TCL_LIBRARY / TK_LIBRARY environment variables.
- gui/widgets/toolbar.py: Added headless execution guards in _safe_open_url preventing web browser launches in offscreen runs; added programmatic triggers for About dialog actions (trigger_about_github, trigger_about_upstream, trigger_about_close).
- gui/widgets/settings_panel.py: Added headless execution guard in _browse_output_folder; added ergonomic query and setter helpers (tile_size, set_tile_size, tile_padding, set_tile_padding, pre_padding, set_pre_padding, output_folder, set_output_folder, suffix, set_suffix, is_fp32_enabled, set_fp32_enabled); added programmatic action triggers (trigger_browse_output_folder, trigger_open_output_folder, trigger_download_model, trigger_upscale).
- gui/app.py: Added forwarded helpers on RealESRGANApp (tile_size, set_tile_size, output_folder, set_output_folder, trigger_browse_output_folder, trigger_about_github, trigger_about_upstream, trigger_about_close).
- tests/test_gui.py: Added unit test test_settings_panel_advanced_setters_and_about_dialog_triggers verifying all new setters, triggers, and application helpers.
- Validation: Verified headlessly with python -m pytest tests/test_gui.py -v (44 passed in 20.04s, 0 errors).

### 2026-11-08 UTC - QueuePanel Item Reordering, Context Menu, and App Helpers
Status: **done** (Antigravity)
- gui/widgets/queue_panel.py: Implemented item reordering methods move_up(idx) and move_down(idx), Alt+Up and Alt+Down keyboard navigation bindings, right-click context menu 'Move Up' and 'Move Down' commands, text queries (count_text, drop_banner_text, is_drop_banner_visible, item_paths, item_filenames, item_status, is_item_video), and programmatic triggers (trigger_add_files, trigger_process_all, trigger_clear_all, trigger_select, trigger_remove, trigger_move_up, trigger_move_down).
- gui/app.py: Added forwarded queue helpers on RealESRGANApp (queue_item_paths, queue_item_filenames, queue_count_text, trigger_select_queue_index, trigger_remove_queue_index, trigger_move_queue_item_up, trigger_move_queue_item_down).
- tests/test_gui.py: Added unit test test_queue_panel_reordering_triggers_and_app_queue_helpers verifying reordering, keyboard shortcuts, context menus, and application helper methods.
- Validation: Verified headlessly with python -m pytest tests/test_gui.py -v (43 passed in 28.58s, 0 errors).

### 2026-11-08 UTC - ProgressPanel Cancel Trigger and RealESRGANApp Progress Helpers
Status: **done** (Antigravity)
- tests/conftest.py: Configured ucrtbase _setmaxstdio(2048) alongside msvcrt to expand Windows C runtime file descriptor capacity for Tcl/Tk, and added autouse pytest fixture invoking gc.collect() to reclaim abandoned Tcl interpreters across tests.
- gui/widgets/progress_bar.py: Added trigger_cancel() helper on ProgressPanel enabling programmatic cancellation triggers.
- gui/app.py: Exposed progress state query helpers on RealESRGANApp (progress_percent(), progress_status_text(), progress_eta_text(), progress_percent_text(), is_progress_active()) and cancellation action trigger trigger_cancel_progress().
- tests/test_gui.py: Added unit test test_progress_panel_cancel_trigger_and_app_progress_helpers asserting cancel triggers on ProgressPanel and progress state query and cancellation on RealESRGANApp.
- Validation: Verified headlessly with python -m pytest tests/test_gui.py -v (41 passed in 17.43s, 0 errors).


### 2026-11-08 UTC - SettingsPanel and PreviewCanvas Ergonomic Setters, Triggers, and RealESRGANApp Preview Helpers
Status: **done** (Antigravity)
- gui/widgets/settings_panel.py: Added ergonomic setters and trigger (set_category(), set_scale(), set_face_enhance(), set_denoise_strength(), set_output_extension(), 	rigger_reset()).
- gui/widgets/preview_canvas.py: Added ergonomic setters and triggers (set_slider_position(), 	rigger_zoom_in(), 	rigger_zoom_out(), 	rigger_zoom_fit()).
- gui/app.py: Added settings setters and reset trigger (select_category(), select_scale(), set_face_enhance(), set_denoise_strength(), select_output_extension(), 	rigger_reset_settings()); added preview state accessors and triggers (preview_has_input(), preview_has_output(), preview_slider_position(), preview_zoom_percent_text(), 	rigger_preview_zoom_in(), 	rigger_preview_zoom_out(), 	rigger_preview_zoom_fit(), set_preview_slider_position()).
- 	ests/test_gui.py: Added unit test 	est_real_esrgan_settings_panel_and_preview_canvas_helpers verifying preview canvas zoom & slider helpers and settings panel setters/reset triggers.
- Validation: Verified headlessly with python -m pytest tests/ -v (43 passed, 3 skipped in 17.35s, 0 errors).

### 2026-11-07 UTC - RealESRGANApp Fullscreen, Queue Triggers, Upscale Actions, Settings Accessors, and Unit Tests
Status: **done** (Antigravity)
- `gui/app.py`: Added fullscreen state query and toggle trigger (`is_fullscreen()`, `trigger_toggle_fullscreen()`); added queue action triggers (`trigger_delete_selected()`, `trigger_clear_queue()`); added upscale action triggers (`trigger_upscale()`, `trigger_process_all()`); exposed `denoise_strength()` and `output_extension()` settings accessors on `RealESRGANApp`; standardized GPU VRAM status bar text with standard hyphen.
- `gui/widgets/queue_panel.py`: Added `add_item(item: QueueItem)` helper to directly append items and trigger selection.
- `tests/test_gui.py`: Added unit test `test_real_esrgan_app_fullscreen_and_action_triggers` verifying fullscreen toggling, settings queries, empty and populated queue triggers, and batch processing actions.
- Validation: Verified headlessly with `python -m pytest tests/ -v` (42 passed, 3 skipped in 14.96s, 0 errors).

### 2026-11-07 UTC - Hardened RealESRGANApp Timer Lifecycle, Normalized Tcl/Tk Paths, and Raised Stdio Limit
Status: **done** (Antigravity)
- `gui/app.py`: Added `self._poll_id` tracking for the 50ms worker message polling loop, added window existence verification inside `_poll_worker` to prevent callbacks on destroyed widgets, and overrode `destroy()` to cleanly cancel `_poll_id` via `after_cancel()` upon shutdown.
- `tests/conftest.py`: Normalized `TCL_LIBRARY` and `TK_LIBRARY` path strings with forward slashes to prevent Tcl's interpreter from wrapping paths in curly braces on Windows, and raised Windows C runtime stdio file descriptor limit to 2048 via `_setmaxstdio` to eliminate intermittent Tcl `fopen` read failures during test execution.
- Validation: Verified headlessly with `python -m pytest tests/ -v` (41 passed, 3 skipped in 11.65s, 0 errors).

### 2026-11-05 UTC - Toolbar Button Texts Accessor, RealESRGANApp Settings Query Helpers, and Unit Tests
Status: **done** (Antigravity)
- gui/widgets/toolbar.py: Added get_button_texts() -> dict[str, str] to expose current button labels for inspection and localization.
- gui/app.py: Added public ergonomic settings query helpers on RealESRGANApp: selected_model(), selected_category(), selected_scale(), output_directory(), is_face_enhance_enabled(), and is_denoise_enabled(). Sanitized CPU fallback status bar label to ASCII text.
- 	ests/test_gui.py: Added unit test 	est_toolbar_button_texts_and_app_settings_query_helpers verifying toolbar button labels and app settings query accessors.
- Validation: Verified headlessly with python -m pytest tests/test_gui.py -v (38 passed in 7.71s, 0 errors).

### 2026-11-05 UTC - RealESRGANApp Panel Properties, Drop Zone Visibility, and Queue Query Helpers
Status: **done** (Antigravity)
- `gui/app.py`: Exposed public widget properties on `RealESRGANApp` (`upscale_button`, `toolbar_widget`, `queue_widget`, `settings_widget`, `preview_widget`, `progress_widget`, `drop_zone_widget`); added ergonomic query helpers (`is_drop_zone_visible()`, `selected_queue_item()`, `selected_queue_index()`, `can_start_upscale()`).
- `tests/test_gui.py`: Added unit test `test_real_esrgan_app_panel_properties_and_operational_helpers` verifying panel property accessors, drop zone visibility transitions, empty and populated queue queries, and upscale readiness predicates.
- Validation: Verified headlessly with `python -m pytest tests/test_gui.py -v` (37 passed in 7.69s, 0 errors).

### 2026-11-05 UTC - RealESRGANApp Status Properties, Operational Query Helpers, and Unit Tests
Status: **done** (Antigravity)
- `gui/app.py`: Exposed public status bar properties on `RealESRGANApp` (`status_label`, `gpu_label`, `status_tooltip`, `gpu_tooltip`); added ergonomic operational query helpers (`status_message()`, `gpu_info_text()`, `is_batch_mode()`, `is_upscaling()`, `queue_count()`, and `has_queue_items()`).
- `tests/test_gui.py`: Added unit test `test_real_esrgan_app_properties_and_query_helpers` verifying property accessors, default status message and GPU text, batch and upscaling states, queue counting helpers, and dynamic state updates.
- Validation: Verified headlessly with `python -m pytest tests/ -v` (39 passed, 3 skipped in 9.59s, 0 errors).

### 2026-11-04 UTC - PreviewCanvas Widget Properties, Playback and Zoom State Query Helpers, and Unit Tests
Status: **done** (Antigravity)
- `gui/widgets/preview_canvas.py`: Exposed public widget properties on `PreviewCanvas` (`canvas`, `zoom_frame`, `zoom_out_button`, `zoom_label`, `zoom_in_button`, `controls_frame`, `timeline_slider`, `prev_button`, `play_button`, `next_button`, and `time_label`); added ergonomic query helpers (`has_input()`, `has_output()`, `is_video()`, `is_paused()`, `slider_position()`, `current_frame()`, `total_frames()`, `time_text()`, `zoom_percent_text()`, and `button_tooltips()`).
- `tests/test_gui.py`: Added unit test `test_preview_canvas_properties_and_query_helpers` asserting widget properties, initial query states, tooltips dictionary, input/output image loading, and clear lifecycle.
- Validation: Verified headlessly with `python -m pytest tests/ -v` (38 passed, 3 skipped in 20.71s, 0 errors).


### 2026-11-04 UTC - Toolbar Widget Properties, Save Query Helper, and Unit Tests
Status: **done** (Antigravity)
- `gui/widgets/toolbar.py`: Exposed public widget properties on `Toolbar` (`open_button`, `save_button`, `output_button`, and `about_button`); added ergonomic query helper `is_save_enabled()`.
- `tests/test_gui.py`: Expanded unit test `test_toolbar_and_tooltip` verifying widget property accessors and save action enabled status query.
- Validation: Verified headlessly with `python -m pytest tests/test_gui.py -v` (34 passed in 6.53s, 0 errors).

### 2026-11-04 UTC - SettingsPanel Widget Properties, Configuration Query Helpers, and Unit Tests
Status: **done** (Antigravity)
- `gui/widgets/settings_panel.py`: Exposed public widget properties on `SettingsPanel` (`upscale_button`, `reset_button`, `model_dropdown`, `category_radios`, `download_button`, `browse_button`, `open_folder_button`, `scale_dropdown`, `face_enhance_switch`, `denoise_slider`, `extension_dropdown`, and `tile_dropdown`); added ergonomic query helpers (`current_category()`, `current_model()`, `current_scale()`, `is_face_enhance_enabled()`, `is_denoise_enabled()`, `denoise_strength()`, `output_extension()`, and `is_upscale_enabled()`).
- `tests/test_gui.py`: Added unit test `test_settings_panel_properties_and_query_helpers` verifying widget property accessors, default category/model/scale retrieval, switch states, and upscale button enabled state toggles.
- Validation: Verified headlessly with `python -m pytest tests/test_gui.py -v` (34 passed in 5.20s, 0 errors).


- [2026-10-26T06:33:00Z] [Antigravity] ProgressPanel widget properties, operational state queries, and unit tests. Added status_label, eta_label, percent_label, progress_bar, and cancel_button properties to ProgressPanel; added is_active(), is_cancelling(), current_percent(), batch_info(), status_text(), eta_text(), and percent_text() query helpers. Expanded test_progress_panel_cancel_button_cursor_tooltip_and_lifecycle in tests/test_gui.py. Files changed: gui/widgets/progress_bar.py, tests/test_gui.py, GUI_UX_TASK_LOG.md, AGENT_TASK_LOG.md.

- [2026-10-26T02:32:00Z] [Antigravity] DropZone focus, drag state query helpers, child label properties, tooltip text accessor, and unit tests. Added is_focused(), is_dragging(), and tooltip_text() public query helpers to DropZone; exposed icon_label, title_label, subtitle_label, and formats_label properties. Expanded test_drop_zone_keyboard_focus_and_tooltips in tests/test_gui.py asserting state queries, tooltip text, and label properties. Files changed: gui/widgets/drop_zone.py, tests/test_gui.py, GUI_UX_TASK_LOG.md, AGENT_TASK_LOG.md.

- [2026-10-26T00:32:00Z] [Antigravity] Toolbar About dialog state helpers, child button attributes, shortcut tooltip documentation, and unit tests. Added is_about_open() and close_about() methods to Toolbar; exposed _close_btn, _gh_btn, and _upstream_btn on About dialog instance; updated close button tooltip to document both Escape and Return shortcuts ('Dismiss dialog (Esc / Return)'). Expanded test_toolbar_and_tooltip in tests/test_gui.py. Files changed: gui/widgets/toolbar.py, tests/test_gui.py, GUI_UX_TASK_LOG.md, AGENT_TASK_LOG.md.

- [2026-10-25T14:35:00Z] [Antigravity] PreviewCanvas zoom control pointer cursors, time label tooltip, and lifecycle disposal. Configured cursor="hand2" across _zoom_out_btn, _zoom_in_btn, and _zoom_label; attached ToolTip instance to _time_label with automatic cleanup in destroy(). Expanded test_preview_canvas_zoom_controls_and_input_guards and test_preview_canvas_video_controls_cursors_and_tooltips asserting zoom cursors and time tooltip. Files changed: gui/widgets/preview_canvas.py, tests/test_gui.py, GUI_UX_TASK_LOG.md, AGENT_TASK_LOG.md.

- [2026-10-25T12:16:00Z] [Antigravity] ProgressPanel ETA and percentage label tooltips, automatic disposal, and test coverage. Attached ToolTip instances to _eta_label and _pct_label with automatic lifecycle cleanup in destroy(). Expanded test_progress_panel_cancel_button_cursor_tooltip_and_lifecycle asserting tooltips presence, text, and list tracking. Files changed: gui/widgets/progress_bar.py, tests/test_gui.py, GUI_UX_TASK_LOG.md, AGENT_TASK_LOG.md.

- [2026-10-22T17:40:00Z] [Antigravity] DropZone tooltip disposal lifecycle, ToolTip hide alias, and repository-wide hyphen standardization. Updated DropZone.destroy() to invoke self._tooltip.destroy(), added hide alias to ToolTip, and standardized em/en dashes across codebase. Files changed: gui/widgets/drop_zone.py, gui/widgets/tooltip.py, tests/test_gui.py, gui/app.py, gui/controllers/model_manager.py, gui/controllers/upscale_controller.py, gui/utils/config.py, gui/utils/image_utils.py, gui/utils/video_utils.py, gui/widgets/preview_canvas.py, gui/widgets/queue_panel.py, gui/widgets/toolbar.py, GUI_UX_TASK_LOG.md, AGENT_TASK_LOG.md.

- [2026-10-22T15:34:00Z] [Antigravity] ProgressPanel status and progress bar tooltips, robust time formatting, and hyphen standardization. Attached ToolTip instances to _status_label and _bar with clean destroy() disposal. Hardened _fmt_time against non-numeric inputs. Standardized em dashes to hyphens. Files changed: gui/widgets/progress_bar.py, tests/test_gui.py, GUI_UX_TASK_LOG.md, AGENT_TASK_LOG.md.

- [2026-10-20T18:36:00Z] [Antigravity] QueuePanel item cards hand cursor affordances, AboutDialog Return dismissal, and headless grab_set guard. Added cursor="hand2" to queue item cards, name labels, and status info labels in QueuePanel. Bound Return key in AboutDialog to close dialog alongside Escape, and guarded modal grab_set and browser URL opening during automated test runs. Files changed: gui/widgets/queue_panel.py, gui/widgets/toolbar.py, tests/test_gui.py, GUI_UX_TASK_LOG.md, AGENT_TASK_LOG.md.

- [2026-10-14T09:56:00Z] [Antigravity] SettingsPanel option menus, radio buttons, checkboxes, and slider pointer affordances, upscale shortcut hint, and dash standardization. Added cursor="hand2" pointer affordances across category radio buttons (_category_radios), model/scale/tile/alpha/format option menus, face enhancement and FP32 precision checkboxes, and denoise strength slider. Added (Return) and (Ctrl+Shift+O) keyboard shortcut hints to upscale and output folder button tooltips, and standardized dashes to hyphens. Files changed: gui/widgets/settings_panel.py, tests/test_gui.py, GUI_UX_TASK_LOG.md.

- [2026-10-14T00:54:00Z] [Antigravity] Process All shortcuts, F1 help, status bar tooltips, and headless file explorer guards. Added Ctrl+P / Ctrl+Enter batch upscale shortcuts, F1 About shortcut, Ctrl+Shift+O output folder shortcuts, status and GPU VRAM tooltips, and headless execution guards for file explorer opening. Files changed: gui/app.py, gui/widgets/queue_panel.py, gui/widgets/toolbar.py, tests/test_gui.py, GUI_UX_TASK_LOG.md.

- [2026-10-06T00:45:00Z] [Antigravity] PreviewCanvas video controls hand cursors, tooltips, and lifecycle cleanup. Added hand cursors to _timeline_slider, _prev_btn, _play_btn, _next_btn and ToolTip instances (with dynamic play/pause text). Added test_preview_canvas_video_controls_cursors_and_tooltips. Files changed: gui/widgets/preview_canvas.py, tests/test_gui.py, GUI_UX_TASK_LOG.md.

## Backlog

## Decisions and reasons

## Known bugs

## Ideas

