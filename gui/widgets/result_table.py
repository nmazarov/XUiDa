"""Read-only diagnostic tables with plain-text clipboard support."""
from PyQt5.QtCore import QEvent, Qt
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import QApplication, QCheckBox, QMenu, QTableWidget, QToolTip

from core.i18n import _t
from gui.icons import icon


class ResultTable(QTableWidget):
    def __init__(self, *args):
        super().__init__(*args)
        self.setEditTriggers(self.NoEditTriggers)
        self.setWordWrap(False)

    def cell_text(self, row, column):
        cell = self.cellWidget(row, column)
        if cell is not None:
            checkbox = cell.findChild(QCheckBox)
            if checkbox is not None:
                return checkbox.text()
        item = self.item(row, column)
        return item.text() if item is not None else ""

    def keyPressEvent(self, event):
        if not event.matches(QKeySequence.Copy):
            return super().keyPressEvent(event)
        event.accept()
        cells = {(i.row(), i.column()) for i in self.selectedIndexes()
                 if not self.isRowHidden(i.row()) and not self.isColumnHidden(i.column())}
        if not cells:
            return
        rows = sorted({r for r, _ in cells})
        cols = sorted({c for _, c in cells})
        lines = ["\t".join(self.cell_text(r, c) if (r, c) in cells else ""
                           for c in cols) for r in rows]
        QApplication.clipboard().setText("\n".join(lines))

    def viewportEvent(self, event):
        if event.type() == QEvent.ToolTip:
            index = self.indexAt(event.pos())
            if index.isValid() and not index.data(Qt.ToolTipRole):
                text = self.cell_text(index.row(), index.column())
                if text:
                    from html import escape
                    QToolTip.showText(event.globalPos(), "<qt>" + escape(text).replace("\n", "<br>") + "</qt>",
                                      self.viewport(), self.visualRect(index))
                    return True
        return super().viewportEvent(event)

    def contextMenuEvent(self, event):
        index = self.indexAt(event.pos())
        if not index.isValid():
            return
        row = index.row()
        value = self.cell_text(row, index.column())
        line = "\t".join(self.cell_text(row, c) for c in range(self.columnCount())
                         if not self.isColumnHidden(c))
        menu = QMenu(self)
        single = menu.addAction(icon("copy"), _t("copy_value"))
        whole = menu.addAction(icon("copy"), _t("copy_row"))
        action = menu.exec_(event.globalPos())
        if action in (single, whole):
            QApplication.clipboard().setText(value if action == single else line)
        menu.deleteLater()
