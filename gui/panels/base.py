# gui/panels/base.py — Shared base class for all feature panels.

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QPushButton,
    QTableView, QTabWidget, QTextEdit, QLabel, QSizePolicy, QLineEdit,
    QDateEdit, QComboBox,
)
from PySide6.QtGui import QStandardItemModel, QStandardItem
from PySide6.QtCore import Qt, QObject, QThread, Signal, QTimer

from gui.threads import track_thread


class Worker(QObject):
    """Run a callable in a QThread and deliver the result via Qt signals.

    Usage:
        worker = Worker(fn, *args, **kwargs)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(callback)   # receives result dict
        worker.error.connect(err_callback)  # receives error str
        worker.progress.connect(status_cb)  # receives intermediate status strings
    """

    finished = Signal(object)   # emits the return value of fn(*args, **kwargs)
    error    = Signal(str)      # emits the exception message on failure
    progress = Signal(str)      # emits intermediate status messages

    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        self._fn     = fn
        self._args   = args
        self._kwargs = kwargs

    def run(self):
        try:
            result = self._fn(*self._args, **self._kwargs)
        except Exception as e:
            # Route exceptions through finished so tab-based panels can display
            # the error inside their own result area instead of triggering
            # _on_error → clear_results() which would destroy the tabs widget.
            result = {"error": f"{type(e).__name__}: {e}"}
        self.finished.emit(result)


# ── Shared background-threading plumbing ─────────────────────────────────────
#
# Extracted from ResultPanel.run_in_background so a plain QWidget (e.g. the Wikipedia
# tab's WikipediaView) can reuse the SAME GC-safe, main-thread-delivery mechanism.
# run_in_background is now a thin wrapper over run_in_thread that keeps the
# ResultPanel-only behaviour (status bar + run_btn toggling + error/thread-done
# callbacks). See completed_plans/WIKIPEDIA_TABS_PLAN.md §7.

# Module-level registry: keeps (thread, worker) pairs alive until the OS thread has
# fully exited (500 ms after thread.finished), preventing "QThread destroyed while
# running" GC crashes. ResultPanel._live_threads aliases this list for back-compat.
_LIVE_THREADS: list = []


class _BgDeliveryMixin:
    """Provides `_deliver_bg_result`, a main-thread delivery slot.

    Because it is a BOUND METHOD of a QObject living on the main thread, a queued
    connection to worker.finished runs the callback on the main thread — the property
    that lets a worker safely build QWidgets. A context-less free function / lambda has
    no QObject affinity and Qt would run it on the *worker* thread instead (see the note
    in run_in_thread). Both ResultPanel and WikipediaView inherit this.
    """

    def _deliver_bg_result(self, result):
        worker = self.sender()
        cb = getattr(worker, "_on_result_cb", None) if worker is not None else None
        if cb is None:
            cb = getattr(self, "render", None)   # ResultPanel default; None for a plain view
        if cb is None:
            return
        # The receiver may have been reset()/deleted while the worker ran; delivering to
        # a deleted Qt object raises RuntimeError — swallow rather than crash.
        try:
            cb(result)
        except RuntimeError:
            pass


def run_in_thread(owner, fn, args=(), kwargs=None, *, on_result=None,
                  on_progress=None, on_error=None, on_thread_done=None):
    """Run fn(*args, **kwargs) in a QThread, delivering the result on the main thread.

    `owner` must be a main-thread QObject that inherits `_BgDeliveryMixin` (for the
    main-thread delivery slot). `on_result` is stashed on the worker and recovered in
    `_deliver_bg_result` via sender(), so concurrent/chained workers never clobber each
    other. `on_error` / `on_progress` / `on_thread_done` are wired only when provided —
    the stock Worker never emits error/progress, so a plain owner passes neither.
    Returns (thread, worker).
    """
    kwargs = kwargs or {}
    thread = track_thread(QThread())
    worker = Worker(fn, *args, **kwargs)
    worker.moveToThread(thread)

    pair = (thread, worker)
    _LIVE_THREADS.append(pair)
    # Per-instance refs for callers that inspect them (belt-and-suspenders GC safety).
    owner._thread = thread
    owner._worker = worker
    worker._on_result_cb = on_result

    thread.started.connect(worker.run)
    worker.finished.connect(owner._deliver_bg_result, Qt.ConnectionType.QueuedConnection)
    worker.finished.connect(thread.quit)
    if on_error is not None:
        worker.error.connect(on_error, Qt.ConnectionType.QueuedConnection)
    if on_progress is not None:
        worker.progress.connect(on_progress, Qt.ConnectionType.QueuedConnection)
    if on_thread_done is not None:
        thread.finished.connect(on_thread_done)
    thread.finished.connect(
        lambda p=pair: QTimer.singleShot(
            500,
            lambda: (_LIVE_THREADS.remove(p) if p in _LIVE_THREADS else None)
        )
    )
    thread.start()
    return thread, worker


class ResultPanel(_BgDeliveryMixin, QWidget):
    """Base class for all feature panels.

    Subclasses build their input form in build_inputs() and implement
    calculate() which calls a core function and passes the result to render().

    Class-level thread registry keeps QThread wrappers alive until the OS
    thread has fully exited — prevents "QThread destroyed while running" GC
    errors that occur when CPython's refcount immediately destroys a wrapper
    while Qt's internal running-flag is still true.

    Layout:
        - build_inputs() places widgets above the results area (form rows,
          calculate button, etc.)
        - build_results_area() creates a QTextEdit in the lower portion
          (panels that prefer QTableView override or supplement this)
    """

    # Back-compat alias to the module-level registry (see run_in_thread). The list is
    # shared, so any external reader of ResultPanel._live_threads sees live entries.
    _live_threads = _LIVE_THREADS

    def __init__(self, window):
        super().__init__()
        self.window = window
        self._outer_layout = QVBoxLayout(self)
        self._outer_layout.setContentsMargins(0, 0, 0, 0)
        self._outer_layout.setSpacing(0)
        self._init_container()

    def _init_container(self):
        """(Re)create the inner container and populate it via build_inputs/build_results_area."""
        self._container = QWidget()
        self._layout = QVBoxLayout(self._container)
        self._layout.setContentsMargins(8, 8, 8, 8)
        self._layout.setSpacing(6)
        self._outer_layout.addWidget(self._container)
        self.build_inputs()
        self.build_results_area()
        # Constrain all input buttons to their natural text width.
        for btn in self._container.findChildren(QPushButton):
            btn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        # Cap all form input fields to 300 px wide.
        for widget_type in (QLineEdit, QDateEdit, QComboBox):
            for field in self._container.findChildren(widget_type):
                if not field.property("no_width_cap"):
                    field.setMaximumWidth(300)

    def reset(self):
        """Reset panel to its initial load state by rebuilding all content."""
        self._outer_layout.removeWidget(self._container)
        self._container.deleteLater()
        self._init_container()

    # ── Override points ───────────────────────────────────────────────────────

    def build_inputs(self):
        """Override to add input widgets above the results area."""

    def build_results_area(self):
        """Default results area: a read-only monospace QTextEdit."""
        self.result_text = QTextEdit()
        self.result_text.setReadOnly(True)
        self.result_text.setFontFamily("Courier New")
        self._layout.addWidget(self.result_text)

    # ── Helpers ───────────────────────────────────────────────────────────────

    def make_table(self, headers: list, rows: list) -> QTableView:
        """Create a QTableView populated with *headers* (single row) and *rows*.

        Each element of *rows* is a list of values; None is shown as 'N/A'.
        The caller is responsible for adding the returned view to a layout.
        """
        model = QStandardItemModel(len(rows), len(headers))
        model.setHorizontalHeaderLabels(headers)
        for r, row in enumerate(rows):
            for c, val in enumerate(row):
                item = QStandardItem(str(val) if val is not None else "N/A")
                item.setEditable(False)
                model.setItem(r, c, item)
        view = QTableView()
        view.setModel(model)
        view.horizontalHeader().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        view.setSortingEnabled(True)
        view.horizontalHeader().setStretchLastSection(True)
        view.resizeColumnsToContents()
        return view

    def clear_results(self):
        """Remove every widget from the layout except those added in build_inputs()."""
        # Widgets added by build_inputs are tracked in self._input_count
        keep = getattr(self, "_input_count", 0)
        while self._layout.count() > keep:
            item = self._layout.takeAt(keep)
            w = item.widget()
            if w:
                w.deleteLater()

    def add_result_widget(self, widget):
        """Append a widget to the results section (below inputs)."""
        self._layout.addWidget(widget)

    def show_error(self, message: str):
        """Display an error message in the results area."""
        self.clear_results()
        label = QLabel(message)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet("color: red;")
        self.add_result_widget(label)

    def set_status(self, msg: str):
        """Update the main window status bar."""
        self.window.statusBar().showMessage(msg)

    # ── Background threading (Phase C+) ──────────────────────────────────────

    def run_in_background(self, fn, *args, on_result=None, on_progress=None, **kwargs):
        """Execute fn(*args, **kwargs) in a QThread.

        Disables run_btn (if present), shows "Working…" in the status bar,
        then delivers the result to on_result (or self.render) on the main
        thread when the worker finishes.

        on_progress: optional callable(str) for intermediate status updates.
          If None, progress messages are shown in the status bar.

        Active threads are kept in self._bg_threads to prevent premature GC.
        Chained calls (e.g. SIMBAD → database) each create their own thread;
        using a list ensures the first thread is not destroyed while it is
        still winding down when the second call overwrites self._thread.
        """
        self.set_status("Working…")
        if hasattr(self, "run_btn"):
            self.run_btn.setEnabled(False)

        callback    = on_result   if on_result   is not None else self.render
        progress_cb = on_progress if on_progress is not None else self.set_status

        # Delegate to the shared plumbing. Delivery is routed through
        # self._deliver_bg_result (from _BgDeliveryMixin) so it lands on the main
        # thread; the ResultPanel-only error/thread-done callbacks are passed through.
        run_in_thread(
            self, fn, args, kwargs,
            on_result=callback,
            on_progress=progress_cb,
            on_error=self._on_error,
            on_thread_done=self._on_thread_done,
        )

    def _on_error(self, msg: str):
        self.set_status(f"Error: {msg}")
        self.show_error(msg)
        if hasattr(self, "run_btn"):
            try:
                self.run_btn.setEnabled(True)
            except RuntimeError:
                pass  # button was deleted by a reset() while the thread was running

    def _on_thread_done(self):
        self.set_status("Done")
        if hasattr(self, "run_btn"):
            try:
                self.run_btn.setEnabled(True)
            except RuntimeError:
                pass  # button was deleted by a reset() while the thread was running


def add_designation_names_line(layout, simbad):
    """Add the rendered Bayer/Flamsteed names beneath a designations banner (AN3).

    *simbad* is a ``compute_simbad_lookup`` result. Adds nothing when the star
    carries neither key, which is the normal case — SIMBAD emits them for bright
    stars only. Mirrors ``add_gould_line`` deliberately: same placement, same
    no-op-when-absent contract, same "returns the QLabel or None".

    The banner directly above already shows the RAW ids ("*  10 CMi") because
    those are the identifiers; this line is the readable form ("10 Canis
    Minoris"). Rendering is never stored — see ``core.shared.format_star_designation``.

    On most bright stars this shows the **Flamsteed** name alone: the chosen
    Bayer id usually equals MAIN_ID, so D3's dedupe removes it from the banner
    while the key itself survives (PHASE_AN_PLAN.md §5). α Cen A/B are the
    exception and show both, via the superscript form (α¹ Centauri).
    """
    from core.shared import format_designation_names

    names = format_designation_names((simbad or {}).get("designations"))
    if not names:
        return None
    label = QLabel(" · ".join(f"<b>{k}:</b> {v}" for k, v in names))
    label.setWordWrap(True)
    label.setToolTip(
        "Rendered from the SIMBAD identifiers shown above. Constellation names "
        "are the Latin genitive form used in star designations."
    )
    layout.addWidget(label)
    return label


def add_gould_line(layout, simbad, inline_with=None):
    """Add the Gould designation beneath a designations banner (Phase AO3).

    *simbad* is a ``compute_simbad_lookup`` result (or any dict carrying its
    optional ``gould`` key). Adds nothing at all when the key is absent or None
    — which is the NORMAL case: Gould listed bright southern stars only, so most
    stars legitimately have no Gould designation (AO4a). Kept out of `desig_str`
    on purpose: that string is what SIMBAD returned, and SIMBAD has no Gould ids.

    *inline_with* is the QLabel returned by ``add_designation_names_line`` (or
    None). When given, the Gould designation is appended to that label as one
    more ` · `-separated segment — Bayer/Flamsteed/Gould all read as one line of
    historical names — and no second widget is added. When it is None (the star
    has no Bayer/Flamsteed id, or the caller doesn't render that line at all)
    Gould gets its own label, exactly as before.

    Returns the QLabel the designation ended up on, or None when nothing was added.
    """
    gould = (simbad or {}).get("gould")
    if not gould or not gould.get("display"):
        return None
    text = f"<b>Gould:</b> {gould['display']}"
    tip = (
        f"{gould.get('designation', '')} — {gould.get('source', '')}.\n"
        "Gould's 1875 constellation boundaries predate the IAU, so this may name "
        "a different constellation than the star's modern one."
    )
    if inline_with is not None:
        inline_with.setText(f"{inline_with.text()} · {text}")
        existing = inline_with.toolTip()
        inline_with.setToolTip(f"{existing}\n\n{tip}" if existing else tip)
        return inline_with
    label = QLabel(text)
    label.setWordWrap(True)
    label.setToolTip(tip)
    layout.addWidget(label)
    return label


class DiagramToggleMixin:
    """Adds full-screen Show Diagrams / Show Tables toggle to ResultPanel subclasses.

    Subclass contract (fulfilled in build_inputs / build_results_area):
        _form_widget       QWidget wrapping the input form (hidden in diagram mode)
        _tables_widget     QWidget wrapping data/table results (hidden in diagram mode)
        _show_diagrams_btn QPushButton inside _form_widget; initially invisible

    Call _setup_diagram_view() at the end of build_results_area() to create
    _viz_container and _viz_tabs_widget, both added to _layout.

    Typical _render() pattern:
        self._prepare_render()          # exit diagram mode, hide btn, clear viz tabs
        # ... populate _tables_widget / _result_area with data ...
        # ... add viz QWidgets to self._viz_tabs_widget ...
        self._finish_render()           # show btn if any viz tabs were added
    """

    def _setup_diagram_view(self):
        """Create the hidden viz container with Show Tables button + _viz_tabs_widget."""
        self._viz_container = QWidget()
        self._viz_container.setVisible(False)
        viz_layout = QVBoxLayout(self._viz_container)
        viz_layout.setContentsMargins(4, 4, 4, 4)

        row = QHBoxLayout()
        self._show_tables_btn = QPushButton("Show Tables")
        self._show_tables_btn.clicked.connect(self._exit_diagram_mode)
        row.addWidget(self._show_tables_btn)
        row.addStretch()
        viz_layout.addLayout(row)
        # The diagram header row (Show Tables + trailing stretch). Kept as a handle
        # so a panel can add its own diagram-wide controls beside Show Tables — e.g.
        # opts 18/19's "⟲ Reset Diagram" button (see diagram_tabs._add_reset_diagram_button).
        self._viz_header_row = row

        self._viz_tabs_widget = QTabWidget()
        self._viz_tabs_widget.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        viz_layout.addWidget(self._viz_tabs_widget, 1)

        self._layout.addWidget(self._viz_container, 1)

    def _clear_viz_tabs(self):
        """Remove and delete all tabs from _viz_tabs_widget."""
        while self._viz_tabs_widget.count():
            w = self._viz_tabs_widget.widget(0)
            self._viz_tabs_widget.removeTab(0)
            if w:
                w.deleteLater()

    def _prepare_render(self):
        """Call at the start of every _render(): reset diagram mode and clear viz tabs."""
        self._exit_diagram_mode()
        self._show_diagrams_btn.setVisible(False)
        self._clear_viz_tabs()
        # O18 find: every panel renders twice per Run and every error path returns
        # before the chart tabs (and so before _add_find_box) are built, so the
        # searchable set must be dropped here or it goes stale against the new
        # result. The box itself is HIDDEN rather than deleted — `_viz_container`
        # and `_find_widget` both outlive a render, so a result that builds charts
        # but no find box (an unreachable Jump Route after a reachable one) would
        # otherwise leave the previous run's box on screen, carrying its old query,
        # over an empty searchable set. `_add_find_box` shows it again.
        self._find_rows = []
        self._find_rows_live = False
        self._find_matches = []
        self._find_idx = 0
        w = getattr(self, "_find_widget", None)
        if w is not None:
            try:
                w.hide()
            except RuntimeError:
                pass          # freed by a reset(); _add_find_box rebuilds it

    def _finish_render(self):
        """Call at the end of _render(): show Show Diagrams btn if viz tabs exist."""
        if self._viz_tabs_widget.count() > 0:
            self._show_diagrams_btn.setVisible(True)

    def _enter_diagram_mode(self):
        self.window.nav_tree.hide()
        self._form_widget.hide()
        self._tables_widget.hide()
        self._viz_container.show()

    def _exit_diagram_mode(self):
        self.window.nav_tree.show()
        self._form_widget.show()
        self._tables_widget.show()
        self._viz_container.hide()

    def reset(self):
        self.window.nav_tree.show()
        super().reset()
