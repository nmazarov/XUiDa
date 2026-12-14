"""Run with python -m unittest discover -s tests."""
import os
import unittest

os.environ["XUIDA_DEMO_MODE"] = "1"
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PyQt5.QtCore import Qt, QPoint
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QButtonGroup
from gui.main_window import MainWindow


class OverviewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.window = MainWindow()
        cls.window.show()
        cls.window.status_timer.stop()
        cls.app.processEvents()

    def setUp(self):
        self.window.home()
        self.d = self.window.dashboard

    def test_missing_sensors(self):
        self.d.sample(20, 33, None, {})
        self.assertEqual(self.d.metrics[0][0].text(), "—")
        self.assertEqual(self.d.metrics[1][0].text(), "—")
        self.assertIsNone(self.d.samples[-1][2])
        self.d.sample(20, 33, 40, {"Usage": [{"Category": "GPU", "Value": 0}]})
        self.assertEqual(self.d.samples[-1][2], 0)

    def test_spans(self):
        for span in (300, 3600, 60):
            self.d.findChild(QButtonGroup).button(span).click()
            self.assertEqual(self.d.plot.span, span)

    def test_navigation(self):
        w = self.window
        w.search.setText("Sensors")
        QTest.keyClick(w.search, Qt.Key_Return)
        self.assertIs(w.stack.currentWidget(), w.sensor_view)
        w.home_btn.click()
        self.assertIs(w.stack.currentWidget(), self.d)
        self.assertFalse(self.d.tower.pix.isNull())
        for key, x, y in self.d.tower.zones:
            r = self.d.tower.square()
            pos = QPoint(round(r.x()+r.width()*x), round(r.y()+r.height()*y))
            QTest.mouseClick(self.d.tower, Qt.LeftButton, pos=pos)
            self.assertEqual(w.tree.currentItem().data(0, Qt.UserRole), key)
            w.home()

    def test_layout(self):
        for size in [(960, 620), (1200, 800)]:
            self.window.resize(*size)
            self.app.processEvents()
            self.assertEqual(self.window.size().width(), size[0])
            self.assertGreater(self.d.plot.height(), 90)
            self.assertFalse(self.window.grab().isNull())

    def test_svg_artwork(self):
        from gui import icons
        from PyQt5.QtWidgets import QPushButton
        for path in icons.ROOT.glob("*.svg"):
            with self.subTest(asset=path.name):
                self.assertFalse(icons.pix(path.stem).isNull())
        for item, *_ in self.window.tree.item_registry:
            self.assertFalse(item.icon(0).isNull(), item.text(0))
        for button in self.window.findChildren(QPushButton):
            if not button.text():
                self.assertFalse(button.icon().isNull(), button.objectName())
        for action in self.window.toolbar.actions():
            if not action.isSeparator():
                self.assertFalse(action.icon().isNull(), action.text())

    def test_splash(self):
        from gui.widgets.splash_screen import CyberSplashScreen
        panel = CyberSplashScreen()
        for stage in (10, 30, 45, 85, 100):
            panel.set_progress(stage, "Loading")
            self.assertEqual(panel.progress_bar.value(), stage)
            self.assertFalse(panel.symbol.pixmap().isNull())
            self.assertFalse(panel.grab().isNull())

    def test_missing_gpu_fan(self):
        from unittest.mock import patch
        view = self.window.sensor_view
        with patch("gui.views.sensor_view.Sensors.get_all_sensors",
                   return_value={"Fans": [{"Category": "CPU", "Value": 1200}]}):
            view.update_sensors()
            self.assertFalse(view.card_gpu_fan.gauge.available)
        view.update_sensors()
        self.assertTrue(view.card_gpu_fan.gauge.available)

    def test_tower_readings(self):
        tower = self.d.tower
        def update(fans):
            self.d.sample(20, 33, 42, {"Fans": fans})
        gpu = dict(Category="GPU", Unit="%", Value=28)
        case = dict(Category="Chassis", Unit="RPM", Value=0, Sensor="Front")
        update([gpu])
        self.assertIsNone(tower.rpm)
        self.assertIn("GPU 28%", tower.details["Sensors"][1])
        update([case])
        self.assertEqual(tower.motion.state(), tower.motion.Stopped)
        update([dict(case, Value=900)])
        slow = tower.motion.duration()
        update([dict(case, Value=1700)])
        self.assertLess(tower.motion.duration(), slow)
        update([])
        self.assertIsNone(tower.history["Sensors"][-1][1])
        self.assertEqual(len(tower.history["Sensors"]), 1)

    def test_tower_hover(self):
        from PyQt5.QtCore import QEvent, QPointF
        from PyQt5.QtGui import QMouseEvent
        self.d.sample(32, 45, 50, {})
        tower = self.d.tower
        for key, x, y in tower.zones:
            r = tower.square()
            point = r.topLeft() + QPointF(x,y)*r.width()
            tower.mouseMoveEvent(QMouseEvent(QEvent.MouseMove,point,Qt.NoButton,Qt.NoButton,Qt.NoModifier))
            self.assertEqual(tower.hover, key)
            self.assertTrue(tower.popup.isVisible())
            self.assertTrue(tower.rect().contains(tower.popup.geometry()))
        tower.leaveEvent(None)
        self.assertFalse(tower.popup.isVisible())

    def test_disk_readonly_and_copy(self):
        from PyQt5.QtWidgets import QLineEdit
        w = self.window
        w._select_tree_item("Physical Drives")
        QTest.qWait(240)
        table = w.table_view.table
        self.assertIs(w.stack.currentWidget(), w.table_view)
        self.assertGreater(table.rowCount(), 0)
        index = table.model().index(0, 1)
        original = index.data()
        self.assertTrue(original)
        pos = table.visualRect(index).center()
        QTest.mouseClick(table.viewport(), Qt.LeftButton, pos=pos)
        QTest.mouseDClick(table.viewport(), Qt.LeftButton, pos=pos)
        QTest.keyClick(table, Qt.Key_F2)
        QTest.keyClicks(table, "replace")
        QTest.keyClick(table, Qt.Key_V, Qt.ControlModifier)
        self.assertFalse(table.findChildren(QLineEdit))
        self.assertEqual(index.data(), original)
        QTest.mouseClick(table.viewport(), Qt.LeftButton, pos=pos)
        QTest.keyClick(table, Qt.Key_C, Qt.ControlModifier)
        self.assertEqual(self.app.clipboard().text(), original)
        table.selectRow(0)
        QTest.keyClick(table, Qt.Key_C, Qt.ControlModifier)
        self.assertEqual(self.app.clipboard().text(), "\t".join(
            table.item(0,c).text() for c in range(table.columnCount())))
        self.assertFalse(w.table_view.search_input.isReadOnly())

    def test_readonly_views(self):
        from PyQt5.QtWidgets import QTableWidget
        from gui.dialogs.disk_bench_dialog import DiskBenchDialog
        from gui.dialogs.gpu_bench_dialog import GPUBenchDialog
        from gui.dialogs.share_dialog import ShareConfigDialog
        tables = self.window.findChildren(QTableWidget)
        self.assertGreaterEqual(len(tables), 5)
        for dialog in (DiskBenchDialog, GPUBenchDialog):
            tables.append(dialog(self.window).table)
        for table in tables:
            self.assertEqual(table.editTriggers(), QTableWidget.NoEditTriggers)
        share = ShareConfigDialog(self.window)
        self.assertTrue(share.md_text.isReadOnly())
        self.assertTrue(share.bb_text.isReadOnly())

