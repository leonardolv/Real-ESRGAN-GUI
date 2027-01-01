# GUI & UX Maintenance Log



## In Progress

### GUI-20270101-alpha-setting: the Alpha Channel choice did nothing
- 2027-01-01T00:24Z | Claude | claude/epic-hawking-letatc | base b99352e | RUN-20270101T0004Z-claude. Scope: pass the choice to the engine, remember it, and make bicubic really bicubic.
- **Problem**: choosing `bicubic` gave exactly the same file as `realesrgan`, and the choice was forgotten at the next start. The engine option called bicubic used linear interpolation.
- **Fix**: the controller passes the choice for pictures with transparency, the app saves and restores it, and the engine uses bicubic, limited to the valid range. The default result does not change.
- **Verification**: `tests/test_alpha_setting.py` uses the real window, worker, files and RealESRGANer with a stand-in network, for 8 and 16 bit. The result matches the separate bicubic code in PyTorch. All 5 cases fail on the base. Full suite on Linux, Python 3.12, in three processes: 157 passed, 5 skipped, 2 failed. The same 2 `test_gui.py` tests fail on the clean base. README updated.
- **Not checked**: Windows and a real model.
<!-- RESUME: a run other than RUN-20270101T0004Z-claude reviews the PR, because it changes results made with bicubic. -->




## Blocked / Needs Review




## Completed

### Task: GUI-20261230-accented-paths - Photos in folders or files with accents could not be opened on Windows
- **Implemented**: 2026-12-30 (UTC), Claude, run RUN-20261230T0004Z-claude, base `dd7b46f`, branch `claude/epic-hawking-dsc6l3`, PR #15. Needs a second-run review because it changes how results are saved.
- **Problem**: on Windows OpenCV cannot open names with accents or other scripts. Any photo below a folder such as `Imágenes` ended in "Cannot read", although the preview showed it. Seen on the Windows runner for the commit with only the tests: 5 of 5 such photos failed, the plain name passed.
- **Fix**: `read_image` and `write_image` in `gui/utils/image_utils.py`. Python reads and writes the file, OpenCV only decodes and encodes. The result is still written to a temporary file first and then moved into place.
- **Verification**: 54 combinations of file type, channels and bit depth give byte-identical files and the same pixels as `cv2.imread` and `cv2.imwrite`. Full suite on Linux: 149 passed, 7 skipped, and the same 2 failures as on master (143 passed). See the PR for the Windows check of the final commit.
- **Test change**: `test_failed_image_export_preserves_previous_output` now simulates the failing encoder through `cv2.imencode`, because `cv2.imwrite` is no longer used. What it checks is unchanged.
- **Not checked**: the before and after view of videos with accents in the path, and a real model on Windows.

### Task: Unbind PreviewCanvas toplevel shortcuts on destroy, clean up app tooltips on destroy(), and release failed VideoCapture handles (2026-12-30T15:22:00Z)
- **Completed**: 2026-12-30
- **Problem / Root Cause**:
  - `PreviewCanvas.__init__()` (`gui/widgets/preview_canvas.py`) bound 6 keyboard shortcuts (`<Control-equal>`, `<Control-minus>`, `<Control-0>`, `<Left>`, `<Right>`, `<space>`) on `self.winfo_toplevel()` without `add="+"` and never unbound them in `destroy()`, leaving stale bindings that raised `_tkinter.TclError` after `PreviewCanvas` destruction while the toplevel existed.
  - `PreviewCanvas.set_input_video()` and `set_output_video()` did not release `cv2.VideoCapture` handles or reset video state when `isOpened()` returned `False`, and `_step_forward()` allowed `_current_frame` to become `-1` when `_total_frames == 0`.
  - `RealESRGANApp.destroy()` (`gui/app.py`) did not destroy `_status_tooltip` or `_gpu_tooltip` when `destroy()` was called directly instead of `_on_close()`.
- **Solution & Code Changes**:
  - `gui/widgets/preview_canvas.py`:
    - Stored `(top, seq, funcid)` pairs bound with `add="+"` in `self._top_bindings`, unbound them in `destroy()`, added `_is_alive()` / `_destroyed` guards across shortcut handlers and `_render()`, released failed `VideoCapture` handles and reset `_is_video` / `_has_output` when `isOpened()` is `False`, and clamped `_step_forward()` to `max(0, self._total_frames - 1)`.
  - `gui/app.py`:
    - Destroyed `_status_tooltip` and `_gpu_tooltip` inside `RealESRGANApp.destroy()`.
  - `tests/test_gui.py`:
    - Added `test_preview_canvas_unbinds_toplevel_shortcuts_and_releases_failed_video`.
- **Test Results & Verification Evidence** (`QT_QPA_PLATFORM=offscreen`, Python 3.14.3):
  - `ruff check gui/widgets/preview_canvas.py gui/app.py --select F821,F822,F823,E9,F63,F7,B023,F811`: `All checks passed!`.
  - `python -u -m pytest tests/test_same_name_outputs.py tests/test_gui_image_output.py tests/test_gui.py -q --tb=short`: `63 passed in 101.96s`.
- **Status**: Completed

### Task: GUI-20261228-phone-rotation - Portrait phone photos came out sideways, portrait phone videos scrambled
- **Implemented**: 2026-12-28 (UTC), Claude, run RUN-20261228T0004Z-claude, base `7f94030`, branch `claude/epic-hawking-1dwmh1`. Needs a second-run review because results change. See the branch PR for merge status.
- **Problem**: phones store portrait shots sideways plus a rotation note. The app ignored the note and saved the result without it, so photos came out sideways. FFmpeg does apply it while decoding, but the app cut the frames using the stored width and height, so portrait videos were scrambled and still shown as Done.
- **Fix**: `apply_exif_orientation` turns the pixels after reading (moved, not resampled; 16-bit and transparency kept). `get_video_info` returns the size of the decoded frame. The before picture, the size in the queue and the hover picture use the same rule.
- **Verification**: `tests/test_phone_rotation.py` drives the real window, worker and FFmpeg with a stand-in for the network. On the base every rotated photo and the 90 and 270 degree videos fail. Full suite on Linux: 140 passed, 7 skipped, 2 failed; the same 2 fail on the base (121 passed). Window inspected before and after at 1100 x 700.
- **Windows check repaired**: Tk windows sometimes failed to open in tests ("Can't find a usable tk.tcl" or "init.tcl"). Measured on the Windows runner with tests that existed before: 5 of 24 runs failed with the default pytest capture, 0 of 24 with `--capture=sys`. That is now set in `setup.cfg`. No test was changed or skipped for it.
- **Not checked**: portrait videos on Windows, a real phone file, a real model, and FFmpeg older than 6.1 (its `rotate` tag is covered with sample ffprobe output).
- **Second-run review**: 2026-12-29 (UTC), Claude, run RUN-20261229T0004Z-claude. Two regressions found and fixed, so another run has to review the new commit.
  - Adding a PNG decoded the whole picture on the window's thread to look for a rotation note (1.5 s for one 48 megapixel file, 0 s on master). Only the block headers are read now (3 ms). A note stored after the picture data is still found.
  - A video turned by an angle such as 60 degrees came out correct on master and scrambled here, because the size was swapped although FFmpeg keeps it. The size is now swapped only within 1 degree of 90 or 270, as FFmpeg does.
  - Both new tests fail without the fix. Full suite on Linux: 143 passed, 7 skipped, and the same 2 failures as on master 9e7f8d7 (122 passed).
  <!-- RESUME: A run other than RUN-20261228T0004Z-claude and RUN-20261229T0004Z-claude reviews the last commit, repeats the suite and merges the PR. -->
  [Reconciled 2026-12-30 by Claude: reviewed again by run RUN-20261230T0004Z-claude and merged, PR #14, dd7b46f]

- GUI-20261222-safe-save-as - 2026-12-22T22:17:00Z, Dot, base f1430fa. Save As previously copied directly over originals or prior results, mislabeled format, and surfaced exceptions. Stage copy and atomically replace, reject source/result aliases and different extensions, show errors. Actual GUI regression tests use stub model and synthetic PNGs. CI pending. [Reconciled 2026-12-28 by Claude: PR #12 merged 2026-12-27]

- 2026-12-22T23:44:00Z | Dot | PACKAGE-20261222-gui-install | base f1430fa | Correct fork installation and invalid package requirement metadata. Baseline wheel metadata failed on pip extra-index directive; fixed wheel builds and all 13 metadata dependencies verified locally. Windows clean install/launch CI pending; no model inference, release or merge. [Reconciled 2026-12-28 by Claude: PR #13 merged 2026-12-27]

### Task: Stop paused PreviewCanvas video timer spin and clean up QueuePanel context menus and ToolTip bindings (2026-12-28T20:27:00Z)
- **Completed**: 2026-12-28
- **Problem / Root Cause**:
  - `PreviewCanvas._play_video_frame()` (`gui/widgets/preview_canvas.py`) rescheduled `self.after(delay_ms, self._play_video_frame)` continuously while `self._is_paused` was `True`, spinning a 30 Hz UI timer unnecessarily when a video was paused.
  - `QueuePanel._show_context_menu()` (`gui/widgets/queue_panel.py`) created a new `tk.Menu` on every right-click without tracking or destroying prior/open menu handles, leaking Win32 `HMENU` handles.
  - `ToolTip.destroy()` (`gui/widgets/tooltip.py`) only unbound `<Enter>` and `<Leave>`, leaving `<Button-1>`, `<Button-3>`, and `<Destroy>` bindings attached, and `ThumbnailToolTip` retained `_cached_photo` on destruction.
- **Solution & Code Changes**:
  - `gui/widgets/preview_canvas.py`:
    - Stopped rescheduling `_play_video_frame()` while `self._is_paused` is `True` (clearing `_video_loop_id = None`) and resumed `_start_video()` from `_toggle_pause()` when unpausing.
  - `gui/widgets/queue_panel.py`:
    - Tracked `self._context_menu` and added `_destroy_context_menu()` called before creating a new context menu and during `QueuePanel.destroy()`.
  - `gui/widgets/tooltip.py`:
    - Unbound `<Enter>`, `<Leave>`, `<Button-1>`, `<Button-3>`, and `<Destroy>` in `ToolTip.destroy()` and cleared `_cached_photo` / `_cached_path` in `ThumbnailToolTip.destroy()`.
  - `tests/test_gui.py`:
    - Added `test_paused_video_does_not_spin_after_loop_and_context_menu_cleans_up`.
- **Test Results & Verification Evidence** (`QT_QPA_PLATFORM=offscreen`, Python 3.14.3):
  - `ruff check gui/widgets/queue_panel.py gui/widgets/tooltip.py gui/widgets/preview_canvas.py --select F821,F822,F823,E9,F63,F7,B023,F811`: `All checks passed!`.
  - `python -u -m pytest tests/test_same_name_outputs.py tests/test_gui_image_output.py -q --tb=short`: `11 passed in 11.22s`.
  - `python -u -m pytest tests/test_gui.py -k "test_paused_video_does_not_spin_after_loop_and_context_menu_cleans_up or test_preview_canvas_play_video_frame_stops_when_destroyed or test_queue_panel_context_menu_and_status_reset or test_preview_canvas_video_controls_cursors_and_tooltips" -v --tb=short`: `4 passed, 47 deselected in 3.89s`.
- **Status**: Completed

### Task: Close PIL image file handles immediately on preview load and guard worker/video teardown timers (2026-12-23T22:23:00Z)
- **Completed**: 2026-12-23
- **Problem / Root Cause**:
  - `RealESRGANApp._on_worker_message()` and `_on_queue_item_selected()` (`gui/app.py`) opened preview images via bare `Image.open(...)` calls without closing the `PIL.Image` handle after `PreviewCanvas` copied the pixels, keeping Windows file locks open on input/output images until garbage collection.
  - `RealESRGANApp._poll_worker()` did not re-check `self.winfo_exists()` or guard `tk.TclError` after `self.upscale_ctrl.poll()`, `_on_close()` waited until `destroy()` to cancel `_poll_id`, and `PreviewCanvas._stop_video()` called `self.after_cancel()` without a teardown guard.
- **Solution & Code Changes**:
  - `gui/app.py`:
    - Wrapped `Image.open(...)` calls in `_on_worker_message()` and `_on_queue_item_selected()` in `with Image.open(...) as ...:` context managers so image file handles close immediately once `PreviewCanvas` copies the frame.
    - Guarded `self.winfo_exists()` and `tk.TclError` both before and after `self.upscale_ctrl.poll()` inside `_poll_worker()`, clearing `_poll_id = None` on exit; cancelled `_poll_id` at the start of `_on_close()`.
  - `gui/widgets/preview_canvas.py`:
    - Guarded `self.after_cancel(self._video_loop_id)` in `_stop_video()` against teardown exceptions.
  - `tests/test_gui.py`:
    - Extended `test_worker_error_batch_completion_and_selection_save_sync` to verify immediate Windows file deletion after previewing completed items and clean `_poll_worker()` termination when `winfo_exists()` becomes False mid-poll.
- **Test Results & Verification Evidence**:
  - `python -m ruff check gui/app.py gui/widgets/preview_canvas.py --select F821,F822,F823,E9,F63,F7,B023,F401,F841,F811`: `All checks passed!`.
  - `python -u -m pytest tests/test_gui_image_output.py tests/test_gui.py -k "test_failed_image_export or test_image_export_refuses or test_successful_image_export or test_worker_error_batch_completion_and_selection_save_sync or test_settings_panel_download_model_error_recovery" -v --tb=short`: `7 passed, 48 deselected in 5.41s`.
  - `python -u -m pytest tests/test_gui_image_output.py tests/test_same_name_outputs.py -q --tb=short`: `11 passed in 11.55s`.
  - `python -u -m pytest tests/test_gui.py -q --tb=short`: `49 passed, 1 failed in 56.87s` (`TestGUIWidgetsHeadless::test_toolbar_button_texts_and_app_settings_query_helpers` hits the pre-existing Windows Python 3.14 `_tkinter.TclError` on `tcl_findLibrary` / `init.tcl`).
- **Status**: Completed

### Task: Guard PreviewCanvas video playback loop against destroyed widgets and remove unused imports
- **Completed**: 2026-12-23
- **Problem / Root Cause**:
  - `PreviewCanvas._play_video_frame()` (`gui/widgets/preview_canvas.py`) called `self._read_and_render_once()` and `self.after(delay_ms, self._play_video_frame)` without checking `self.winfo_exists()` or catching `tk.TclError`, risking unhandled Tcl callback exceptions if the widget was destroyed while a scheduled frame tick remained queued.
  - `gui/app.py`, `gui/controllers/model_manager.py`, and `gui/widgets/preview_canvas.py` had unused `F401` imports (`generate_thumbnail`, `is_image_file`, `os`, `List`).
- **Solution & Code Changes**:
  - `gui/widgets/preview_canvas.py`:
    - Added `self.winfo_exists()` and `tk.TclError` guards around frame rendering and `self.after()` rescheduling in `_play_video_frame()`, clearing `self._video_loop_id = None` on exit; removed unused `typing.List` import.
  - `gui/app.py` & `gui/controllers/model_manager.py`:
    - Removed unused `generate_thumbnail`, `is_image_file`, and `os` imports.
  - `tests/test_gui.py`:
    - Added `test_preview_canvas_play_video_frame_stops_when_destroyed` verifying `_play_video_frame()` clears `_video_loop_id` cleanly when `winfo_exists()` is False.
- **Test Results & Verification Evidence**:
  - `python -m ruff check gui/widgets/preview_canvas.py gui/app.py gui/controllers/model_manager.py --select F821,F822,F823,E9,F63,F7,B023,F401,F841`: `All checks passed!`.
  - `python -m pytest tests/test_gui.py -k "test_preview_canvas_play_video_frame_stops_when_destroyed" -v --tb=short` (with `QT_QPA_PLATFORM=offscreen`): `1 passed, 49 deselected in 3.57s`.
  - `python -m pytest tests/test_gui_image_output.py tests/test_same_name_outputs.py -q --tb=short`: `11 passed in 10.56s`.
  - `python -m pytest tests/test_gui.py -q --tb=short`: `49 passed, 1 failed in 52.24s` (`TestGUIWidgetsHeadless::test_real_esrgan_app_properties_and_query_helpers` fails with pre-existing Windows Python 3.14 `_tkinter.TclError` on `tk.tcl` / `init.tcl`, reproduced identically on `origin/master` `f1430fa`).
  - Pre-existing environment/Tcl issues on `origin/master` (`f1430fa`): `tests/test_queue_edits_during_run.py` (`15 passed, 1 error` vs `4 passed, 1 error` on `origin/master`), `tests/test_cancel_run.py` (`6 passed, 2 errors`), and `tests/test_gui_video_output.py` (`ModuleNotFoundError: No module named 'ffmpeg'`).
- **Status**: Completed

### Task: GUI-20261222-cancel-status - Cancel left the file on "Processing" and could end as "Batch complete"
- **Completed**: 2026-12-22 (UTC), Claude, run RUN-20261222T1038Z, base `81e9948`, branch `claude/epic-hawking-eb0flh`. PR open at the time of writing.
- **Problem**: after Cancel the file kept "Processing... N%" in the queue and the progress bar jumped to 100% "Done in Ns". Cancelling during the last (or only) file of Process All ended with "Batch complete: 3 items processed" although that file was never saved. `Esc` cancelled without showing "Cancelling...".
- **Root cause**: the window learned about a cancel only by finding the word "cancelled" in a log text and never touched the queue row; the worker sent `BATCH_COMPLETE` after the loop even when its last job had been abandoned.
- **Changes**: the worker ends a stopped run with one `MsgType.CANCELLED` message instead of `BATCH_COMPLETE`; the window puts the unfinished file back to Queued, returns the progress panel to idle and says how many files finished. `Esc` uses the same path as the Cancel button. README.
- **Verification**: new `tests/test_cancel_run.py` (real window, buttons, worker and files; the network is a stand-in): 7 of 8 cases fail on the base, 8 pass now. Full suite results are in the PR.
- **Not covered**: one large picture cannot be interrupted half way; Cancel takes effect when it is finished, as before.

### Task: GUI-20261222-same-name - files with the same name replaced each other's result
- **Completed**: 2026-12-22 01:35 UTC (Claude), base `bc0123d`, branch `claude/epic-hawking-hka2gn`, PR open, not merged
- **Problem**: queue `day1/IMG_01.png` and `day2/IMG_01.png`, Process All: both rows say Done, but the output folder holds one file, the second photo. The first row's After view and Save As showed the wrong photo. Same for `x.jpg` and `x.png` with a fixed output format, for videos, and one file at a time.
- **Root cause**: `UpscaleController._resolve_output_path` built the name from the file name alone.
- **Changes**: the controller remembers which input each output belongs to while the app is open; another input with the same name gets `_2`, `_3`. Repeating a file still replaces its own result. README.
- **Verification** (real window, worker and files; the network is a stand-in): new `tests/test_same_name_outputs.py`, 5 of 6 cases fail on the base, 6 pass now. GUI and utility tests: 93 passed, 2 skipped, 2 failed (`test_app_shortcuts_and_status_bar_tooltips`, `test_real_esrgan_app_fullscreen_and_action_triggers`); the same 2 fail on the base. `test_model.py`, `test_utils.py` and `test_discriminator_arch.py` were not run (`basicsr` missing here).
- **Not covered**: files left in the output folder by an earlier session are still replaced, as before.

### Task: GUI-20261221-queue-results - Upscale results went to the wrong file when the queue changed during a run
- **Completed**: 2026-12-21 19:51 UTC, agent Claude, branch `claude/epic-hawking-5tptc0`, base `c6f7b88`. PR open, not merged.
- **Problem / Root Cause**: a job kept only the queue row it started from. After Move Up / Move Down, Remove or Clear All during a run, `RealESRGANApp._on_worker_message()` wrote the result to whichever file now sat at that row: photo B was marked Done with photo A's output, the before/after preview compared two different pictures, **Save As** saved the wrong one, and **Process All** then skipped B as finished. Save As was also enabled for a selected file that had no output.
- **Solution**: `gui/app.py` keeps the queue items of the run and finds the file's current row for progress, completion, error and batch messages (`QueuePanel.index_of`, by identity). A file no longer listed updates no row. Save As follows the selected file's own output.
- **Verification**: `tests/test_queue_edits_during_run.py`, 5 tests with the real controller, worker thread and image files and a stand-in upsampler; all 5 fail on the old code. GUI-side suite: 87 passed, 2 failed; the same 2 `test_gui.py` tests fail on the base (one patches the Windows-only `os.startfile`, the other needs a window manager for full screen). `torch` was a small stub (its CPU index was unreachable), so no real model was run; `test_dataset`, `test_discriminator_arch`, `test_model` and `test_utils` need torch and basicsr and were not run.
- **Docs**: README, Graphical User Interface section.
- **Status**: Completed

### Task: Track and cancel SettingsPanel model-download poll timer on destroy/model switch and guard torchvision import errors
- **Completed**: 2026-12-08
- **Problem / Root Cause**:
  - `SettingsPanel._on_download_model()` (`gui/widgets/settings_panel.py`) scheduled `self.after(20, _poll)` without storing `_download_poll_id` or cancelling it in `SettingsPanel.destroy()`. Switching models while a download was in flight also allowed the previous download's `_poll` callback to overwrite the newly selected model's status label and button state.
  - `gui/controllers/upscale_controller.py` and `tests/conftest.py` caught only `ImportError` when applying the `torchvision.transforms.functional_tensor` compatibility shim, causing `RuntimeError` (e.g., `operator torchvision::nms does not exist`) or `OSError` to crash GUI startup and test collection.
- **Solution & Code Changes**:
  - `gui/widgets/settings_panel.py`:
    - Added `_download_poll_id`, `_download_generation`, and `_cancel_download_poll()` invoked before new downloads and in `SettingsPanel.destroy()`.
    - Ignored stale `_poll()` completions after generation changes or model switches (`self._model_var.get() != name`), refreshing `_update_model_info()` instead of overwriting the active model's status.
  - `gui/controllers/upscale_controller.py` & `tests/conftest.py`:
    - Expanded `torchvision` shim import guard to catch `(ImportError, RuntimeError, OSError)`.
  - `tests/test_gui.py`:
    - Added `test_settings_panel_download_poll_cancel_and_model_switch_guard`.
- **Test Results & Verification Evidence**:
  - `python -m ruff check gui/controllers/upscale_controller.py gui/widgets/settings_panel.py tests/conftest.py tests/test_gui.py --select F821,F822,F823,E9,F63,F7,B023`: 0 errors (`All checks passed!`).
  - `QT_QPA_PLATFORM=offscreen python -m pytest tests/test_gui.py -q --tb=short`: 49 passed in 47.35s, 0 errors (remaining non-GUI model/dataset test modules fail collection on system Python due to host `torchvision::nms` mismatch).
- **Status**: Completed

### Task: Fix worker error and batch completion state handling, queue error diagnostics propagation, and selection preview/Save As sync
- **Completed**: 2026-12-05
- **Problem / Root Cause**:
  - `UpscaleController._run_batch()` always emits `MsgType.BATCH_COMPLETE` after processing its job loop, even when running 1 item via `Process All` or when items failed. In `RealESRGANApp._on_worker_message()`, `MsgType.BATCH_COMPLETE` unconditionally called `self.progress.finish(...)` and `self.toolbar.set_save_enabled(True)`, overwriting red `MsgType.ERROR` progress bars and status text with `"Batch complete"` and enabling Save As with no output.
  - `QueuePanel.update_item_status()` did not store `error` on `QueueItem.error`, so `ThumbnailToolTip` on `ItemStatus.ERROR` items never displayed the actual error message, and resetting status to `QUEUED` did not clear stale errors.
  - `RealESRGANApp._on_worker_message()` left `tk.messagebox.showwarning` unguarded against headless/offscreen test runs on CUDA OOM errors.
  - `RealESRGANApp._on_queue_item_selected()` did not disable `Save As` when switching from a completed item to a non-completed item, and did not clear `PreviewCanvas` when the selected item's source file was missing on disk.
- **Solution & Code Changes**:
  - `gui/widgets/queue_panel.py`:
    - Added optional `error: Optional[str] = None` parameter to `QueuePanel.update_item_status()` so error messages persist on `QueueItem.error` for tooltip diagnostics and are cleared when status changes away from `ItemStatus.ERROR`.
  - `gui/app.py`:
    - Added `_batch_error_count` and `_last_error_text` tracking on `RealESRGANApp`, reset in `_start_upscale()` and `_process_all()`.
    - Updated `MsgType.COMPLETE`, `MsgType.ERROR`, and `MsgType.BATCH_COMPLETE` handling in `_on_worker_message()` so failed single-item or all-failed batch runs preserve the error state and keep Save As disabled, partial-failure batches report exact succeeded/failed counts, and `MsgType.ERROR` passes `error=error_text` to `queue_panel.update_item_status()` with a headless guard around `tk.messagebox.showwarning`.
    - Updated `_on_queue_item_selected()` to clear `PreviewCanvas` when `item.path` is missing and synchronize `toolbar.set_save_enabled(save_ready)` with the selected item's actual completed output state.
  - `tests/test_gui.py`:
    - Added `test_worker_error_batch_completion_and_selection_save_sync` verifying error preservation across `BATCH_COMPLETE`, OOM headless dialog guard, `QueueItem.error` propagation and reset clearing, partial batch failure reporting, and selection-driven `Save As` / missing-file preview clearing.
- **Test Results & Verification Evidence**:
  - `python -m ruff check gui/ tests/ --select F821,F822,F823,E9,F63,F7,B023`: 0 errors (`All checks passed!`).
  - `QT_QPA_PLATFORM=offscreen python -m pytest tests/ -v --tb=short`: 51 passed, 3 skipped (pre-existing CUDA/pretrained-model skips), 0 errors.
- **Status**: Completed

### Task: Fix SettingsPanel model download error callback NameError, thread-unsafe UI updates, and locked retry button
- **Completed**: 2026-12-05
- **Problem / Root Cause**:
  - `SettingsPanel._on_download_model()` (`gui/widgets/settings_panel.py`) captured the `except Exception as e:` variable inside a deferred `self.after(0, lambda: self._model_status.configure(text=f"... {e}"))` closure. Because Python clears `e` when exiting the `except` block, any download failure raised `NameError` in the Tkinter callback loop.
  - `self._download_btn` was disabled before launching the background download thread and never re-enabled on failure, leaving users unable to retry without restarting or switching models.
  - Calling Tkinter methods directly from the worker thread risked cross-thread Tcl errors, and `_model_status` lacked `wraplength=240` for long error messages.
- **Solution & Code Changes**:
  - `gui/widgets/settings_panel.py`:
    - Added `wraplength=240` to `self._model_status` so download errors wrap cleanly within the sidebar.
    - Refactored `_on_download_model()` to pass download results/errors from the background `threading.Thread` to the UI thread via a `queue.Queue` polled by `self.after(20, _poll)` (matching `UpscaleController`), guarding widget existence via `self.winfo_exists()` on the UI thread only.
    - On error, displays `err_msg` in `#ef4444` error styling and re-enables `self._download_btn` (`state="normal"`).
  - `tests/test_gui.py`:
    - Added `TestGUIWidgetsHeadless.test_settings_panel_download_model_error_recovery` verifying zero Tk callback exceptions (`report_callback_exception`), error display, retry button re-enabling, and subsequent download success recovery.
- **Test Results & Verification Evidence**:
  - `python -m ruff check gui/ tests/ --select F821,F822,F823,E9,F63,F7,B023`: 0 errors (`All checks passed!`).
  - `QT_QPA_PLATFORM=offscreen python -m pytest tests/ -v --tb=short`: 50 passed, 3 skipped (pre-existing CUDA/pretrained-model skips), 0 errors.
- **Status**: Completed

### Task: SettingsPanel alpha upsampler, QueuePanel status queries/triggers, RealESRGANApp file/save triggers and advanced settings helpers
- **Completed**: 2026-11-18
- **Changes**:
  - `tests/conftest.py`:
    - Hardened Windows C runtime stdio file descriptor limits across runtimes (8192 on `ucrtbase`, 2048 on `msvcrt`) and ensured re-application during config isolation, eliminating intermittent Tcl `fopen` exhaustion.
  - `gui/widgets/settings_panel.py`:
    - Exposed `alpha_dropdown` property.
    - Added `alpha_upsampler() -> str` query and `set_alpha_upsampler(upsampler: str) -> None` setter.
  - `gui/widgets/queue_panel.py`:
    - Added item status helper queries: `is_item_completed(idx: int) -> bool`, `is_item_error(idx: int) -> bool`, `is_item_queued(idx: int) -> bool`, `is_item_processing(idx: int) -> bool`.
    - Added programmatic action triggers: `trigger_reset_item_status(idx: int) -> bool` and `trigger_open_file_in_explorer(idx: int) -> bool`.
  - `gui/app.py`:
    - Enhanced `_open_files` and `_save_output` to accept optional paths for headless/programmatic file ingestion and saving.
    - Added action triggers: `trigger_open_files(paths: Optional[List[str]] = None) -> None` and `trigger_save_output(destination_path: Optional[str] = None) -> bool`.
    - Added queue triggers: `trigger_reset_queue_item_status(idx: int) -> bool` and `trigger_open_queue_item_in_explorer(idx: int) -> bool`.
    - Added forwarded settings helpers: `alpha_upsampler() -> str`, `set_alpha_upsampler(upsampler: str) -> None`, `suffix() -> str`, `set_suffix(suf: str) -> None`, `tile_padding() -> int`, `set_tile_padding(pad: int) -> None`, `pre_padding() -> int`, `set_pre_padding(pad: int) -> None`, `is_fp32_enabled() -> bool`, and `set_fp32_enabled(enabled: bool) -> None`.
  - `tests/test_gui.py`:
    - Added unit test `test_advanced_settings_queue_status_and_app_file_save_triggers` asserting alpha upsampler settings, queue item status queries/triggers, and app file open/save triggers.
- **Verification**: Verified headlessly with `python -m pytest tests/test_gui.py -v` (46 passed in 23.29s, 0 errors).
- **Status**: Completed

### Task: PreviewCanvas video playback triggers, slider nudge/toggle actions, and RealESRGANApp preview integration
- **Completed**: 2026-11-17
- **Changes**:
  - gui/widgets/preview_canvas.py:
    - Fixed typo in set_slider_position (self._redraw() -> self._render()).
    - Added programmatic triggers for video playback and comparison slider navigation: 	rigger_toggle_pause(), 	rigger_step_backward(), 	rigger_step_forward(), 	rigger_seek(frame: int), 	rigger_nudge_slider_left(), 	rigger_nudge_slider_right(), and 	rigger_toggle_slider().
  - gui/app.py:
    - Added forwarded preview helpers on RealESRGANApp: 	rigger_preview_play_pause(), 	rigger_preview_step_backward(), 	rigger_preview_step_forward(), 	rigger_preview_nudge_slider_left(), 	rigger_preview_nudge_slider_right(), and 	rigger_preview_toggle_slider().
  - 	ests/test_gui.py:
    - Added unit test 	est_preview_canvas_playback_and_slider_triggers verifying preview playback triggers, comparison slider nudging/toggling, and RealESRGANApp forwarded helpers.
- **Verification**: Verified headlessly with python -m pytest tests/test_gui.py -v (45 passed in 21.68s, 0 errors).
- **Status**: Completed

### Task: SettingsPanel advanced setters/triggers, Toolbar About dialog triggers, and test config isolation
- **Completed**: 2026-11-17
- **Changes**:
  - `tests/conftest.py`:
    - Added autouse `_isolate_config` fixture isolating config file to test-specific temporary paths, preventing pollution of user configuration and preserving `TCL_LIBRARY` / `TK_LIBRARY` environment variables.
  - `gui/widgets/toolbar.py`:
    - Added headless execution guards in `_safe_open_url` preventing web browser launches in offscreen runs.
    - Added programmatic triggers for About dialog actions: `trigger_about_github() -> bool`, `trigger_about_upstream() -> bool`, and `trigger_about_close() -> bool`.
  - `gui/widgets/settings_panel.py`:
    - Added headless execution guard in `_browse_output_folder` preventing blocking modal folder dialogues.
    - Added ergonomic query and setter helpers: `tile_size() -> int`, `set_tile_size(tile: int) -> None`, `tile_padding() -> int`, `set_tile_padding(pad: int) -> None`, `pre_padding() -> int`, `set_pre_padding(pad: int) -> None`, `output_folder() -> str`, `set_output_folder(path: str) -> None`, `suffix() -> str`, `set_suffix(suf: str) -> None`, `is_fp32_enabled() -> bool`, `set_fp32_enabled(enabled: bool) -> None`.
    - Added programmatic action triggers: `trigger_browse_output_folder() -> None`, `trigger_open_output_folder() -> None`, `trigger_download_model() -> None`, and `trigger_upscale() -> bool`.
  - `gui/app.py`:
    - Added forwarded helpers on `RealESRGANApp`: `tile_size() -> int`, `set_tile_size(tile: int) -> None`, `output_folder() -> str`, `set_output_folder(path: str) -> None`, `trigger_browse_output_folder() -> None`, `trigger_about_github() -> bool`, `trigger_about_upstream() -> bool`, and `trigger_about_close() -> bool`.
  - `tests/test_gui.py`:
    - Added unit test `test_settings_panel_advanced_setters_and_about_dialog_triggers` verifying all new setters, triggers, and application helpers.
- **Verification**: Verified headlessly with `python -m pytest tests/test_gui.py -v` (44 passed in 20.04s, 0 errors).
- **Status**: Completed

### Task: QueuePanel item reordering, context menu actions, keyboard navigation, triggers, and RealESRGANApp queue helpers
- **Completed**: 2026-11-08
- **Changes**:
  - `gui/widgets/queue_panel.py`:
    - Implemented item reordering methods: `move_up(idx: int) -> bool` and `move_down(idx: int) -> bool` with selection tracking and list rebuilding.
    - Added "Move Up" and "Move Down" commands to right-click context menu when item is not at the top or bottom boundary.
    - Added Alt+Up and Alt+Down keyboard navigation bindings (`_on_key_move_up`, `_on_key_move_down`) to reorder the selected queue item.
    - Added ergonomic queries: `count_text() -> str`, `drop_banner_text() -> str`, `is_drop_banner_visible() -> bool`, `item_paths() -> List[str]`, `item_filenames() -> List[str]`, `item_status(idx: int) -> Optional[ItemStatus]`, and `is_item_video(idx: int) -> bool`.
    - Added programmatic triggers: `trigger_add_files()`, `trigger_process_all()`, `trigger_clear_all()`, `trigger_select(idx: int)`, `trigger_remove(idx: int)`, `trigger_move_up(idx: int)`, and `trigger_move_down(idx: int)`.
  - `gui/app.py`:
    - Added forwarded queue helpers on `RealESRGANApp`: `queue_item_paths() -> List[str]`, `queue_item_filenames() -> List[str]`, `queue_count_text() -> str`, `trigger_select_queue_index(idx: int) -> bool`, `trigger_remove_queue_index(idx: int) -> bool`, `trigger_move_queue_item_up(idx: int) -> bool`, and `trigger_move_queue_item_down(idx: int) -> bool`.
  - `tests/test_gui.py`:
    - Added unit test `test_queue_panel_reordering_triggers_and_app_queue_helpers` testing item reordering, Alt+Up/Down shortcuts, context menu actions, triggers, and application queue helpers.
- **Verification**: Verified headlessly with `python -m pytest tests/test_gui.py -v` (43 passed in 28.58s, 0 errors).
- **Status**: Completed

### Task: Toolbar and DropZone triggers, text inspection, and RealESRGANApp integration
- **Completed**: 2026-11-08
- **Changes**:
  - `gui/widgets/toolbar.py`:
    - Exposed `about_dialog -> Optional[ctk.CTkToplevel]` property.
    - Added programmatic action triggers: `trigger_open() -> None`, `trigger_save() -> bool`, `trigger_output_folder() -> None`, and `trigger_about() -> None`.
  - `gui/widgets/drop_zone.py`:
    - Added headless dialog execution guard in `_on_click` preventing blocking modal popups during test execution.
    - Added ergonomic text inspection helpers: `icon_text() -> str`, `title_text() -> str`, `subtitle_text() -> str`, and `formats_text() -> str`.
    - Added programmatic action triggers: `trigger_browse() -> None` and `trigger_drop_files(paths: List[str]) -> bool`.
  - `gui/app.py`:
    - Added headless dialog execution guards in `_open_files` and `_save_output`.
    - Added forwarded toolbar and drop zone helpers on `RealESRGANApp`: `trigger_open() -> None`, `trigger_save() -> bool`, `trigger_open_output_folder() -> None`, `trigger_show_about() -> None`, `trigger_close_about() -> bool`, `is_about_dialog_open() -> bool`, `is_save_enabled() -> bool`, `set_save_enabled(enabled: bool) -> None`, and `trigger_drop_files(paths: List[str]) -> bool`.
  - `tests/test_gui.py`:
    - Added unit test `test_toolbar_and_drop_zone_triggers_and_app_helpers` verifying toolbar and drop zone triggers, text inspection, and application integration.
- **Verification**: Verified headlessly with `python -m pytest tests/test_gui.py -v` (42 passed in 18.60s, 0 errors).
- **Status**: Completed


### Task: ProgressPanel cancel trigger, RealESRGANApp progress query accessors, and cancellation trigger
- **Completed**: 2026-11-08
- **Changes**:
  - `tests/conftest.py`:
    - Configured `ucrtbase` `_setmaxstdio(2048)` alongside `msvcrt` to expand Windows C runtime stdio file descriptor capacity for Tcl/Tk, and added autouse pytest fixture invoking `gc.collect()` to reclaim abandoned Tcl interpreters across tests.
  - `gui/widgets/progress_bar.py`:
    - Added `trigger_cancel() -> bool` on `ProgressPanel` enabling programmatic cancellation triggers.
  - `gui/app.py`:
    - Exposed progress state query helpers on `RealESRGANApp`: `progress_percent() -> float`, `progress_status_text() -> str`, `progress_eta_text() -> str`, `progress_percent_text() -> str`, `is_progress_active() -> bool`.
    - Added cancellation action trigger `trigger_cancel_progress() -> bool`.
  - `tests/test_gui.py`:
    - Added unit test `test_progress_panel_cancel_trigger_and_app_progress_helpers` asserting cancel triggers on `ProgressPanel` and progress state queries and cancellation on `RealESRGANApp`.
- **Verification**: Verified headlessly with `python -m pytest tests/test_gui.py -v` (41 passed in 17.43s, 0 errors).
- **Status**: Completed


### Task: SettingsPanel and PreviewCanvas ergonomic setters, triggers, and RealESRGANApp preview helpers
- **Completed**: 2026-11-08
- **Changes**:
  - `gui/widgets/settings_panel.py`:
    - Added ergonomic setters and trigger: `set_category()`, `set_scale()`, `set_face_enhance()`, `set_denoise_strength()`, `set_output_extension()`, `trigger_reset()`.
  - `gui/widgets/preview_canvas.py`:
    - Added ergonomic setters and triggers: `set_slider_position()`, `trigger_zoom_in()`, `trigger_zoom_out()`, `trigger_zoom_fit()`.
  - `gui/app.py`:
    - Added settings setters and reset trigger: `select_category()`, `select_scale()`, `set_face_enhance()`, `set_denoise_strength()`, `select_output_extension()`, `trigger_reset_settings()`.
    - Added preview state accessors and triggers: `preview_has_input()`, `preview_has_output()`, `preview_slider_position()`, `preview_zoom_percent_text()`, `trigger_preview_zoom_in()`, `trigger_preview_zoom_out()`, `trigger_preview_zoom_fit()`, `set_preview_slider_position()`.
  - `tests/test_gui.py`:
    - Added unit test `test_real_esrgan_settings_panel_and_preview_canvas_helpers` verifying preview canvas zoom & slider helpers and settings panel setters/reset triggers.
- **Verification**: Verified headlessly with `python -m pytest tests/ -v` (43 passed, 3 skipped in 17.35s, 0 errors).
- **Status**: Completed

### Task: RealESRGANApp fullscreen, queue triggers, upscale actions, settings accessors, and unit tests
- **Completed**: 2026-11-07
- **Changes**:
  - `gui/app.py`:
    - Added fullscreen query and toggle trigger: `is_fullscreen()`, `trigger_toggle_fullscreen()`.
    - Added queue triggers: `trigger_delete_selected()`, `trigger_clear_queue()`.
    - Added upscale triggers: `trigger_upscale()`, `trigger_process_all()`.
    - Exposed settings accessors: `denoise_strength()`, `output_extension()`.
    - Standardized GPU status text formatting with standard hyphen.
  - `gui/widgets/queue_panel.py`:
    - Added `add_item(item: QueueItem)` helper.
  - `tests/test_gui.py`:
    - Added unit test `test_real_esrgan_app_fullscreen_and_action_triggers`.
- **Verification**: Verified headlessly with `python -m pytest tests/ -v` (42 passed, 3 skipped in 14.96s, 0 errors).
- **Status**: Completed
### Task: Hardened RealESRGANApp timer lifecycle, normalized Tcl/Tk paths, and raised stdio limit
- **Completed**: 2026-11-07
- **Changes**:
  - `gui/app.py`:
    - Added `self._poll_id` tracking for the 50ms worker message polling loop, added window existence verification inside `_poll_worker` to prevent callbacks on destroyed widgets, and overrode `destroy()` to cleanly cancel `_poll_id` via `after_cancel()` upon shutdown.
  - `tests/conftest.py`:
    - Normalized `TCL_LIBRARY` and `TK_LIBRARY` path strings with forward slashes to prevent Tcl's interpreter from wrapping paths in curly braces on Windows, and raised Windows C runtime stdio file descriptor limit to 2048 via `_setmaxstdio` to eliminate intermittent Tcl `fopen` read failures during test execution.
- **Verification**: Verified headlessly with `python -m pytest tests/ -v` (41 passed, 3 skipped in 11.65s, 0 errors).
- **Status**: Completed

### Task: Toolbar button texts accessor, RealESRGANApp settings query helpers, and unit tests
- **Completed**: 2026-11-05
- **Changes**:
  - `gui/widgets/toolbar.py`:
    - Added `get_button_texts() -> dict[str, str]` to expose current button labels for inspection and localization.
  - `gui/app.py`:
    - Added public ergonomic settings query helpers on `RealESRGANApp`: `selected_model()`, `selected_category()`, `selected_scale()`, `output_directory()`, `is_face_enhance_enabled()`, and `is_denoise_enabled()`.
    - Sanitized CPU fallback status bar label to ASCII text.
  - `tests/test_gui.py`:
    - Added unit test `test_toolbar_button_texts_and_app_settings_query_helpers` verifying toolbar button labels and app settings query accessors.
- **Verification**: Verified headlessly with `python -m pytest tests/test_gui.py -v` (38 passed in 7.71s, 0 errors).
- **Status**: Completed

### Task: RealESRGANApp panel properties, drop zone visibility, and queue query helpers
- **Completed**: 2026-11-05
- **Changes**:
  - `gui/app.py`:
    - Exposed public widget properties on `RealESRGANApp`: `upscale_button`, `toolbar_widget`, `queue_widget`, `settings_widget`, `preview_widget`, `progress_widget`, and `drop_zone_widget`.
    - Added ergonomic query helpers: `is_drop_zone_visible()`, `selected_queue_item()`, `selected_queue_index()`, and `can_start_upscale()`.
  - `tests/test_gui.py`:
    - Added unit test `test_real_esrgan_app_panel_properties_and_operational_helpers` verifying panel property accessors, drop zone visibility transitions, empty and populated queue queries, and upscale readiness predicates.
- **Verification**: Verified headlessly with `python -m pytest tests/test_gui.py -v` (37 passed in 7.69s, 0 errors).
- **Status**: Completed

### Task: RealESRGANApp status properties, operational query helpers, and unit tests
- **Completed**: 2026-11-05
- **Changes**:
  - `gui/app.py`:
    - Exposed public status bar properties on `RealESRGANApp`: `status_label`, `gpu_label`, `status_tooltip`, and `gpu_tooltip`.
    - Added ergonomic operational query helpers: `status_message()`, `gpu_info_text()`, `is_batch_mode()`, `is_upscaling()`, `queue_count()`, and `has_queue_items()`.
  - `tests/test_gui.py`:
    - Added unit test `test_real_esrgan_app_properties_and_query_helpers` verifying property accessors, default messages, GPU readout, batch/upscaling state tracking, queue counts, and dynamic label updates.
- **Verification**: Verified headlessly with `python -m pytest tests/ -v` (39 passed, 3 skipped in 9.59s, 0 errors).
- **Status**: Completed

### Task: PreviewCanvas widget properties, playback and zoom state query helpers, and unit tests
- **Completed**: 2026-11-04
- **Changes**:
  - `gui/widgets/preview_canvas.py`:
    - Exposed public widget properties on `PreviewCanvas`: `canvas`, `zoom_frame`, `zoom_out_button`, `zoom_label`, `zoom_in_button`, `controls_frame`, `timeline_slider`, `prev_button`, `play_button`, `next_button`, and `time_label`.
    - Added ergonomic query helpers: `has_input()`, `has_output()`, `is_video()`, `is_paused()`, `slider_position()`, `current_frame()`, `total_frames()`, `time_text()`, `zoom_percent_text()`, and `button_tooltips()`.
  - `tests/test_gui.py`:
    - Added unit test `test_preview_canvas_properties_and_query_helpers` verifying widget property accessors, initial query states, tooltips dictionary, input/output image loading, and clear lifecycle.
- **Verification**: Verified headlessly with `python -m pytest tests/ -v` (38 passed, 3 skipped in 20.71s, 0 errors).
- **Status**: Completed

### Task: Toolbar widget properties, Save query helper, and unit tests
- **Completed**: 2026-11-04
- **Changes**:
  - `gui/widgets/toolbar.py`:
    - Exposed public widget properties on `Toolbar`: `open_button`, `save_button`, `output_button`, and `about_button`.
    - Added ergonomic query helper: `is_save_enabled()` returning boolean state.
  - `tests/test_gui.py`:
    - Expanded unit test `test_toolbar_and_tooltip` asserting widget property accessors and save enabled state queries.
- **Verification**: Verified headlessly with `python -m pytest tests/test_gui.py -v` (34 passed in 6.53s, 0 errors).
- **Status**: Completed

### Task: SettingsPanel widget properties, configuration query helpers, and unit tests
- **Completed**: 2026-11-04
- **Changes**:
  - `gui/widgets/settings_panel.py`:
    - Exposed public widget properties on `SettingsPanel`: `upscale_button`, `reset_button`, `model_dropdown`, `category_radios`, `download_button`, `browse_button`, `open_folder_button`, `scale_dropdown`, `face_enhance_switch`, `denoise_slider`, `extension_dropdown`, and `tile_dropdown`.
    - Added ergonomic query helpers: `current_category()`, `current_model()`, `current_scale()`, `is_face_enhance_enabled()`, `is_denoise_enabled()`, `denoise_strength()`, `output_extension()`, and `is_upscale_enabled()`.
  - `tests/test_gui.py`:
    - Added unit test `test_settings_panel_properties_and_query_helpers` verifying widget property accessors, default category/model/scale retrieval, switch states, and upscale button enabled state toggles.
- **Verification**: Verified headlessly with `python -m pytest tests/test_gui.py -v` (34 passed in 5.20s, 0 errors).
- **Status**: Completed

### Task: QueuePanel widget properties, item and drag queries, and unit tests
- **Completed**: 2026-11-04
- **Changes**:
  - `gui/widgets/queue_panel.py`:
    - Exposed public widget properties (`count_label`, `drop_banner`, `drop_banner_label`, `list_frame`, `add_files_button`, `process_all_button`, `clear_all_button`).
    - Added ergonomic query helpers (`item_count()`, `is_empty()`, `selected_index()`, `selected_item()`, `is_drag_active()`, `button_tooltips()`).
  - `tests/test_gui.py`:
    - Added unit test `test_queue_panel_properties_and_query_helpers` verifying property accessors, empty/populated item counts, selection retrieval, drag highlight state, and button tooltips.
- **Verification**: Verified headlessly with `python -m pytest tests/test_gui.py -v` (33 passed in 5.25s, 0 errors).
- **Status**: Completed

### Task: ProgressPanel widget properties, operational state queries, and unit tests
- **Completed**: 2026-10-26
- **Changes**:
  - `gui/widgets/progress_bar.py`:
    - Exposed public widget properties (`status_label`, `eta_label`, `percent_label`, `progress_bar`, `cancel_button`).
    - Added operational state query helpers (`is_active()`, `is_cancelling()`, `current_percent()`, `batch_info()`, `status_text()`, `eta_text()`, `percent_text()`).
  - `tests/test_gui.py`:
    - Expanded `test_progress_panel_cancel_button_cursor_tooltip_and_lifecycle` testing property accessors, active state, cancel state, and batch progress.
- **Verification**: Verified headlessly with `python -m pytest tests/test_gui.py -v` (32 passed in 4.90s, 0 errors).
- **Status**: Completed

- [x] **DropZone Focus and Drag State Query Helpers, Child Label Properties, Tooltip Text Accessor, and Unit Tests** (2026-10-26)
  - Added `is_focused()`, `is_dragging()`, and `tooltip_text()` public query helpers to `DropZone` in `gui/widgets/drop_zone.py`.
  - Exposed `icon_label`, `title_label`, `subtitle_label`, and `formats_label` properties on `DropZone` for inspection and accessibility validation.
  - Expanded automated unit test `test_drop_zone_keyboard_focus_and_tooltips` in `tests/test_gui.py` asserting focus, dragging, tooltip text, and child label properties.
  - Verified with automated tests: 32 passed in 4.56s with 0 errors.

- [x] **Toolbar About Dialog State Helpers, Button Attributes, and Shortcut Tooltips** (2026-10-26)

  - Added `is_about_open()` and `close_about()` methods on `Toolbar` in `gui/widgets/toolbar.py`.

  - Exposed `_close_btn`, `_gh_btn`, and `_upstream_btn` on About dialog instance for inspection and testing.

  - Updated close button tooltip to explicitly document Return alongside Escape (`Dismiss dialog (Esc / Return)`).

  - Expanded automated unit test `test_toolbar_and_tooltip` in `tests/test_gui.py`.

  - Verified with automated tests: 1 passed in 2.72s with 0 errors.

- [x] **Toolbar About Dialog Tooltip Tracking, Clean Lifecycle Disposal, and Unit Tests** (2026-10-25)

  - Attached and tracked tooltip instances (`_about_tooltips`) on About dialog buttons (GitHub link, upstream link, and close button) in `gui/widgets/toolbar.py`.

  - Added `<Destroy>` event binding and `destroy()` disposal loop ensuring all child tooltips are cleanly released when the About dialog or toolbar is closed.

  - Expanded automated unit test `test_toolbar_and_tooltip` in `tests/test_gui.py` asserting tooltip tracking and clean disposal.

  - Verified with automated tests: 2 passed in 2.05s with 0 errors.

- [x] **PreviewCanvas Zoom Controls Pointer Cursors, Time Label Tooltip, and Lifecycle Disposal** (2026-10-25)

  - Configured pointer hand cursor (`cursor="hand2"`) across zoom out (`_zoom_out_btn`), zoom in (`_zoom_in_btn`), and fit-to-canvas zoom reset (`_zoom_label`) buttons in `gui/widgets/preview_canvas.py`.

  - Attached descriptive `ToolTip` instance (`_tip_time`) to playback time label (`_time_label`) indicating current video playback time and total duration.

  - Added `_tip_time` to `destroy()` disposal loop for clean widget and tooltip lifecycle cleanup.

  - Expanded automated unit tests `test_preview_canvas_zoom_controls_and_input_guards` and `test_preview_canvas_video_controls_cursors_and_tooltips` in `tests/test_gui.py` asserting pointer cursors on zoom controls and tooltip text on time label.

  - Verified with automated tests: 2 passed in 0.77s with 0 errors.

- [x] **ProgressPanel ETA and Percentage Label Tooltips, Automatic Disposal, and Test Coverage** (2026-10-25)

  - Attached descriptive `ToolTip` instances to `_eta_label` ("Estimated remaining processing time") and `_pct_label` ("Current operation completion percentage") in `gui/widgets/progress_bar.py` with automatic disposal on `destroy()`.

  - Expanded automated unit test `test_progress_panel_cancel_button_cursor_tooltip_and_lifecycle` in `tests/test_gui.py` asserting `_eta_tooltip` and `_pct_tooltip` presence, text, and inclusion in `_tooltips` list.

  - Verified with full test suite: 32 passed, 0 failures in 9.41s.

- [x] **DropZone Tooltip Disposal Lifecycle, ToolTip Hide Alias, and Repository-Wide Hyphen Standardization** (2026-10-22)

  - Enhanced `DropZone.destroy()` in `gui/widgets/drop_zone.py` to invoke `self._tooltip.destroy()` ensuring tooltip bindings and pending timers are cleanly released upon widget destruction.

  - Added `hide = hide_tip` alias to `ToolTip` in `gui/widgets/tooltip.py` for API consistency and backwards compatibility.

  - Standardized em dashes and en dashes to hyphens across all GUI docstrings, comments, and config modules (`app.py`, `model_manager.py`, `upscale_controller.py`, `config.py`, `image_utils.py`, `video_utils.py`, `drop_zone.py`, `preview_canvas.py`, `queue_panel.py`, `toolbar.py`).

  - Expanded automated unit test `test_drop_zone_keyboard_focus_and_tooltips` in `tests/test_gui.py` asserting clean tooltip destruction and widget unbinding.

  - Verified with full test suite: 32 passed, 0 failures in 4.86s.

- [x] **ProgressPanel Status and Progress Bar Tooltips, Robust Time Formatting, and Hyphen Standardization** (2026-10-22)

  - Attached descriptive `ToolTip` instances to `_status_label` ("Current operation or batch processing status") and `_bar` ("Progress of current operation or batch") with automatic disposal on `destroy()`.

  - Hardened `_fmt_time()` against invalid/non-numeric/negative input values with safe float coercion and fallback to `"0s"`.

  - Standardized em dashes to hyphens in module docstrings, batch prefix formatting, and status updates.

  - Expanded automated unit test `test_progress_panel_cancel_button_cursor_tooltip_and_lifecycle` and `test_progress_panel_time_formatting` in `tests/test_gui.py`.

  - Verified with full test suite: 32 passed, 0 failures in 4.97s.

- [x] **QueuePanel Item Cards Pointer Affordance, About Dialog Return Dismissal, and Browser Launch Guards** (2026-10-20)

  - Configured pointer hand cursor (`cursor="hand2"`) across item cards (`card`), name labels (`name_label`), and status labels (`info_label`) in `QueuePanel`.

  - Added `<Return>` key binding on About dialog to dismiss alongside `<Escape>`.

  - Guarded About dialog `grab_set()` and `webbrowser.open_new_tab()` during automated test runs (`"PYTEST_CURRENT_TEST" in os.environ` or `HEADLESS`).

  - Added automated unit test verification in `tests/test_gui.py` (`test_queue_panel_item_tooltip_integration` and `test_toolbar_and_tooltip`).

  - Verified with full test suite: 32 passed, 0 failures in 8.53s.

- [x] **SettingsPanel Option Menus, Radio Buttons, Checkboxes, and Slider Pointer Affordances, Upscale Shortcut Hint, and Dash Standardization** (2026-10-14)

  - Configured pointer hand cursor (`cursor="hand2"`) across category radio buttons (`_category_radios`), model/scale/tile/alpha/format option menus (`_model_dropdown`, `_scale_dropdown`, `_tile_dropdown`, `_alpha_dropdown`, `_ext_dropdown`), face enhancement checkbox (`_face_check`), FP32 precision checkbox (`_fp32_check`), and denoise strength slider (`_denoise_slider`).

  - Added keyboard shortcut cues to tooltips: `(Return)` on primary upscale button (`_upscale_btn`) and `(Ctrl+Shift+O)` on open output folder button (`_open_folder_btn`).

  - Standardized all em dashes in comments and headers to hyphens (`-`).

  - Expanded automated unit test `test_settings_panel_action_buttons_and_open_folder` in `tests/test_gui.py` validating cursors on all option menus, radio buttons, checkboxes, slider, and shortcut cues in tooltips.

  - Verified with full test suite: 32 passed, 0 failures in 5.85s.



- [x] **Process All Shortcuts, F1 Help, Status Bar Tooltips, and Headless File Explorer Guards** (2026-10-14)

  - Added `<Control-p>`, `<Control-P>`, and `<Control-Return>` keyboard shortcuts triggering batch upscale (`_process_all`) with active text-entry focus protection.

  - Added `<Control-Shift-O>` and `<Control-Shift-o>` keyboard shortcuts to open destination folder directly from anywhere in the app.

  - Added standard `<F1>` shortcut to open the About dialog.

  - Attached descriptive `ToolTip` instances to status bar labels (`_status_text` and `_gpu_label`) with clean shutdown disposal in `_on_close()`.

  - Added shortcut key hints to button tooltips in `Toolbar` (`_output_btn`, `_about_btn`) and `QueuePanel` (`_add_files_btn`, `_process_all_btn`).

  - Added headless automated execution guards to `_open_file_in_explorer` in `QueuePanel` and `_open_output_folder` in `RealESRGANApp` to prevent spawning external file manager processes during test runs.

  - Added automated unit test coverage `test_queue_and_toolbar_shortcuts_and_explorer_guards` and `test_app_shortcuts_and_status_bar_tooltips` in `tests/test_gui.py`.

  - Verified with full test suite: 32 passed with 0 errors.



- [x] **PreviewCanvas Video Controls Hand Cursors, Tooltips, and Lifecycle Disposal** (2026-10-06)

  - Configured pointer hand cursor (`cursor="hand2"`) across video playback controls (`_timeline_slider`, `_prev_btn`, `_play_btn`, `_next_btn`) in `gui/widgets/preview_canvas.py`.

  - Added descriptive `ToolTip` instances for seeking timeline, stepping backward 1 frame, stepping forward 1 frame, and dynamic play/pause state feedback ("Play Video (Space)" vs "Pause Video (Space)").

  - Updated `destroy()` lifecycle to cleanly dispose video control tooltips alongside existing zoom tooltips.

  - Added automated unit test coverage `test_preview_canvas_video_controls_cursors_and_tooltips` in `tests/test_gui.py`.

  - Verified with full test suite: 30 passed with 0 errors.



- [x] **SettingsPanel Action Button Cursors, Tooltips, and Quick Open Output Folder Action** (2026-10-03)

  - Configured pointer hand cursor (`cursor="hand2"`) across action buttons (`_browse_btn`, `_open_folder_btn`, `_download_btn`, `_reset_btn`, and `_upscale_btn`) in `gui/widgets/settings_panel.py`.

  - Added dedicated quick-access "↗" button (`_open_folder_btn`) in the destination folder group with descriptive tooltip to open the current output directory directly in the OS file explorer.

  - Implemented `_open_output_folder_in_os()` with cross-platform OS folder opening and headless automated execution guards to prevent spawning external file manager processes during test runs.

  - Added descriptive tooltip to the primary upscale action button (`_upscale_btn`).

  - Added automated unit test coverage `test_settings_panel_action_buttons_and_open_folder` in `tests/test_gui.py`.

  - Verified with full test suite: 32 passed, 3 skipped, 0 failures.



- [x] **ProgressPanel Cancel Button Hand Cursor, Tooltip Lifecycle, and State Restoration** (2026-10-03)

  - Configured pointer hand cursor (`cursor="hand2"`) and attached descriptive `ToolTip` ("Cancel the currently active processing operation") to `_cancel_btn` in `gui/widgets/progress_bar.py`.

  - Implemented clean widget destruction lifecycle (`destroy()`) safely disposing tooltip popup instances.

  - Ensured cancel button state (`state="normal"`) is automatically restored whenever a new operation or batch starts (`start()`) or when the progress bar is reset to idle (`reset()`).

  - Added automated unit test `test_progress_panel_cancel_button_cursor_tooltip_and_lifecycle` in `tests/test_gui.py`.

  - Verified with full test suite: 28 passed, 0 failures in 3.74s.



- [x] **Toolbar Button Attributes, Hand Cursors, Tooltips Lifecycle, and About Dialog Dismissal** (2026-10-03)

  - Exposed all toolbar action buttons as instance attributes (`_open_btn`, `_save_btn`, `_output_btn`, `_about_btn`).

  - Added pointer hand cursor (`cursor="hand2"`) across all toolbar and About dialog action buttons.

  - Implemented clean tooltip tracking (`_tooltips`) and disposal lifecycle (`destroy()`).

  - Added `<Escape>` key binding to cleanly dismiss the About dialog and added tooltips to dialog buttons.

  - Expanded unit test coverage `test_toolbar_and_tooltip` in `tests/test_gui.py`.

  - Verified with full test suite: 27 passed, 0 failures in 3.61s.

- [x] **QueuePanel Empty State Visual Placeholder, Action Button Attributes, Hand Cursors, and Tooltips** (2026-10-02)

  - Added an empty state placeholder ("📂 Queue is empty / Click '+ Add Files' or drag images here") displayed when no files are in the queue.

  - Exposed bottom action buttons as instance attributes (`_add_files_btn`, `_clear_all_btn`) and attached ergonomic tooltips to all three actions (`_add_files_btn`, `_process_all_btn`, `_clear_all_btn`).

  - Added pointer hand cursor (`cursor="hand2"`) across all bottom action buttons.

  - Added clean tooltip lifecycle management (`_button_tooltips`) ensuring button tooltips are disposed when `QueuePanel` is destroyed without interfering with dynamic item tooltip rebuilding.

  - Added automated unit test coverage `test_queue_panel_empty_state_and_button_tooltips` in `tests/test_gui.py`.

  - Verified with full test suite: 32 passed, 1 skipped, 0 failures in 12.46s.

- [x] **DropZone Keyboard Navigation, Focus Ring, Hover Affordance, and Tooltips** (2026-10-02)

  - Added full keyboard accessibility to `DropZone`: configured canvas focus traversal, active focus ring (`#3b82f6`) on `<FocusIn>` / `<FocusOut>`, and keyboard file dialog activation via `<Return>` and `<space>`.

  - Added subtle hover highlight border (`#666666`) and pointer hand cursor (`cursor="hand2"`) across the drop frame and child labels.

  - Attached descriptive `ToolTip` ("Click to browse images or videos, or drag and drop files directly onto this zone") to the drop zone container and child labels with clean `destroy()` lifecycle disposal.

  - Added unit test coverage `test_drop_zone_keyboard_focus_and_tooltips` in `tests/test_gui.py`.

  - Verified with full headless test suite: 29 passed, 3 skipped, 0 failures in 4.46s.

- [x] **Interactive Zoom Overlay Controls & Focus-Guarded Slider Navigation in PreviewCanvas** (2026-09-26)

  - Replaced static zoom label with interactive zoom overlay bar (`_zoom_frame`) featuring zoom out (`-`), reset/fit (`100%`), and zoom in (`+`) buttons with accessible `ToolTip` bindings (`Ctrl+-`, `Ctrl+0`, `Ctrl++`).

  - Added smart text input focus guard `_is_text_entry_focused()` to `PreviewCanvas` preventing `<Left>`, `<Right>`, and `<space>` from intercepting keystrokes when the user is typing or navigating inside settings entries or text boxes.

  - Wired spacebar shortcut `<space>` to toggle video play/pause when a video is loaded in `PreviewCanvas`.

  - Implemented clean widget destruction lifecycle (`destroy()`) that stops active video threads and disposes child tooltip popups.

  - Added unit test coverage `test_preview_canvas_zoom_controls_and_input_guards` in `tests/test_gui.py`.

  - Verified with full headless test suite: 25 passed in 3.38s with 0 errors.

- [x] **SettingsPanel Reset to Defaults, Return Key Commit, and Comprehensive Tooltips** (2026-09-25)

  - Added "↺ Reset to Defaults" action button in `gui/widgets/settings_panel.py` and implemented `reset_to_defaults()` restoring model category, model selection, scaling factor, tile geometry, padding, face enhancement, precision, alpha upsampling, output format, suffix, and output directory back to default values.

  - Bound `<Return>` key on text entries (`tile_pad`, `pre_pad`, `suffix`, `output_folder`) to immediately commit typed changes and notify subscribers without requiring mouse click-away focus loss.

  - Enriched all controls (model category, model dropdown, download button, scale, tile size, padding, face restoration, denoise slider, precision, alpha channel, format, suffix, destination folder, and browse button) with descriptive, accessible `ToolTip` affordances.

  - Implemented clean tooltip destruction lifecycle (`destroy()`) to prevent lingering hover timers.

  - Corrected `setup.cfg` pytest configuration from greedy `addopts=tests/` to standard `testpaths = tests`, and cleansed line ending corruptions and sync duplicates in `.gitignore`.

  - Added automated unit test coverage `test_settings_panel_reset_to_defaults_and_tooltips` in `tests/test_gui.py`.

  - Verified with full headless test suite: 24 passed in 3.87s.

- [x] **Estimated Time Remaining (ETA) & Batch Progress in ProgressPanel** (2026-09-08)

  - Enhanced `ProgressPanel` with multi-item batch tracking (`_batch_total`, `_batch_current`, `_item_durations`), monotonic overall progress bar calculation across all queued items, and intelligent ETA estimation based on completed item average processing speed.

  - Formatted time durations cleanly across ranges: seconds (`12s`), minutes (`1m 05s`, `2m`), and hours (`1h 01m`).

  - Added `MsgType.BATCH_COMPLETE` to `UpscaleController` and emitted completion signal with item totals once batch completes.

  - Hardened batch lifecycle in `gui/app.py`: prevented premature completion callbacks on intermediate items, maintained cancel button visibility until batch finished or cancelled, and kept persistent item progress counters `[X/Y]`.

  - Added unit and headless GUI integration tests (`test_batch_complete_emission`, `test_progress_panel_time_formatting`, `test_progress_panel_batch_progress_and_eta`) in `tests/test_gui.py`.

  - Verified with full headless test suite: 28 passed, 1 skipped, 0 failures in 11.58s.

- [x] **Keyboard Navigation in QueuePanel** (2026-09-08)

  - Added keyboard bindings for `<Up>`, `<Down>`, `<Delete>`, and `<BackSpace>` to `QueuePanel` allowing intuitive item selection and deletion without mouse reliance.

  - Implemented smart text input focus guard (`_is_text_entry_focused`) to ensure navigation keys never intercept text typing in active entries or spinboxes.

  - Added click focus integration (`_set_panel_focus`) on item cards and labels.

  - Added comprehensive automated test `test_queue_panel_keyboard_navigation` in `tests/test_gui.py`.

  - Verified with headless test suite: 25 passed, 1 skipped, 0 failures in 8.33s.

- [x] **Fix App Startup Failure & Harden main.py Launch Pipeline** (2026-09-07)

  - Resolved startup crash (`AttributeError: module 'torch' has no attribute 'set_num_threads'`): cleared corrupted/conflicting PyTorch packages and OneDrive `-GALAXY` sync conflict files from `.venv\Lib\site-packages`.

  - Reinstalled clean PyTorch 2.5.1 with CUDA 12.1 acceleration (`torch==2.5.1+cu121`, `torchvision==0.20.1+cu121`) and `pytest`.

  - Created `tests/conftest.py` with global `torchvision.transforms.functional_tensor` compatibility patch for `basicsr`.

  - Hardened `main.py`: initialized logging early before heavy imports to capture startup tracebacks, guarded PyTorch/OpenCV thread setup, cleanly handled `KeyboardInterrupt` to avoid console traceback spam, and added GUI error modal fallback on unexpected crashes.

  - Verified with full test suite: 14 passed, 1 skipped, 0 failures in 68s.

- [x] **Headless Test Suite & Cross-Platform Windows GUI/UX Hardening**

  - Added comprehensive headless test suite `tests/test_gui.py` covering `Config`, `ImageUtils`, `ModelManager`, `UpscaleJob`, `UpscaleController`, and CustomTkinter widgets (`SettingsPanel`, `ProgressPanel`, `QueuePanel`).

  - Fixed Windows path backslash matching in `tests/test_dataset.py`.

  - Added CUDA availability skips for GPU-only tests in `tests/test_model.py` and pretrained weight checks in `tests/test_utils.py`.

  - Hardened window geometry persistence in `gui/app.py` against multi-monitor setups with negative coordinates.

  - Added video file handling and preview integrations in `preview_canvas.py` and `app.py`.

  - Ensured all tests execute non-interactively with 100% pass/skip rate (12 passed, 3 skipped, 0 failures).

- [x] **Batch Cancellation & Queue Context Menu Hardening** (2026-09-07)

  - Added queue context menu actions (Open File, Show in File Explorer, Copy Path, Reset Status to Queued) in `gui/widgets/queue_panel.py`.

  - Added padding and denoise strength settings persistence in `gui/widgets/settings_panel.py`.

  - Refactored headless test suite fixture `ctk_root` with class-scoped reuse and per-test child widget cleanup to prevent Windows Tcl interpreter reinitialization crashes (`invalid command name "tcl_findLibrary"`).

  - Added test coverage for batch execution cancellation (`test_batch_progress_and_cancellation`) and queue context menu status reset (`test_queue_panel_context_menu_and_status_reset`).

  - Verified with full test suite: 20 passed, 1 skipped, 0 failures.



- [x] **Drag-and-Drop Visual Indicator & Direct Queue Drop** (2026-09-07)

  - Added visual drag indicator border (`#3b82f6`) and drop banner (`⬇ Drop files here to add`) to `QueuePanel` when files are dragged over the queue.

  - Implemented `set_drag_highlight()`, `_on_drag_enter()`, `_on_drag_leave()`, and `_on_dnd_drop()` with safe OS path parsing and image/video format validation.

  - Connected `on_files_dropped` callback to `app._on_files_received` so dropping onto `QueuePanel` adds files to the queue and updates application state.

  - Added `pythonpath=.` to `setup.cfg` for seamless test module resolution.

  - Added automated test `test_queue_panel_drag_and_drop_visual_indicator` verifying drag enter, highlight activation, banner packing, drag leave, and drop event parsing.

  - Verified with full test suite: 21 passed, 1 skipped, 0 failures.

- [x] Add thumbnail preview tooltip on hover over completed queue items (2026-09-07)

  - Created reusable `ToolTip` and `ThumbnailToolTip` in `gui/widgets/tooltip.py` with 350ms ergonomic hover delay filter, automatic cancel on leave/click, and screen edge bound checking.

  - Added thumbnail rendering and lazy caching for completed upscaled results (capped at 150px) and source items via `PIL` and `ImageTk.PhotoImage`.

  - Added upscale metadata (dimensions and file size) to completed preview tooltips, and diagnostics formatting for error items.

  - Unified `Toolbar` tooltip usage by importing `ToolTip` from `gui.widgets.tooltip`.

  - Added robust tooltip lifecycle management (`_cleanup_tooltips()`, `destroy()`) in `QueuePanel` to cleanly destroy popup windows and cancel pending timers during item clearing, rebuilding, or window destruction.

  - Added automated unit test coverage in `tests/test_gui.py` (`test_tooltip_lifecycle`, `test_thumbnail_tooltip_completed_and_error`, `test_queue_panel_item_tooltip_integration`).

  - Verified with headless test suite: 19 passed, 0 failures in 5.02s.



## Backlog

- ~~[Correctness - Medium] **Alpha upsampler** in Settings has no effect: `UpscaleController` never passes `alpha_upsampler` to `enhance` (read in the code 2026-12-28). It also is not remembered between sessions.~~ (GUI-20270101-alpha-setting)
- ~~[Correctness - Check on Windows] `cv2.imread` and `cv2.imwrite` may fail for folders or files with accents such as `Imágenes`, although the preview shows them. Test on Windows, then read and write through `np.fromfile`/`imdecode` and `imencode` if confirmed.~~ (Confirmed and fixed 2026-12-30, GUI-20261230-accented-paths)
- [UX - Low] Dropping or opening only unsupported files does nothing and says nothing (`_on_files_received` in `gui/app.py`).
- [UX - Low] TIFF files with a rotation note fail with "Cannot read" (OpenCV 4.14 and 5.1).

- ~~[UX - Medium] After Cancel the file being processed keeps showing "Processing... N%" in the queue (read in `gui/app.py`, `MsgType.LOG`, 2026-12-22; not reproduced yet).~~ (Done 2026-12-22, GUI-20261222-cancel-status)

<!-- Prioritized list of identified issues and ergonomics tasks -->



