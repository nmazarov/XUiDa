"""Shared SVG artwork for application chrome and content."""
from functools import lru_cache
from pathlib import Path
from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QIcon, QPainter, QPixmap
from PyQt5.QtSvg import QSvgRenderer
from PyQt5.QtWidgets import QLabel

ROOT = Path(__file__).resolve().parents[1] / "assets" / "icons"
MINT = "#54e6bd"
INK = "#c2d2e3"


@lru_cache(maxsize=256)
def pix(name, size=18, color=MINT):
    data = (ROOT / (name + ".svg")).read_bytes()
    if name != "brand":
        data = data.replace(b"#54e6bd", color.encode("ascii"))
    renderer = QSvgRenderer(data)
    if not renderer.isValid():
        raise ValueError(name)
    result = QPixmap(size*2, size*2)
    result.fill(Qt.transparent)
    painter = QPainter(result)
    renderer.render(painter)
    painter.end()
    result.setDevicePixelRatio(2)
    return result


@lru_cache(maxsize=128)
def icon(name, color=INK):
    result = QIcon()
    for size in (16, 24, 32, 64) if name == "brand" else (16, 24):
        result.addPixmap(pix(name, size, color))
        result.addPixmap(pix(name, size, MINT), QIcon.Active)
    return result


def glyph(name, size=16, color=MINT):
    label = QLabel()
    label.setFixedSize(size, size)
    label.setStyleSheet("background:transparent;border:none;padding:0")
    label.setPixmap(pix(name, size, color))
    return label


def decorate(button, name, size=16):
    button.setIcon(icon(name, "#edf6fc"))
    button.setIconSize(QSize(size, size))
    if not button.text() and name in ("close", "theme", "game", "target"):
        button.setAccessibleName(name)
        button.setStyleSheet(button.styleSheet()+" QPushButton {padding:0;}")
