# Real-ESRGAN-GUI - AI development rules

A desktop app (CustomTkinter) for enlarging images and videos with Real-ESRGAN models. It uses Tk, not Qt.

## Before you start

1. Read [AGENTS.md](AGENTS.md) for shared rules, claims and review.
2. Check the In Progress sections of `AGENT_TASK_LOG.md` and `GUI_UX_TASK_LOG.md`, and open pull requests, before you claim work. Do not read the whole logs.
3. Trust the code over a guide. If they disagree, check the behavior and correct the guide.

## Where things are

- `python run_gui.py` starts the app. `main.py` also starts it, with logging and thread limits.
- `gui/app.py` is the main window. `gui/widgets/` holds its parts.
- `gui/controllers/upscale_controller.py` runs the jobs. `model_manager.py` handles model files.
- `realesrgan/` and the `inference_*.py` scripts are the upstream engine. Change them only when the fix belongs there.

## Rules

- Never overwrite the user's original image or video. Two inputs with the same name need two separate results.
- Replace an earlier result only after the new file is complete. Cancelling or failing must keep the old one.
- Each result stays with its own file when the queue is reordered or edited during a run.
- Run upscaling on the worker thread. Update widgets only from the main thread.
- Upscaling invents detail. Do not describe the result as recovered or measured data.
- The owner has decided that all his apps are dark only. Do not add or extend other themes. The app is already dark. The unused `theme` setting in `gui/utils/config.py` still lists others. This covers the interface, not user images.

## Tests

- `python -m pytest tests -q`. It needs PyTorch, the packages in `requirements.txt`, Tk and a display. On Linux without a display, start it with `xvfb-run -a`.
- Run only the `tests` folder. `test_run.py`, `test_deadlock.py`, `test_realesrganer.py` and `isolated_test.py` in the main folder are old manual scripts.
- Video tests need FFmpeg. Say so when tests were skipped or could not run.

## Documentation

There is no HTML manual yet. When a workflow changes, update the GUI section of `README.md`.

## Delivery

- Work on a branch and open a pull request. Never push to `master` directly. Where `AGENTS.md` says `git push`, push the task branch only.
- This is a fork of `xinntao/Real-ESRGAN`. Open pull requests only in the owner's repository, never upstream. Keep upstream code, license and citations intact unless the change needs them.
- Before you call a failing test an existing problem, run it on a clean `master`.
- Keep this file short. Put detail in `docs/`.
