#!/usr/bin/env python3
"""
ClipVault - Clipboard History Manager
Entry point: launches the system tray app.
"""

import sys
import signal
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt
from ui.tray import TrayApp


def main():
    # Allow Ctrl+C in terminal to quit
    signal.signal(signal.SIGINT, signal.SIG_DFL)

    app = QApplication(sys.argv)
    app.setApplicationName("ClipVault")
    app.setApplicationVersion("1.0.0")
    app.setQuitOnLastWindowClosed(False)          # keep alive in tray

    tray = TrayApp(app)
    tray.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
