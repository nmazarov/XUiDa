"""
XUiDa64 Extreme Edition - Open Source Hardware Diagnostics & Benchmark Suite
Main Application Entry Point.
"""

import gui.icons as art
import sys
import os
import ctypes
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QIcon

# Ensure root directory is in sys.path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from gui.widgets.splash_screen import CyberSplashScreen
from core.i18n import I18N
from gui.styles import apply_dark_palette

def main():
    # Enable High DPI scaling
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    # Set Windows Taskbar App ID so icon groups properly
    try:
        app_id = "xuida.hardware.diagnostics.suite.1.0"
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:
        pass

    app = QApplication(sys.argv)
    apply_dark_palette(app)
    app.setApplicationName("XUiDa64 Extreme Edition")
    app.setApplicationVersion("1.1.0")
    app.setOrganizationName("XUiDa Community")

    # Set Application Icon
    app.setWindowIcon(art.icon("brand"))

    splash = CyberSplashScreen()
    splash.show()

    def progress(pct, ru, en):
        splash.set_progress(pct, ru if I18N.get_language() == "ru" else en)
        app.processEvents()

    progress(10, "Загрузка модулей диагностики", "Loading diagnostics")
    from gui.main_window import MainWindow
    progress(30, "Подготовка интерфейса", "Preparing workspace")
    window = MainWindow(progress)
    progress(100, "Готово", "Ready")
    window.show()
    splash.finish(window)

    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
