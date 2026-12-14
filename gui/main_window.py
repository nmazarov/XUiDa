"""
XUiDa64 - Main Application Window
Recreates iconic AIDA64 interface with responsive category switching, live telemetry, and instant multi-language translation.
"""

import gui.icons as art
import os
import webbrowser
import time
import psutil
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QSplitter,
    QStackedWidget, QMenuBar, QMenu, QAction, QToolBar, QStatusBar,
    QLabel, QProgressBar, QMessageBox, QActionGroup, QFrame, QSystemTrayIcon
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QIcon, QFont, QPixmap, QColor

from core.i18n import I18N, _t
from gui.styles import DARK_THEME, CLASSIC_THEME
from gui.views.dashboard import Dashboard
from PyQt5.QtWidgets import QLineEdit, QShortcut, QPushButton
from gui.tree_nav import NavigationTree
from gui.views.summary_view import SummaryView
from gui.views.table_view import PropertyTableView
from gui.views.sensor_view import SensorView
from gui.views.process_view import ProcessView
from gui.views.benchmark_view import BenchmarkView
from gui.views.cleaner_view import CleanerView
from gui.dialogs.cpuid_dialog import CPUIDDialog
from gui.dialogs.stress_dialog import StressTestDialog
from gui.dialogs.sensor_panel import DesktopSensorPanel
from gui.dialogs.report_dialog import ReportWizardDialog
from gui.dialogs.about_dialog import AboutDialog
from gui.dialogs.disk_bench_dialog import DiskBenchDialog
from gui.dialogs.gpu_bench_dialog import GPUBenchDialog
from gui.dialogs.monitor_diag_dialog import MonitorDiagDialog
from gui.dialogs.share_dialog import ShareConfigDialog
from gui.widgets.animated_widgets import AnimatedStackedWidget, LivePulseDot, SparklineWidget, DockPill

from core.system_info import SystemInfo
from core.cpu_info import CPUInfo
from core.cpuid import CPUID
from core.memory_info import MemoryInfo
from core.battery_info import BatteryInfo
from core.gpu_info import GPUInfo
from core.storage_info import StorageInfo
from core.network_info import NetworkInfo
from core.devices_info import DevicesInfo
from core.software_info import SoftwareInfo
from core.sensors import Sensors

class MainWindow(QMainWindow):
    def __init__(self, progress=None):
        super().__init__()
        self.setWindowTitle(_t("app_title"))
        self.resize(1200, 800)
        self.setMinimumSize(960, 620)

        # Set Application Icon
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.setWindowIcon(art.icon("brand"))

        self.dark_mode = True
        self.setStyleSheet(DARK_THEME)

        self.sensor_panel = None
        self.last_thermal_alert = 0

        # Build UI Elements
        self._init_menu_and_toolbar()
        self.toolbar.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.toolbar.hide()
        if progress:
            progress(45, "Сведения об оборудовании", "Hardware information")
        self._init_central_ui()
        if progress:
            progress(85, "Подключение телеметрии", "Initializing telemetry")
        self._init_status_bar()
        self._init_system_tray()

        # Connect Navigation
        self.tree.currentItemChanged.connect(self.on_nav_selected)

        # Telemetry Timer for Status Bar
        self.status_timer = QTimer(self)
        self.status_timer.timeout.connect(self._update_status_bar)
        self.status_timer.start(1500)
        QTimer.singleShot(0, self._update_status_bar)

        I18N.register_listener(self.on_language_changed)

    def _init_menu_and_toolbar(self):
        # 1. Menu Bar
        self.menu_bar = self.menuBar()

        # File Menu
        self.file_menu = self.menu_bar.addMenu(_t("menu_file"))
        self.act_report = self.file_menu.addAction(art.icon("report"), _t("act_report"))
        self.act_report.setShortcut("Ctrl+R")
        self.act_report.triggered.connect(self.open_report_wizard)

        self.act_refresh = self.file_menu.addAction(art.icon("refresh"), _t("act_refresh"))
        self.act_refresh.setShortcut("F5")
        self.act_refresh.triggered.connect(self.refresh_current_view)

        self.file_menu.addSeparator()
        self.act_exit = self.file_menu.addAction(art.icon("exit"), _t("act_exit"))
        self.act_exit.setShortcut("Alt+F4")
        self.act_exit.triggered.connect(self.close)

        # View Menu
        self.view_menu = self.menu_bar.addMenu(_t("menu_view"))
        self.act_osd = self.view_menu.addAction(art.icon("screen"), _t("act_osd"))
        self.act_osd.setShortcut("F9")
        self.act_osd.triggered.connect(self.toggle_sensor_panel)

        self.act_osd_gaming = self.view_menu.addAction(art.icon("game"), "Режим игры (клик сквозь OSD)")
        self.act_osd_gaming.setCheckable(True)
        self.act_osd_gaming.triggered.connect(self.toggle_osd_gaming_mode)

        self.act_theme = self.view_menu.addAction(art.icon("theme"), _t("act_theme"))
        self.act_theme.triggered.connect(self.toggle_theme)

        # Tools Menu
        self.tools_menu = self.menu_bar.addMenu(_t("menu_tools"))
        self.act_cpuid = self.tools_menu.addAction(art.icon("cpu"), _t("act_cpuid"))
        self.act_cpuid.setShortcut("Ctrl+D")
        self.act_cpuid.triggered.connect(self.open_cpuid)

        self.act_stress = self.tools_menu.addAction(art.icon("stress"), _t("act_stress"))
        self.act_stress.setShortcut("Ctrl+T")
        self.act_stress.triggered.connect(self.open_stress_test)

        self.act_bench = self.tools_menu.addAction(art.icon("benchmark"), _t("act_bench"))
        self.act_bench.triggered.connect(lambda: self._select_tree_item("Memory Read"))

        self.tools_menu.addSeparator()

        self.act_disk_bench = self.tools_menu.addAction(art.icon("disk"), _t("act_disk_bench"))
        self.act_disk_bench.triggered.connect(self.open_disk_bench)

        self.act_gpu_bench = self.tools_menu.addAction(art.icon("gpu"), _t("act_gpu_bench"))
        self.act_gpu_bench.triggered.connect(self.open_gpu_bench)

        self.act_monitor_diag = self.tools_menu.addAction(art.icon("screen"), _t("act_monitor_diag"))
        self.act_monitor_diag.setShortcut("F11")
        self.act_monitor_diag.triggered.connect(self.open_monitor_diag)

        self.tools_menu.addSeparator()

        self.act_cleaner = self.tools_menu.addAction(art.icon("clean"), _t("act_cleaner"))
        self.act_cleaner.setShortcut("Ctrl+Shift+C")
        self.act_cleaner.triggered.connect(lambda: self._select_tree_item("System Cleaner"))

        self.act_share = self.tools_menu.addAction(art.icon("share"), _t("act_share"))
        self.act_share.setShortcut("Ctrl+S")
        self.act_share.triggered.connect(self.open_share_dialog)

        # Language Menu
        self.lang_menu = self.menu_bar.addMenu(_t("menu_language"))
        self.lang_group = QActionGroup(self)
        self.lang_group.setExclusive(True)

        languages = [
            ("Русский", "ru"),
            ("English", "en"),
            ("Deutsch", "de"),
            ("简体中文", "zh")
        ]

        curr_lang = I18N.get_language()
        for label, code in languages:
            act = self.lang_menu.addAction(art.icon("language"), label)
            act.setCheckable(True)
            if code == curr_lang:
                act.setChecked(True)
            act.triggered.connect(lambda checked, c=code: I18N.set_language(c))
            self.lang_group.addAction(act)

        # Help Menu
        self.help_menu = self.menu_bar.addMenu(_t("menu_help"))
        self.act_git = self.help_menu.addAction(art.icon("code"), _t("act_github"))
        self.act_git.triggered.connect(lambda: webbrowser.open("https://github.com"))

        self.act_about = self.help_menu.addAction(art.icon("info"), _t("act_about"))
        self.act_about.triggered.connect(self.open_about)

        # 2. Main ToolBar
        self.toolbar = QToolBar("Main Controls")
        self.toolbar.toggleViewAction().setIcon(art.icon("layers"))
        self.view_menu.addAction(self.toolbar.toggleViewAction())
        self.toolbar.setMovable(False)
        self.addToolBar(self.toolbar)

        self.btn_rep = self.toolbar.addAction(art.icon("report"), _t("tb_report"))
        self.btn_rep.triggered.connect(self.open_report_wizard)

        self.btn_cpuid = self.toolbar.addAction(art.icon("cpu"), _t("tb_cpuid"))
        self.btn_cpuid.triggered.connect(self.open_cpuid)

        self.btn_stress = self.toolbar.addAction(art.icon("stress"), _t("tb_stress"))
        self.btn_stress.triggered.connect(self.open_stress_test)

        self.btn_bench = self.toolbar.addAction(art.icon("benchmark"), _t("tb_benchmarks"))
        self.btn_bench.triggered.connect(lambda: self._select_tree_item("Memory Read"))

        self.btn_disk = self.toolbar.addAction(art.icon("disk"), _t("tb_disk_bench"))
        self.btn_disk.triggered.connect(self.open_disk_bench)

        self.btn_gpu = self.toolbar.addAction(art.icon("gpu"), _t("tb_gpu_bench"))
        self.btn_gpu.triggered.connect(self.open_gpu_bench)

        self.btn_mon = self.toolbar.addAction(art.icon("screen"), _t("tb_monitor"))
        self.btn_mon.triggered.connect(self.open_monitor_diag)

        self.btn_cleaner = self.toolbar.addAction(art.icon("clean"), _t("tb_cleaner"))
        self.btn_cleaner.triggered.connect(lambda: self._select_tree_item("System Cleaner"))

        self.btn_osd = self.toolbar.addAction(art.icon("screen"), _t("tb_sensor_osd"))
        self.btn_osd.triggered.connect(self.toggle_sensor_panel)

        self.btn_share = self.toolbar.addAction(art.icon("share"), _t("tb_share"))
        self.btn_share.triggered.connect(self.open_share_dialog)

        self.toolbar.addSeparator()

        self.btn_ref = self.toolbar.addAction(art.icon("refresh"), _t("tb_refresh"))
        self.btn_ref.triggered.connect(self.refresh_current_view)

        self.btn_theme = self.toolbar.addAction(art.icon("theme"), _t("tb_theme"))
        self.btn_theme.triggered.connect(self.toggle_theme)

    def _init_central_ui(self):
        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(2)

        # Left: Sidebar container with logo and navigation tree
        sidebar = QWidget()
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(4, 4, 4, 4)
        sidebar_layout.setSpacing(6)

        # Brand Logo Header
        logo = QHBoxLayout()
        logo.addWidget(art.glyph("brand", 36))
        brand = QLabel("XUiDa64")
        brand.setStyleSheet("font-size:23px;font-weight:700;padding:8px;")
        logo.addWidget(brand,1)
        sidebar_layout.addLayout(logo)
        self.search = QLineEdit()
        self.search.addAction(art.icon("search"), QLineEdit.LeadingPosition)
        clear = self.search.addAction(art.icon("close"), QLineEdit.TrailingPosition)
        clear.triggered.connect(self.search.clear)
        clear.setVisible(False)
        self.search.textChanged.connect(lambda text: clear.setVisible(bool(text)))
        self.search.textChanged.connect(self.filter_tree)
        self.search.returnPressed.connect(self.open_match)
        QShortcut("Ctrl+K", self, activated=self.search.setFocus)
        sidebar_layout.addWidget(self.search)
        self.home_btn = QPushButton()
        art.decorate(self.home_btn, "home", 16)
        self.home_btn.toggled.connect(lambda active: self.home_btn.setIcon(art.icon('home', '#0c3931' if active else art.MINT)))
        self.home_btn.setCheckable(True)
        self.home_btn.setStyleSheet("QPushButton {background:#16222e;color:#b6cadd;text-align:left;padding:9px;border-radius:7px;} QPushButton:checked {background:#54e6bd;color:#081d19;font-weight:600;}")
        self.home_btn.clicked.connect(self.home)
        sidebar_layout.addWidget(self.home_btn)
        self.sidebar_language(I18N.get_language())

        # Navigation Tree (collapsible accordion)
        self.tree = NavigationTree()
        sidebar_layout.addWidget(self.tree)

        sidebar.setMinimumWidth(205)
        sidebar.setMaximumWidth(360)
        splitter.addWidget(sidebar)

        # Right: Views Stack with crossfade animation
        self.stack = AnimatedStackedWidget()

        # Dedicated Views
        self.summary_view = SummaryView()
        self.sensor_view = SensorView()
        self.process_view = ProcessView()
        self.benchmark_view = BenchmarkView()
        self.cleaner_view = CleanerView()
        self.table_view = PropertyTableView()

        self.stack.addWidget(self.summary_view)     # 0
        self.stack.addWidget(self.table_view)       # 1
        self.stack.addWidget(self.sensor_view)      # 2
        self.stack.addWidget(self.process_view)     # 3
        self.stack.addWidget(self.benchmark_view)   # 4
        self.stack.addWidget(self.cleaner_view)     # 5

        self.dashboard = Dashboard(self.summary_view, self._select_tree_item,
                                   lambda: self._select_tree_item("Summary"))
        self.stack.addWidget(self.dashboard)
        self.stack.currentChanged.connect(lambda _: self.home_btn.setChecked(self.stack.currentWidget() == self.dashboard))
        self.tree.setCurrentItem(None)
        self.stack.setCurrentWidget(self.dashboard)
        splitter.addWidget(self.stack)
        splitter.setStretchFactor(1, 4)
        splitter.setSizes([255, 945])

        self.setCentralWidget(splitter)

    def sidebar_language(self, lang):
        self.toolbar.setWindowTitle("Панель инструментов" if lang=="ru" else "Toolbar")
        self.search.setPlaceholderText("Поиск  ·  Ctrl+K" if lang=="ru" else "Search  ·  Ctrl+K")
        self.home_btn.setText("Обзор" if lang=="ru" else "Overview")

    def home(self):
        self.home_btn.setChecked(True)
        self.search.clear()
        self.tree.setCurrentItem(None)
        self.stack.setCurrentWidget(self.dashboard)

    def filter_tree(self, text):
        query = text.strip().casefold()
        for i in range(self.tree.topLevelItemCount()):
            group = self.tree.topLevelItem(i)
            matches = False
            for j in range(group.childCount()):
                child = group.child(j)
                match = query in (child.text(0)+" "+str(child.data(0, Qt.UserRole))).casefold()
                child.setHidden(not match)
                matches |= match
            group.setHidden(not matches)
            group.setExpanded(matches if query else bool(self.tree.currentItem() and group == self.tree.currentItem().parent()))

    def open_match(self):
        for i in range(self.tree.topLevelItemCount()):
            group = self.tree.topLevelItem(i)
            for j in range(group.childCount()):
                item = group.child(j)
                if not item.isHidden():
                    self.tree.setCurrentItem(item)
                    self.search.clear()
                    self.tree.setFocus()
                    return

    def _init_status_bar(self):
        sb = self.statusBar()
        sb.setSizeGripEnabled(False)
        sb.setFixedHeight(38)

        # Main Dock container
        dock = QWidget(self)
        dock_layout = QHBoxLayout(dock)
        dock_layout.setContentsMargins(8, 3, 8, 3)
        dock_layout.setSpacing(8)

        # 1. LIVE Telemetry Pill
        self.pill_live = DockPill(self, bg_color="rgba(16, 185, 129, 0.08)", border_color="rgba(16, 185, 129, 0.28)", hover_border="#10b981")
        live_layout = QHBoxLayout(self.pill_live)
        live_layout.setContentsMargins(8, 2, 8, 2)
        live_layout.setSpacing(6)
        self.pulse_dot = LivePulseDot(self)
        self.live_lbl = QLabel("Телеметрия" if I18N.get_language()=="ru" else "Telemetry")
        self.live_lbl.setStyleSheet("color: #34d399; font-weight: 700; font-size: 10px; letter-spacing: 0.5px;")
        live_layout.addWidget(art.glyph("activity", 16))
        live_layout.addWidget(self.pulse_dot)
        live_layout.addWidget(self.live_lbl)
        dock_layout.addWidget(self.pill_live)

        # 2. Hardware Spec Pill
        self.pill_hw = DockPill(self, bg_color="rgba(56, 189, 248, 0.06)", border_color="rgba(56, 189, 248, 0.22)", hover_border="#38bdf8")
        hw_layout = QHBoxLayout(self.pill_hw)
        hw_layout.setContentsMargins(10, 2, 10, 2)
        hw_layout.setSpacing(6)
        hw_icon = art.glyph("cpu", 15, "#7abaff")
        brand = CPUID.get_info().get("brand", "x86-64 Processor")
        brand_short = brand.replace("Intel(R) Core(TM) ", "").replace("AMD Ryzen ", "Ryzen ")
        self.sb_hw_lbl = QLabel(brand_short)
        self.sb_hw_lbl.setStyleSheet("color: #e2e8f0; font-weight: 600; font-size: 11px;")
        hw_layout.addWidget(hw_icon)
        hw_layout.addWidget(self.sb_hw_lbl)
        dock_layout.addWidget(self.pill_hw)

        # 3. System Status Pill
        self.pill_status = DockPill(self, bg_color="#121722", border_color="#1c2536", hover_border="#10b981")
        status_layout = QHBoxLayout(self.pill_status)
        status_layout.setContentsMargins(8, 2, 8, 2)
        status_layout.setSpacing(5)
        is_ru = (I18N.get_language() == "ru")
        self.sb_status_lbl = QLabel("СИСТЕМА: СТАБИЛЬНО" if is_ru else "SYSTEM: OPTIMAL")
        self.sb_status_lbl.setStyleSheet("color: #94a3b8; font-weight: 600; font-size: 10px;")
        self.health_icon = art.glyph("shield",15)
        status_layout.addWidget(self.health_icon)
        status_layout.addWidget(self.sb_status_lbl)
        dock_layout.addWidget(self.pill_status)

        # Elastic Spacer pushes resource metrics to the right
        dock_layout.addStretch(1)

        # 4. CPU Resource Pill
        self.pill_cpu = DockPill(self, bg_color="#121722", border_color="#1c2536", hover_border="#38bdf8")
        cpu_layout = QHBoxLayout(self.pill_cpu)
        cpu_layout.setContentsMargins(8, 2, 8, 2)
        cpu_layout.setSpacing(6)
        cpu_tag = QLabel("ЦП")
        cpu_tag.setStyleSheet("color: #64748b; font-weight: 700; font-size: 10px;")
        self.sb_cpu_lbl = QLabel("0%")
        self.sb_cpu_lbl.setStyleSheet("color: #38bdf8; font-weight: 700; font-size: 11px;")
        self.sb_cpu_bar = QProgressBar()
        self.sb_cpu_bar.setFixedSize(54, 6)
        self.sb_cpu_bar.setTextVisible(False)
        self.sb_cpu_bar.setStyleSheet("""
            QProgressBar {
                background: #0b0f17;
                border: 1px solid #1c2637;
                border-radius: 3px;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #38bdf8);
                border-radius: 2px;
            }
        """)
        self.sb_sparkline = SparklineWidget(self, max_points=24, line_color=QColor(56, 189, 248))
        self.sb_sparkline.setFixedSize(54, 18)
        cpu_layout.addWidget(art.glyph("chart",15,"#7abaff"))
        cpu_layout.addWidget(cpu_tag)
        cpu_layout.addWidget(self.sb_cpu_lbl)
        cpu_layout.addWidget(self.sb_cpu_bar)
        cpu_layout.addWidget(self.sb_sparkline)
        dock_layout.addWidget(self.pill_cpu)

        # 5. RAM Resource Pill
        self.pill_ram = DockPill(self, bg_color="#121722", border_color="#1c2536", hover_border="#a855f7")
        ram_layout = QHBoxLayout(self.pill_ram)
        ram_layout.setContentsMargins(8, 2, 8, 2)
        ram_layout.setSpacing(6)
        ram_tag = QLabel("ОЗУ")
        ram_tag.setStyleSheet("color: #64748b; font-weight: 700; font-size: 10px;")
        self.sb_ram_lbl = QLabel("0%")
        self.sb_ram_lbl.setStyleSheet("color: #a855f7; font-weight: 700; font-size: 11px;")
        self.sb_ram_bar = QProgressBar()
        self.sb_ram_bar.setFixedSize(54, 6)
        self.sb_ram_bar.setTextVisible(False)
        self.sb_ram_bar.setStyleSheet("""
            QProgressBar {
                background: #0b0f17;
                border: 1px solid #1c2637;
                border-radius: 3px;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7c3aed, stop:1 #c084fc);
                border-radius: 2px;
            }
        """)
        ram_layout.addWidget(art.glyph("ram",15,"#bb95ff"))
        ram_layout.addWidget(ram_tag)
        ram_layout.addWidget(self.sb_ram_lbl)
        ram_layout.addWidget(self.sb_ram_bar)
        dock_layout.addWidget(self.pill_ram)

        # 6. Thermal Health Pill
        self.pill_temp = DockPill(self, bg_color="#121722", border_color="#1c2536", hover_border="#10b981")
        temp_layout = QHBoxLayout(self.pill_temp)
        temp_layout.setContentsMargins(8, 2, 8, 2)
        temp_layout.setSpacing(5)
        temp_icon = art.glyph("temp", 16, "#ffc677")
        self.sb_temp_lbl = QLabel("-- °C")
        self.sb_temp_lbl.setStyleSheet("color: #10b981; font-weight: 700; font-size: 11px;")
        temp_layout.addWidget(temp_icon)
        temp_layout.addWidget(self.sb_temp_lbl)
        dock_layout.addWidget(self.pill_temp)

        # Add single dock stretching across status bar
        sb.addWidget(dock, 1)


    def _init_system_tray(self):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

        self.tray_icon = QSystemTrayIcon(self)
        self.tray_icon.setIcon(art.icon("brand"))
        self.tray_icon.setToolTip("XUiDa64 Extreme Edition")

        tray_menu = QMenu()
        act_show = tray_menu.addAction(art.icon("brand"), "XUiDa64 Extreme Edition")
        act_show.triggered.connect(self._toggle_window)
        tray_menu.addSeparator()

        self.tray_stat_act = tray_menu.addAction(art.icon("activity"), "ЦП: --°C | ОЗУ: --%")
        self.tray_stat_act.setEnabled(False)

        act_osd = tray_menu.addAction(art.icon("screen"), _t("act_osd"))
        act_osd.triggered.connect(self.toggle_sensor_panel)

        self.tray_act_gaming = tray_menu.addAction(art.icon("game"), "Режим игры (клик насквозь)")
        self.tray_act_gaming.setCheckable(True)
        self.tray_act_gaming.triggered.connect(self.toggle_osd_gaming_mode)

        act_bench = tray_menu.addAction(art.icon("benchmark"), _t("act_disk_bench"))
        act_bench.triggered.connect(self.open_disk_bench)

        tray_menu.addSeparator()
        act_exit = tray_menu.addAction(art.icon("exit"), _t("act_exit"))
        act_exit.triggered.connect(self.close)

        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.activated.connect(self._on_tray_activated)
        self.tray_icon.show()

    def _on_tray_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self._toggle_window()

    def _toggle_window(self):
        if self.isMinimized() or not self.isVisible():
            self.showNormal()
            self.activateWindow()
        else:
            self.hide()

    def _update_status_bar(self):
        from core.demo_profile import is_demo_mode
        if is_demo_mode():
            cpu_p = 14
            ram_p = 28
            max_cpu_temp = 38.5
        else:
            cpu_p = int(psutil.cpu_percent(interval=None))
            ram_p = int(psutil.virtual_memory().percent)
            max_cpu_temp = None

        self.sb_cpu_lbl.setText(f"{cpu_p}%")
        self.sb_cpu_bar.setValue(cpu_p)
        self.sb_sparkline.add_value(cpu_p)

        self.sb_ram_lbl.setText(f"{ram_p}%")
        self.sb_ram_bar.setValue(ram_p)

        sensors_data = {}
        # Telemetry for tray & thermal alerts
        try:
            sensors_data = Sensors.get_all_sensors()
            if not is_demo_mode():
                temps = sensors_data.get("Temperatures", [])
                for t in temps:
                    if t.get("Category") == "CPU" or "CPU" in t.get("Sensor", "") or "Package" in t.get("Sensor", ""):
                        v = t.get("Value")
                        if v and (max_cpu_temp is None or v > max_cpu_temp):
                            max_cpu_temp = v

            temp_str = f"{max_cpu_temp:.0f}°C" if max_cpu_temp is not None else "--°C"
            self.sb_temp_lbl.setText(temp_str)

            is_ru = (I18N.get_language() == "ru")
            warning = max_cpu_temp is not None and max_cpu_temp >= 70
            self.health_icon.setPixmap(art.pix("alert" if warning else "shield", 15, "#ffb554" if warning else art.MINT))
            if max_cpu_temp is not None and max_cpu_temp >= 85.0:
                self.sb_temp_lbl.setStyleSheet("color: #ef4444; font-weight: 700; font-size: 11px;")
                self.sb_status_lbl.setText("ВНИМАНИЕ: ПЕРЕГРЕВ" if is_ru else "ALERT: OVERHEAT")
                self.sb_status_lbl.setStyleSheet("color: #ef4444; font-weight: 700; font-size: 10px;")
            elif max_cpu_temp is not None and max_cpu_temp >= 70.0:
                self.sb_temp_lbl.setStyleSheet("color: #f59e0b; font-weight: 700; font-size: 11px;")
                self.sb_status_lbl.setText("НАГРУЗКА ВЫШЕ НОРМЫ" if is_ru else "HIGH LOAD")
                self.sb_status_lbl.setStyleSheet("color: #f59e0b; font-weight: 600; font-size: 10px;")
            else:
                self.sb_temp_lbl.setStyleSheet("color: #10b981; font-weight: 700; font-size: 11px;")
                self.sb_status_lbl.setText("СИСТЕМА: СТАБИЛЬНО" if is_ru else "SYSTEM: OPTIMAL")
                self.sb_status_lbl.setStyleSheet("color: #94a3b8; font-weight: 600; font-size: 10px;")

            tooltip_text = f"XUiDa64 Extreme Edition\nЦП: {cpu_p}% ({temp_str}) | ОЗУ: {ram_p}%"
            self.tray_icon.setToolTip(tooltip_text)
            self.tray_stat_act.setText(f"ЦП: {temp_str} ({cpu_p}%) | ОЗУ: {ram_p}%")

            # Thermal Alert (> 85°C, debounced 60s)
            now = time.time()
            if max_cpu_temp and max_cpu_temp >= 85.0 and (now - self.last_thermal_alert > 60):
                self.last_thermal_alert = now
                self.tray_icon.showMessage(
                    "Предупреждение о перегреве!",
                    f"Температура процессора достигла {max_cpu_temp:.1f}°C! Проверьте систему охлаждения.",
                    QSystemTrayIcon.Warning,
                    6000
                )
        except Exception:
            pass

        try:
            self.dashboard.sample(cpu_p, ram_p, max_cpu_temp, sensors_data)
        except (OSError, psutil.Error):
            self.dashboard.speed.setText("—")

    def on_language_changed(self, lang):
        self.sidebar_language(lang)
        self.live_lbl.setText("Телеметрия" if lang=="ru" else "Telemetry")
        self.setWindowTitle(_t("app_title"))

        self.file_menu.setTitle(_t("menu_file"))
        self.view_menu.setTitle(_t("menu_view"))
        self.tools_menu.setTitle(_t("menu_tools"))
        self.lang_menu.setTitle(_t("menu_language"))
        self.help_menu.setTitle(_t("menu_help"))

        self.act_report.setText(_t("act_report"))
        self.act_refresh.setText(_t("act_refresh"))
        self.act_exit.setText(_t("act_exit"))
        self.act_osd.setText(_t("act_osd"))
        self.act_theme.setText(_t("act_theme"))
        self.act_cpuid.setText(_t("act_cpuid"))
        self.act_stress.setText(_t("act_stress"))
        self.act_bench.setText(_t("act_bench"))
        self.act_disk_bench.setText(_t("act_disk_bench"))
        self.act_gpu_bench.setText(_t("act_gpu_bench"))
        self.act_monitor_diag.setText(_t("act_monitor_diag"))
        self.act_cleaner.setText(_t("act_cleaner"))
        self.act_share.setText(_t("act_share"))
        self.act_git.setText(_t("act_github"))
        self.act_about.setText(_t("act_about"))

        self.btn_rep.setText(_t("tb_report"))
        self.btn_cpuid.setText(_t("tb_cpuid"))
        self.btn_stress.setText(_t("tb_stress"))
        self.btn_bench.setText(_t("tb_benchmarks"))
        self.btn_disk.setText(_t("tb_disk_bench"))
        self.btn_gpu.setText(_t("tb_gpu_bench"))
        self.btn_mon.setText(_t("tb_monitor"))
        self.btn_cleaner.setText(_t("tb_cleaner"))
        self.btn_share.setText(_t("tb_share"))
        self.btn_osd.setText(_t("tb_sensor_osd"))
        self.btn_ref.setText(_t("tb_refresh"))
        self.btn_theme.setText(_t("tb_theme"))

        brand = CPUID.get_info().get("brand", "x86-64 Processor")
        self.sb_hw_lbl.setText(f"{_t('hardware')}: {brand}")

        # Refresh currently selected view
        curr = self.tree.currentItem()
        if curr:
            self.on_nav_selected(curr, None)

    def on_nav_selected(self, current, previous):
        if not current:
            return

        # If a category header was selected and has children, select its first child
        if current.childCount() > 0:
            if current.isExpanded():
                self.tree.setCurrentItem(current.child(0))
            return

        internal_id = current.data(0, Qt.UserRole)
        if not internal_id:
            internal_id = current.text(0)

        # 1. Summary
        if internal_id == "Summary":
            self.stack.setCurrentWidget(self.summary_view)
            return

        # 2. Sensors
        if internal_id == "Sensors":
            self.stack.setCurrentWidget(self.sensor_view)
            return

        # 3. Processes
        if internal_id == "Processes":
            self.stack.setCurrentWidget(self.process_view)
            return

        # 4. Benchmarks
        bench_names = [
            "Memory Read", "Memory Write", "Memory Copy", "Memory Latency",
            "CPU Queen", "CPU PhotoWorxx", "CPU ZLib", "CPU AES", "CPU SHA3",
            "FPU Julia", "FPU Mandel", "FPU SinJulia"
        ]
        if internal_id in bench_names:
            self.stack.setCurrentWidget(self.benchmark_view)
            idx = self.benchmark_view.combo.findData(internal_id)
            if idx < 0:
                idx = self.benchmark_view.combo.findText(internal_id)
            if idx >= 0:
                self.benchmark_view.combo.setCurrentIndex(idx)
            return

        # 5. System Cleaner
        if internal_id in ("System Cleaner", "nav_cleaner"):
            self.stack.setCurrentWidget(self.cleaner_view)
            return

        # 6. Table Views for various hardware sections
        self.stack.setCurrentWidget(self.table_view)

        if internal_id == "Computer Name":
            os_info = SystemInfo.get_os_info()
            self.table_view.set_data({
                "NetBIOS Computer Name": os_info.get("ComputerName"),
                "User Name": os_info.get("RegisteredUser"),
                "Workgroup / Domain": "WORKGROUP",
                "Operating System": os_info.get("OSName"),
                "Windows System Directory": os_info.get("SystemRoot")
            })
        elif internal_id == "Power Management":
            self.table_view.set_data(SystemInfo.get_power_info())
        elif internal_id in ("Battery", "Battery & Mobile Power"):
            self.table_view.set_data(BatteryInfo.get_details())
        elif internal_id == "CPU":
            details = CPUInfo.get_details()
            self.table_view.set_data(details)
        elif internal_id == "CPUID":
            cpuid_data = CPUID.get_info()
            self.table_view.set_data(cpuid_data)
        elif internal_id == "Motherboard":
            self.table_view.set_data(SystemInfo.get_motherboard_info())
        elif internal_id == "Memory":
            self.table_view.set_data(MemoryInfo.get_summary())
        elif internal_id == "SPD":
            self.table_view.set_data(MemoryInfo.get_spd_modules())
        elif internal_id == "BIOS":
            self.table_view.set_data(SystemInfo.get_bios_info())
        elif internal_id == "OS Info":
            self.table_view.set_data(SystemInfo.get_os_info())
        elif internal_id == "System Services":
            self.table_view.set_data(SoftwareInfo.get_services()[:120])
        elif internal_id == "Uptime":
            os_info = SystemInfo.get_os_info()
            self.table_view.set_data({
                "System Boot Time": os_info.get("BootTime"),
                "System Current Uptime": os_info.get("Uptime"),
                "System State": "Fully Operational (Clean Boot)"
            })
        elif internal_id == "Video Adapters":
            self.table_view.set_data(GPUInfo.get_all_gpus())
        elif internal_id == "Monitors":
            self.table_view.set_data(GPUInfo.get_monitors())
        elif internal_id == "Logical Drives":
            self.table_view.set_data(StorageInfo.get_logical_drives())
        elif internal_id == "Physical Drives":
            self.table_view.set_data(StorageInfo.get_physical_drives())
        elif internal_id == "SMART":
            self.table_view.set_data(StorageInfo.get_smart_status())
        elif internal_id == "Network Adapters":
            self.table_view.set_data(NetworkInfo.get_adapters())
        elif internal_id == "Traffic Monitor":
            self.table_view.set_data(NetworkInfo.get_realtime_traffic())
        elif internal_id == "Windows Devices":
            devs = DevicesInfo.get_devices()
            flat_devs = []
            for cat, items in devs.items():
                for it in items:
                    flat_devs.append({"Category": cat, "Name": it.get("Name"), "Status": it.get("Status")})
            self.table_view.set_data(flat_devs[:200])
        elif internal_id == "Installed Programs":
            self.table_view.set_data(SoftwareInfo.get_installed_programs())
        elif internal_id == "Startup Programs":
            self.table_view.set_data(SoftwareInfo.get_startup_programs())

    def _select_tree_item(self, target_id):
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            for j in range(top.childCount()):
                child = top.child(j)
                if child.data(0, Qt.UserRole) == target_id:
                    top.setExpanded(True)
                    self.tree.setCurrentItem(child)
                    return

    def refresh_current_view(self):
        if self.stack.currentWidget() == self.dashboard:
            self.summary_view.refresh_data()
            self._update_status_bar()
            return
        curr = self.tree.currentItem()
        if curr:
            internal_id = curr.data(0, Qt.UserRole) or curr.text(0)
            if internal_id == "Summary":
                self.summary_view.refresh_data()
            elif internal_id == "Sensors":
                self.sensor_view.update_sensors()
            elif internal_id == "Processes":
                self.process_view.refresh_processes()
            else:
                self.on_nav_selected(curr, None)

    def toggle_theme(self):
        self.dark_mode = not self.dark_mode
        self.setStyleSheet(DARK_THEME if self.dark_mode else CLASSIC_THEME)

    def open_cpuid(self):
        dlg = CPUIDDialog(self)
        dlg.exec_()

    def open_stress_test(self):
        dlg = StressTestDialog(self)
        dlg.exec_()

    def toggle_sensor_panel(self):
        if self.sensor_panel is None:
            self.sensor_panel = DesktopSensorPanel()
        if self.sensor_panel.isVisible():
            self.sensor_panel.hide()
        else:
            self.sensor_panel.show()

    def toggle_osd_gaming_mode(self):
        if self.sensor_panel is None:
            self.sensor_panel = DesktopSensorPanel()
        if not self.sensor_panel.isVisible():
            self.sensor_panel.show()
        self.sensor_panel.toggle_click_through()
        active = self.sensor_panel.click_through
        self.act_osd_gaming.setChecked(active)
        self.tray_act_gaming.setChecked(active)

    def open_report_wizard(self):
        dlg = ReportWizardDialog(self)
        dlg.exec_()

    def open_about(self):
        dlg = AboutDialog(self)
        dlg.exec_()

    def open_disk_bench(self):
        dlg = DiskBenchDialog(self)
        dlg.exec_()

    def open_gpu_bench(self):
        dlg = GPUBenchDialog(self)
        dlg.exec_()

    def open_monitor_diag(self):
        dlg = MonitorDiagDialog(self)
        dlg.exec_()

    def open_share_dialog(self):
        dlg = ShareConfigDialog(self)
        dlg.exec_()

    def closeEvent(self, event):
        if hasattr(self, 'tray_icon') and self.tray_icon:
            self.tray_icon.hide()
        event.accept()
