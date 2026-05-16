"""
core/watcher.py — Polls the system clipboard every 500 ms.
Emits a Qt signal when new text is detected.
"""

import re
from PyQt6.QtCore import QObject, QTimer, pyqtSignal
from PyQt6.QtWidgets import QApplication


# ── Type detection ─────────────────────────────────────────────────────────────

SENSITIVE_PATTERNS = re.compile(
    r"(password|passwd|secret|token|api[_\-]?key|sk-|bearer|auth|credential"
    r"|private[_\-]?key|access[_\-]?key|client[_\-]?secret)",
    re.IGNORECASE,
)
LONG_HASH = re.compile(r"[A-Za-z0-9+/=_\-]{32,}")
URL_PATTERN = re.compile(r"^https?://", re.IGNORECASE)
CODE_PATTERN = re.compile(
    r"^\s*(const |let |var |function |import |export |def |class |if \(|for \(|#include|<!DOCTYPE)",
    re.MULTILINE,
)


def detect_type(text: str) -> str:
    stripped = text.strip()
    if URL_PATTERN.match(stripped):
        return "url"
    if SENSITIVE_PATTERNS.search(text) or LONG_HASH.search(stripped.replace(" ", "")):
        return "sensitive"
    if CODE_PATTERN.search(text):
        return "code"
    return "text"


# ── Watcher ────────────────────────────────────────────────────────────────────

class ClipboardWatcher(QObject):
    """Emits `new_clip(text, type)` whenever clipboard content changes."""

    new_clip = pyqtSignal(str, str)   # (text, clip_type)

    POLL_MS = 500

    def __init__(self, parent=None):
        super().__init__(parent)
        self._last: str = ""
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._poll)

    def start(self):
        self._timer.start(self.POLL_MS)

    def stop(self):
        self._timer.stop()

    def _poll(self):
        clipboard = QApplication.clipboard()
        text = clipboard.text().strip()
        if text and text != self._last:
            self._last = text
            clip_type = detect_type(text)
            self.new_clip.emit(text, clip_type)
