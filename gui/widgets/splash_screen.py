"""Compact Obsidian startup panel."""
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QSplashScreen, QFrame, QVBoxLayout, QHBoxLayout, QLabel, QProgressBar

from gui.icons import glyph, pix
from core.i18n import I18N


class CyberSplashScreen(QSplashScreen):
    def __init__(self):
        canvas = QPixmap(540, 270)
        canvas.fill(Qt.transparent)
        super().__init__(canvas, Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        panel = QFrame(self)
        panel.setObjectName("startup")
        panel.setGeometry(self.rect())
        panel.setStyleSheet("""
            #startup {background:#0b1017;border-radius:18px;border:1px solid #344655;}
            QLabel {color:#eef5fc;background:transparent;border:none;font:14px 'Segoe UI';}
            QProgressBar {background:#22313e;border:0;border-radius:3px;}
            QProgressBar::chunk {background:qlineargradient(x1:0,y1:0,x2:1,y2:0,
                stop:0 #239e93,stop:1 #62efc4);border-radius:3px;}
        """)
        root = QVBoxLayout(panel)
        root.setContentsMargins(32, 28, 32, 26)
        head = QHBoxLayout()
        head.addWidget(glyph("brand", 58))
        brand = QLabel("XUiDa64")
        brand.setStyleSheet("font-size:32px;font-weight:700")
        head.addWidget(brand)
        head.addStretch()
        tag = QLabel("OBSIDIAN")
        tag.setStyleSheet("color:#54e6bd;font-size:11px;letter-spacing:2px;font-weight:600")
        head.addWidget(tag)
        root.addLayout(head)
        ru = I18N.get_language() == "ru"
        subtitle = QLabel("Диагностика и мониторинг компьютера" if ru else "Hardware diagnostics and monitoring")
        subtitle.setStyleSheet("color:#a2b5c9")
        root.addWidget(subtitle)
        root.addStretch()
        line = QHBoxLayout()
        self.symbol = glyph("activity", 18)
        line.addWidget(self.symbol)
        self.status_lbl = QLabel()
        line.addWidget(self.status_lbl, 1)
        self.pct_lbl = QLabel()
        self.pct_lbl.setStyleSheet("font-weight:600;color:#54e6bd")
        line.addWidget(self.pct_lbl)
        root.addLayout(line)
        self.progress_bar = QProgressBar()
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(6)
        root.addWidget(self.progress_bar)
        self.set_progress(0, "Запуск" if ru else "Starting")

    def set_progress(self, pct, status_text):
        name = "cpu" if pct < 40 else "board" if pct < 75 else "home" if pct < 100 else "check"
        self.symbol.setPixmap(pix(name, 18))
        self.progress_bar.setValue(pct)
        self.pct_lbl.setText(f"{pct}%")
        self.status_lbl.setText(status_text)
        self.repaint()
