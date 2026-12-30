"""gui/threads.py — a leftover QThread must not abort the process at exit.

Each case runs in a subprocess, because the failure is an abort() during interpreter shutdown.
"""
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path

import pytest

pytest.importorskip("PySide6.QtWidgets")

REPO = Path(__file__).resolve().parent.parent

_START = """
import threading, time
from PySide6.QtWidgets import QApplication, QWidget
from gui.panels.base import _BgDeliveryMixin, run_in_thread
from gui.threads import exit_app
class Owner(_BgDeliveryMixin, QWidget):
    pass
app = QApplication([])
owner = Owner()
ran = threading.Event()
"""


def _run(body):
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    return subprocess.run([sys.executable, "-c", _START + body], cwd=REPO, env=env,
                          capture_output=True, text=True, timeout=60)


class LeftoverThreadExitTest(unittest.TestCase):
    def test_finished_worker_without_event_loop_exits_cleanly(self):
        r = _run("thread, _ = run_in_thread(owner, ran.set)\n"
                 "assert ran.wait(10)\n"
                 "assert thread.isRunning()\n")      # the queued quit was never processed
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("QThread: Destroyed", r.stderr)

    def test_exit_app_with_a_blocked_worker_keeps_the_exit_code(self):
        t0 = time.monotonic()
        r = _run("run_in_thread(owner, lambda: (ran.set(), time.sleep(40)))\n"
                 "assert ran.wait(10)\n"
                 "exit_app(3)\n")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertNotIn("QThread: Destroyed", r.stderr)
        self.assertLess(time.monotonic() - t0, 30)

    def test_every_gui_qthread_is_tracked(self):
        for path in (REPO / "gui").rglob("*.py"):
            for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if "= QThread(" in line:
                    self.fail(f"{path.relative_to(REPO)}:{n}: wrap it in gui.threads.track_thread()")


if __name__ == "__main__":
    unittest.main()
