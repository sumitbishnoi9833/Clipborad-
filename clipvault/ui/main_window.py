"""
ui/main_window.py — Main ClipVault window.

Layout:
  ┌─────────────────────────────────────┐
  │  Header: logo + stats               │
  │  Search bar                         │
  │  Filter toolbar                     │
  │  Clip list (scrollable)             │
  │  Bottom: add-text input             │
  └─────────────────────────────────────┘
"""

from __future__ import annotations
import time
from datetime import datetime
from typing import Optional

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLineEdit, QPushButton, QLabel, QScrollArea,
    QFrame, QSizePolicy, QApplication, QMessageBox,
)
from PyQt6.QtCore import Qt, QTimer, pyqtSlot
from PyQt6.QtGui import QFont, QKeySequence, QShortcut

from core import database as db
from core.watcher import detect_type


# ── Palette / Stylesheet ───────────────────────────────────────────────────────

STYLE = """
QMainWindow, QWidget#root {
    background: #0f0f0f;
    color: #e8e6e1;
}
QWidget {
    color: #e8e6e1;
    font-family: "Courier New", monospace;
}
QScrollArea { border: none; background: transparent; }
QScrollBar:vertical {
    background: transparent; width: 5px; margin: 0;
}
QScrollBar::handle:vertical {
    background: #2a2a2a; border-radius: 2px; min-height: 24px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QLineEdit {
    background: #1e1e1e;
    border: 1px solid #2a2a2a;
    border-radius: 4px;
    padding: 7px 12px;
    color: #e8e6e1;
    font-family: "Courier New", monospace;
    font-size: 12px;
    selection-background-color: #d4a843;
    selection-color: #000;
}
QLineEdit:focus { border-color: #d4a843; }
QLineEdit[sensitive="true"] { border-color: rgba(224,82,82,0.6); }
QPushButton {
    background: transparent;
    border: 1px solid #2a2a2a;
    border-radius: 3px;
    color: #999;
    font-family: "Courier New", monospace;
    font-size: 11px;
    letter-spacing: 1px;
    padding: 5px 14px;
}
QPushButton:hover  { border-color: #444; color: #e8e6e1; }
QPushButton:pressed { background: #1e1e1e; }
QPushButton#addBtn {
    background: #d4a843; border-color: #d4a843;
    color: #000; font-weight: bold;
}
QPushButton#addBtn:hover { background: #b8922e; border-color: #b8922e; }
QPushButton#filterActive {
    background: #d4a843; border-color: #d4a843;
    color: #000; font-weight: bold;
}
QLabel { background: transparent; }
"""


# ── Helpers ────────────────────────────────────────────────────────────────────

def time_ago(ts: float) -> str:
    d = time.time() - ts
    if d < 60:      return "just now"
    if d < 3600:    return f"{int(d//60)}m ago"
    if d < 86400:   return f"{int(d//3600)}h ago"
    return f"{int(d//86400)}d ago"


TYPE_COLORS = {
    "sensitive": ("#e05252", "rgba(224,82,82,0.15)", "rgba(224,82,82,0.35)"),
    "url":       ("#5b8dd9", "rgba(91,141,217,0.15)", "rgba(91,141,217,0.35)"),
    "code":      ("#4caf7d", "rgba(76,175,125,0.15)", "rgba(76,175,125,0.35)"),
    "text":      ("#888", "transparent", "transparent"),
}


# ── Clip Row Widget ────────────────────────────────────────────────────────────

class ClipRow(QFrame):
    def __init__(self, clip: dict, main_win: "MainWindow", parent=None):
        super().__init__(parent)
        self.clip   = clip
        self.main_win = main_win
        self._build()

    def _build(self):
        clip = self.clip
        ctype = clip.get("type", "text")
        pinned = bool(clip.get("pinned"))

        accent, bg_light, border = TYPE_COLORS.get(ctype, TYPE_COLORS["text"])

        # Left border colour
        left_color = "#5b8dd9" if pinned else (accent if ctype == "sensitive" else "#2a2a2a")
        self.setStyleSheet(f"""
            QFrame {{
                background: #161616;
                border: none;
                border-left: 3px solid {left_color};
                border-bottom: 1px solid #1e1e1e;
            }}
            QFrame:hover {{ background: #1a1a1a; }}
        """)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 8, 10)
        layout.setSpacing(8)

        # Index label
        idx_lbl = QLabel(f"{clip['id']:03d}")
        idx_lbl.setFixedWidth(30)
        idx_lbl.setStyleSheet("color:#555; font-size:10px; font-weight:bold;")
        layout.addWidget(idx_lbl)

        # Body
        body = QVBoxLayout()
        body.setSpacing(4)

        # Text — mask sensitive
        display = clip["text"]
        if ctype == "sensitive":
            display = "•" * min(len(display), 40) + ("…" if len(display) > 40 else "")
        text_lbl = QLabel(display[:200])
        text_lbl.setWordWrap(True)
        text_lbl.setStyleSheet("font-size:13px; color:#e8e6e1; line-height:1.4;")
        body.addWidget(text_lbl)

        # Meta row
        meta_row = QHBoxLayout()
        meta_row.setSpacing(8)
        time_lbl = QLabel(time_ago(clip["accessed"]))
        time_lbl.setStyleSheet("font-size:10px; color:#555;")
        size_lbl = QLabel(f"{len(clip['text'])} CHARS")
        size_lbl.setStyleSheet("font-size:10px; color:#555;")
        meta_row.addWidget(time_lbl)
        meta_row.addWidget(size_lbl)

        if ctype != "text":
            tag = QLabel(ctype.upper())
            tag.setStyleSheet(
                f"font-size:10px; color:{accent}; padding:1px 7px;"
                f"background:{bg_light}; border:1px solid {border}; border-radius:2px;"
            )
            meta_row.addWidget(tag)
        meta_row.addStretch()
        body.addLayout(meta_row)
        layout.addLayout(body, stretch=1)

        # Action buttons
        btn_col = QVBoxLayout()
        btn_col.setSpacing(2)

        copy_btn = QPushButton("⎘")
        copy_btn.setFixedSize(28, 28)
        copy_btn.setToolTip("Copy")
        copy_btn.clicked.connect(self._copy)

        pin_btn = QPushButton("★" if pinned else "☆")
        pin_btn.setFixedSize(28, 28)
        pin_btn.setToolTip("Unpin" if pinned else "Pin")
        if pinned:
            pin_btn.setStyleSheet("color:#5b8dd9;")
        pin_btn.clicked.connect(self._toggle_pin)

        del_btn = QPushButton("✕")
        del_btn.setFixedSize(28, 28)
        del_btn.setToolTip("Delete")
        del_btn.setStyleSheet("QPushButton:hover{color:#e05252;border-color:rgba(224,82,82,0.4);}")
        del_btn.clicked.connect(self._delete)

        btn_col.addWidget(copy_btn)
        btn_col.addWidget(pin_btn)
        btn_col.addWidget(del_btn)
        layout.addLayout(btn_col)

    def mousePressEvent(self, event):
        self._copy()

    def _copy(self):
        QApplication.clipboard().setText(self.clip["text"])
        self.main_win.flash_status(f"Copied: {self.clip['text'][:40]}…")
        db.add_clip(self.clip["text"], self.clip.get("type", "text"))

    def _toggle_pin(self):
        db.toggle_pin(self.clip["id"])
        self.main_win.refresh()

    def _delete(self):
        db.delete_clip(self.clip["id"])
        self.main_win.refresh()


# ── Main Window ────────────────────────────────────────────────────────────────

class MainWindow(QMainWindow):
    def __init__(self, auto_clear: bool = False, parent=None):
        super().__init__(parent)
        self.auto_clear = auto_clear
        self._filter = "all"
        self._search = ""
        self.setWindowTitle("ClipVault")
        self.setMinimumSize(700, 560)
        self.setStyleSheet(STYLE)
        self._build_ui()
        self.refresh()
        # Refresh timer (updates "x min ago" labels)
        self._refresh_timer = QTimer(self)
        self._refresh_timer.timeout.connect(self.refresh)
        self._refresh_timer.start(60_000)
        # Keyboard shortcut: Escape closes window
        QShortcut(QKeySequence("Escape"), self, self.hide)

    # ── Build UI ───────────────────────────────────────────────────────────────

    def _build_ui(self):
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        vbox = QVBoxLayout(root)
        vbox.setContentsMargins(0, 0, 0, 0)
        vbox.setSpacing(0)

        vbox.addWidget(self._build_header())
        vbox.addWidget(self._build_search())
        vbox.addWidget(self._build_toolbar())
        vbox.addWidget(self._build_list_area(), stretch=1)
        vbox.addWidget(self._build_bottom())

    def _build_header(self) -> QWidget:
        w = QWidget()
        w.setStyleSheet("background:#0f0f0f; border-bottom:1px solid #1e1e1e;")
        h = QHBoxLayout(w)
        h.setContentsMargins(20, 14, 20, 12)

        icon = QLabel("⧉")
        icon.setStyleSheet(
            "background:#d4a843; color:#000; font-size:16px; font-weight:bold;"
            "padding:4px 8px; border-radius:4px;"
        )
        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        title = QLabel("CLIPVAULT")
        title.setStyleSheet("font-size:15px; font-weight:bold; letter-spacing:3px;")
        sub = QLabel("CLIPBOARD HISTORY MANAGER")
        sub.setStyleSheet("font-size:9px; color:#555; letter-spacing:2px;")
        title_col.addWidget(title)
        title_col.addWidget(sub)

        h.addWidget(icon)
        h.addSpacing(8)
        h.addLayout(title_col)
        h.addStretch()

        self._stat_total  = QLabel("0")
        self._stat_pinned = QLabel("0")
        for lbl, caption in [(self._stat_total, "ITEMS"), (self._stat_pinned, "PINNED")]:
            col = QVBoxLayout()
            col.setSpacing(0)
            lbl.setStyleSheet("font-size:20px; font-weight:bold; color:#d4a843;")
            cap = QLabel(caption)
            cap.setStyleSheet("font-size:9px; color:#555; letter-spacing:1px;")
            lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
            cap.setAlignment(Qt.AlignmentFlag.AlignRight)
            col.addWidget(lbl)
            col.addWidget(cap)
            h.addLayout(col)
            h.addSpacing(16)
        return w

    def _build_search(self) -> QWidget:
        w = QWidget()
        w.setStyleSheet("background:#0f0f0f; padding:0 20px 10px 20px;")
        h = QHBoxLayout(w)
        h.setContentsMargins(20, 0, 20, 10)
        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("🔍  SEARCH CLIPBOARD…")
        self._search_input.textChanged.connect(self._on_search)
        clear_btn = QPushButton("✕")
        clear_btn.setFixedSize(32, 32)
        clear_btn.setToolTip("Clear search")
        clear_btn.clicked.connect(lambda: self._search_input.clear())
        h.addWidget(self._search_input)
        h.addWidget(clear_btn)
        return w

    def _build_toolbar(self) -> QWidget:
        w = QWidget()
        w.setStyleSheet("background:#161616; border-bottom:1px solid #1e1e1e;")
        h = QHBoxLayout(w)
        h.setContentsMargins(20, 8, 20, 8)
        h.setSpacing(6)

        self._filter_btns: dict[str, QPushButton] = {}
        filters = [("all","ALL"), ("pinned","★ PINNED"), ("url","⇗ LINKS"),
                   ("code","</> CODE"), ("sensitive","⚿ SENSITIVE")]
        for key, label in filters:
            btn = QPushButton(label)
            btn.setCheckable(True)
            if key == "all":
                btn.setObjectName("filterActive")
                btn.setChecked(True)
            btn.clicked.connect(lambda _, k=key: self._set_filter(k))
            self._filter_btns[key] = btn
            h.addWidget(btn)

        h.addStretch()

        self._auto_clear_btn = QPushButton("AUTO-CLEAR OFF")
        self._auto_clear_btn.setCheckable(True)
        self._auto_clear_btn.setChecked(self.auto_clear)
        self._auto_clear_btn.setToolTip("Auto-clear sensitive items after 30s")
        self._auto_clear_btn.clicked.connect(self._toggle_auto_clear)
        h.addWidget(self._auto_clear_btn)

        clear_all = QPushButton("🗑 CLEAR ALL")
        clear_all.setToolTip("Delete all unpinned items")
        clear_all.clicked.connect(self._clear_all)
        h.addWidget(clear_all)
        return w

    def _build_list_area(self) -> QScrollArea:
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._list_container = QWidget()
        self._list_layout    = QVBoxLayout(self._list_container)
        self._list_layout.setContentsMargins(0, 0, 0, 0)
        self._list_layout.setSpacing(0)
        self._list_layout.addStretch()
        self._scroll.setWidget(self._list_container)
        return self._scroll

    def _build_bottom(self) -> QWidget:
        w = QWidget()
        w.setStyleSheet("background:#161616; border-top:1px solid #1e1e1e;")
        h = QHBoxLayout(w)
        h.setContentsMargins(20, 10, 20, 10)
        self._add_input = QLineEdit()
        self._add_input.setPlaceholderText("PASTE OR TYPE TEXT TO ADD…")
        self._add_input.textChanged.connect(self._on_add_input_changed)
        self._add_input.returnPressed.connect(self._add_item)
        add_btn = QPushButton("+ ADD")
        add_btn.setObjectName("addBtn")
        add_btn.clicked.connect(self._add_item)

        self._status_lbl = QLabel("")
        self._status_lbl.setStyleSheet("font-size:10px; color:#555;")
        self._status_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

        h.addWidget(self._add_input, stretch=1)
        h.addWidget(add_btn)
        return w

    # ── Slots ──────────────────────────────────────────────────────────────────

    @pyqtSlot(str, str)
    def on_new_clip(self, text: str, clip_type: str):
        """Called by TrayApp when watcher detects new clipboard content."""
        db.add_clip(text, clip_type)
        if self.auto_clear and clip_type == "sensitive":
            QTimer.singleShot(30_000, lambda: (db.delete_sensitive(), self.refresh()))
        self.refresh()

    def refresh(self):
        clips   = db.get_clips(
            filter_type=None if self._filter == "all" else self._filter,
            pinned_only=self._filter == "pinned",
            search=self._search,
        )
        counts = db.count_clips()
        self._stat_total.setText(str(counts["total"]))
        self._stat_pinned.setText(str(counts["pinned"]))
        self._rebuild_list(clips)

    def flash_status(self, msg: str):
        self._status_lbl.setText(msg)
        QTimer.singleShot(2000, lambda: self._status_lbl.setText(""))

    # ── Private helpers ────────────────────────────────────────────────────────

    def _rebuild_list(self, clips: list):
        # Remove old widgets
        while self._list_layout.count() > 1:
            item = self._list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not clips:
            empty = QLabel("NO ITEMS FOUND")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setStyleSheet("color:#444; font-size:12px; letter-spacing:2px; padding:60px;")
            self._list_layout.insertWidget(0, empty)
            return

        # Section headers
        pinned   = [c for c in clips if c["pinned"]]
        unpinned = [c for c in clips if not c["pinned"]]

        idx = 0
        if pinned and self._filter != "pinned":
            self._list_layout.insertWidget(idx, self._section_label("PINNED"))
            idx += 1
        for c in pinned:
            self._list_layout.insertWidget(idx, ClipRow(c, self))
            idx += 1
        if unpinned and pinned and self._filter != "pinned":
            self._list_layout.insertWidget(idx, self._section_label("RECENT"))
            idx += 1
        for c in unpinned:
            self._list_layout.insertWidget(idx, ClipRow(c, self))
            idx += 1

    def _section_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet(
            "color:#444; font-size:10px; letter-spacing:2px;"
            "padding:8px 20px 4px; background:#0f0f0f;"
        )
        return lbl

    def _on_search(self, text: str):
        self._search = text
        self.refresh()

    def _set_filter(self, key: str):
        self._filter = key
        for k, btn in self._filter_btns.items():
            active = k == key
            btn.setObjectName("filterActive" if active else "")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self.refresh()

    def _add_item(self):
        text = self._add_input.text().strip()
        if not text:
            return
        ctype = detect_type(text)
        db.add_clip(text, ctype)
        self._add_input.clear()
        self.refresh()
        self.flash_status(f"Added ({ctype})")

    def _on_add_input_changed(self, text: str):
        is_sensitive = detect_type(text) == "sensitive"
        self._add_input.setProperty("sensitive", "true" if is_sensitive else "false")
        self._add_input.style().unpolish(self._add_input)
        self._add_input.style().polish(self._add_input)

    def _toggle_auto_clear(self, checked: bool):
        self.auto_clear = checked
        self._auto_clear_btn.setText(f"AUTO-CLEAR {'ON' if checked else 'OFF'}")

    def _clear_all(self):
        reply = QMessageBox.question(
            self, "Clear All",
            "Delete all unpinned clipboard items?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            db.delete_all(keep_pinned=True)
            self.refresh()

    def closeEvent(self, event):
        event.ignore()
        self.hide()
