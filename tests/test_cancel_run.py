"""Cancel must end the run on screen: no stuck "Processing", no false "complete".

The real window, controller, worker thread and image files are used; only the
neural network is replaced, by an upsampler that waits for the test.
"""
# ruff: noqa: F811  (tests take the imported fixture `run` as an argument)

import pytest

from gui.widgets.queue_panel import ItemStatus
from test_queue_edits_during_run import item, run  # noqa: F401  (run is a fixture)


def statuses(app):
    return [i.status for i in app.queue_panel.get_items()]


def let_worker_stop(run):
    """Release the held file and deliver everything up to the end of the run."""
    worker = run.app.upscale_ctrl._worker
    run.held.release()
    worker.join(timeout=10)
    assert not worker.is_alive()
    run.app.upscale_ctrl.poll()


def assert_shown_as_cancelled(app):
    assert ItemStatus.PROCESSING not in statuses(app)
    assert "cancelled" in app.progress_status_text().lower()
    assert "complete" not in app._status_text.cget("text").lower()
    assert app.progress_percent_text() != "100%"
    assert "Done" not in app.progress_eta_text()
    assert not app.is_progress_active()


def test_cancelling_one_file_puts_it_back_in_the_queue(run):
    app = run.app
    run.start(app._upscale_btn.invoke)
    assert item(app, "red.png").status is ItemStatus.PROCESSING

    app.progress.cancel_button.invoke()
    let_worker_stop(run)

    assert statuses(app) == [ItemStatus.QUEUED] * 3
    assert_shown_as_cancelled(app)
    assert not list(run.tmp.glob("out/*"))


@pytest.mark.parametrize("finished", [0, 1, 2])
def test_cancelling_process_all_never_claims_it_is_complete(run, finished):
    """finished=2 cancels during the last file, which used to end as complete."""
    app = run.app
    run.start(app.queue_panel._process_all_btn.invoke)
    for _ in range(finished):
        run.finish_current()

    app.progress.cancel_button.invoke()
    let_worker_stop(run)

    assert statuses(app) == [ItemStatus.COMPLETED] * finished + [ItemStatus.QUEUED] * (3 - finished)
    assert_shown_as_cancelled(app)
    assert f"{finished} of 3" in app._status_text.cget("text")
    assert len(list(run.tmp.glob("out/*"))) == finished


def test_process_all_with_one_file_can_be_cancelled(run):
    app = run.app
    app.queue_panel.remove(2)
    app.queue_panel.remove(1)
    run.start(app.queue_panel._process_all_btn.invoke)

    app.progress.cancel_button.invoke()
    let_worker_stop(run)

    assert statuses(app) == [ItemStatus.QUEUED]
    assert_shown_as_cancelled(app)


def test_a_cancelled_run_can_be_started_again(run):
    app = run.app
    run.start(app.queue_panel._process_all_btn.invoke)
    app.progress.cancel_button.invoke()
    let_worker_stop(run)

    run.start(app.queue_panel._process_all_btn.invoke)
    for _ in range(3):
        run.finish_current()

    assert statuses(app) == [ItemStatus.COMPLETED] * 3
    assert "Batch complete" in app._status_text.cget("text")


def test_escape_shows_that_the_run_is_being_cancelled(run):
    app = run.app
    run.start(app._upscale_btn.invoke)

    app.deiconify()
    app.update()
    app.focus_force()
    app.update()
    app.event_generate("<Escape>")
    app.update()
    assert app.progress.is_cancelling()

    let_worker_stop(run)
    assert_shown_as_cancelled(app)


def test_cancelling_after_the_file_was_moved_or_removed(run):
    app = run.app
    run.start(app._upscale_btn.invoke)
    app.queue_panel.move_down(0)
    app.progress.cancel_button.invoke()
    let_worker_stop(run)
    assert statuses(app) == [ItemStatus.QUEUED] * 3

    run.start(app._upscale_btn.invoke)
    app.queue_panel._clear_all_btn.invoke()
    app.progress.cancel_button.invoke()
    let_worker_stop(run)
    assert statuses(app) == []
    assert_shown_as_cancelled(app)
