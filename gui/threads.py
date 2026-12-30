"""gui/threads.py — stop background QThreads before Qt is torn down.

Destroying a QThread that is still running makes Qt call abort() (macOS: "Python quit unexpectedly";
Linux: a core dump). A finished worker's thread can still be running at exit, because the queued
``thread.quit`` needs the main event loop, which has stopped by then. So every QThread the GUI starts is
registered with ``track_thread``, and ``finish_threads`` quits and joins them at exit.
"""
import atexit
import os
import sys
import time
import weakref

# Imported before the atexit registration below: atexit runs last-in-first-out, so finish_threads
# runs before PySide's own shutdown handler destroys the QThreads.
from PySide6.QtCore import QThread

_GRACE_SECONDS = 2.0
_THREADS = weakref.WeakSet()


def track_thread(thread: QThread) -> QThread:
    """Register *thread* to be stopped at exit; returns it."""
    _THREADS.add(thread)
    return thread


def finish_threads(grace=_GRACE_SECONDS) -> bool:
    """Quit and join every tracked thread within *grace* seconds in total. True if none is left running."""
    running = []
    for thread in list(_THREADS):
        try:
            if thread.isRunning():
                thread.quit()
                running.append(thread)
        except RuntimeError:      # the C++ object is already deleted (deleteLater)
            pass
    deadline = time.monotonic() + grace
    all_done = True
    for thread in running:
        try:
            all_done &= thread.wait(max(0, int((deadline - time.monotonic()) * 1000)))
        except RuntimeError:
            pass
    return all_done


def exit_app(code: int):
    """End the GUI process. A worker still blocked (e.g. in a network call) can't be stopped safely, so
    then skip the interpreter teardown that would abort; SQLite rolls back an unfinished transaction."""
    if not finish_threads():
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(code)
    sys.exit(code)


atexit.register(finish_threads)
