"""
ui/tray.py — System tray icon and application lifecycle.
"""

from PyQt6.QtWidgets import QSystemTrayIcon, QMenu, QApplication
from PyQt6.QtGui import QIcon, QPixmap, QPainter, QColor, QFont, QAction
from PyQt6.QtCore import Qt

from core import database as db
from core.watcher import ClipboardWatcher
from ui.main_window import MainWindow


def _make_tray_icon() -> QIcon:
    """Draw a simple ⧉ icon as the tray icon (no image file needed)."""
    px = QPixmap(32, 32)
    px.fill(Qt.GlobalColor.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor("#d4a843"))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(0, 0, 32, 32, 5, 5)
    p.setPen(QColor("#000"))
    font = QFont("Courier New", 14, QFont.Weight.Bold)
    p.setFont(font)
    p.drawText(px.rect(), Qt.AlignmentFlag.AlignCenter, "⧉")
    p.end()
    return QIcon(px)


class TrayApp(QSystemTrayIcon):
    def __init__(self, app: QApplication):
        super().__init__(_make_tray_icon(), app)
        self.setToolTip("ClipVault — Clipboard History")

        db.init_db()

        self._win = MainWindow()
        self._watcher = ClipboardWatcher()
        self._watcher.new_clip.connect(self._win.on_new_clip)
        self._watcher.start()

        self._build_menu()
        self.activated.connect(self._on_activated)

    def _build_menu(self):
        menu = QMenu()

        open_act = QAction("Open ClipVault", self)
        open_act.triggered.connect(self._show_window)
        menu.addAction(open_act)

        menu.addSeparator()

        clear_sens = QAction("Clear Sensitive Items", self)
        clear_sens.triggered.connect(self._clear_sensitive)
        menu.addAction(clear_sens)

        clear_all = QAction("Clear All (keep pinned)", self)
        clear_all.triggered.connect(lambda: (db.delete_all(keep_pinned=True), self._win.refresh()))
        menu.addAction(clear_all)

        menu.addSeparator()

        quit_act = QAction("Quit ClipVault", self)
        quit_act.triggered.connect(QApplication.quit)
        menu.addAction(quit_act)

        self.setContextMenu(menu)

    def _on_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._show_window()

    def _show_window(self):
        self._win.show()
        self._win.raise_()
        self._win.activateWindow()
        self._win.refresh()

    def _clear_sensitive(self):
        db.delete_sensitive()
        self._win.refresh()
        self.showMessage("ClipVault", "Sensitive items cleared.", QSystemTrayIcon.MessageIcon.Information, 2000)
