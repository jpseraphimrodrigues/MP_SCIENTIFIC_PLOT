"""Run slow reading off the interface thread, with a cancellable progress box."""

import threading
from collections.abc import Callable

from PySide6.QtCore import QEventLoop, Qt, QTimer
from PySide6.QtWidgets import QProgressDialog, QWidget

from ..data import ImportCancelled

SHOW_AFTER_MS = 250


def run_cancellable[T](
    parent: QWidget | None, text: str, work: Callable[[Callable[[], bool]], T]
) -> T | None:
    """work(cancelled) must not touch widgets. Returns None if the user cancelled.

    The progress box is modal, so the project cannot be edited while the thread runs.
    """
    stop = threading.Event()
    outcome: dict = {}

    def target() -> None:
        try:
            outcome["result"] = work(stop.is_set)
        except BaseException as error:  # handed to the caller below
            outcome["error"] = error

    thread = threading.Thread(target=target, daemon=True)
    thread.start()
    thread.join(0.05)  # quick files finish here, without an event loop or a box
    if thread.is_alive():
        box = QProgressDialog(text, "Cancelar", 0, 0, parent)
        box.setWindowModality(Qt.WindowModality.ApplicationModal)
        box.setAutoReset(False)
        box.setAutoClose(False)
        box.reset()  # keeps Qt's own delayed pop-up from firing
        box.canceled.connect(stop.set)
        loop = QEventLoop()
        poll = QTimer(interval=30)
        poll.timeout.connect(lambda: None if thread.is_alive() else loop.quit())
        appear = QTimer(singleShot=True, interval=SHOW_AFTER_MS)
        appear.timeout.connect(box.show)
        poll.start()
        appear.start()
        loop.exec()
        poll.stop()
        appear.stop()
        box.canceled.disconnect(stop.set)  # closing the box also emits it
        box.close()
        box.deleteLater()
    if stop.is_set() or isinstance(outcome.get("error"), ImportCancelled):
        return None
    if "error" in outcome:
        raise outcome["error"]
    return outcome["result"]
