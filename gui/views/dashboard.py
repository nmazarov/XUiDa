"""Obsidian overview. One sample per main-window telemetry tick."""
import gui.icons as art
from collections import deque
from pathlib import Path
import time

import psutil
from PyQt5.QtCore import Qt, QRectF, QPointF, QVariantAnimation
from PyQt5.QtGui import QColor, QPainter, QPainterPath, QLinearGradient, QPen, QPixmap
from PyQt5.QtWidgets import (QFrame, QWidget, QLabel, QPushButton, QVBoxLayout,
                             QHBoxLayout, QButtonGroup, QSizePolicy, QProgressBar)
from core.demo_profile import is_demo_mode, get_demo_memory_info, get_demo_logical_drives
from core.i18n import I18N

MINT, BLUE, LILAC = '#54e6bd', '#47aaff', '#bb95ff'


class History(QWidget):
    def __init__(self, samples, columns, grid=False):
        super().__init__()
        self.samples, self.columns, self.grid = samples, columns, grid
        self.span = 60
        self.scroll = QVariantAnimation(self)
        self.scroll.setStartValue(0.)
        self.scroll.setEndValue(1.)
        self.scroll.setDuration(300)
        self.scroll.valueChanged.connect(lambda _: self.update())
        self.setMinimumSize(44, 100 if grid else 32)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        x, y = (40, 12) if self.grid else (1, 3)
        w, h = self.width()-x-5, self.height()-2*y
        if self.grid:
            for i in range(5):
                pos = y + h*i/4
                p.setPen(QColor('#93a6bc'))
                p.drawText(0, int(pos)+4, f'{100-25*i}%')
                p.setPen(QColor('#293642'))
                p.drawLine(QPointF(x, pos), QPointF(x+w, pos))
            for i in range(7):
                pos = x+w*i/6
                p.drawLine(QPointF(pos, y), QPointF(pos, y+h))
        if not self.samples:
            return
        end = self.samples[-1][0]
        if len(self.samples)>1 and self.scroll.state() == self.scroll.Running:
            end -= min(2, end-self.samples[-2][0])*(1-self.scroll.currentValue())
        p.setClipRect(QRectF(x-2, y-3, w+5, h+6))
        for col, color in self.columns:
            path = QPainterPath()
            first = last = None
            previous = None
            for sample in self.samples:
                stamp, value = sample[0], sample[col]
                if stamp < end-self.span:
                    continue
                if previous and (stamp-previous > 5 or value is None):
                    self.draw_segment(p, path, color, first, last, y+h)
                    first = None
                    path = QPainterPath()
                previous = stamp
                if value is None:
                    continue
                last = QPointF(x+w*(1-(end-stamp)/self.span), y+h*(1-min(100,max(0,value))/100))
                if first is None:
                    first = last
                    path.moveTo(last)
                else:
                    path.lineTo(last)
            self.draw_segment(p, path, color, first, last, y+h)

    @staticmethod
    def draw_segment(p, path, color, first, last, bottom):
        if first is None:
            return
        fill = QPainterPath(path)
        fill.lineTo(last.x(), bottom)
        fill.lineTo(first.x(), bottom)
        gradient = QLinearGradient(0, 0, 0, bottom)
        gradient.setColorAt(0, QColor('#65'+color[1:]))
        gradient.setColorAt(1, QColor('#03'+color[1:]))
        p.fillPath(fill, gradient)
        p.setPen(QPen(QColor(color), 2))
        p.drawPath(path)
        p.setBrush(QColor(color))
        p.drawEllipse(last, 2, 2)
        p.setBrush(Qt.NoBrush)


class Tower(QWidget):
    # Bounds are normalized to the square artwork, not the surrounding panel.
    bounds = {
        "CPU": (.335, .325, .13, .13),
        "Memory": (.49, .27, .075, .23),
        "Video Adapters": (.145, .535, .515, .10),
        "Sensors": (.785, .18, .115, .68),
        "Logical Drives": (.145, .71, .51, .12),
    }
    zones = [(key, x+w/2, y+h/2) for key, (x,y,w,h) in bounds.items()]

    def __init__(self, navigate):
        super().__init__()
        self.navigate = navigate
        self.pix = QPixmap(str(Path(__file__).resolve().parents[2]/'assets/tower.png'))
        self.setMouseTracking(True)
        self.cached = QPixmap()
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.hover = None
        self.heat = 0
        self.details = {}
        self.history = {key: deque() for key in self.bounds}
        self.upper_fan = False
        self.fan_source = None
        self.rpm = None
        self.popup = QFrame(self)
        self.popup.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.popup.setStyleSheet("QFrame#inspector {background:#101d29; border:1px solid #426075; border-radius:10px;}")
        self.popup.setObjectName("inspector")
        box = QVBoxLayout(self.popup)
        box.setContentsMargins(10, 7, 10, 7)
        box.setSpacing(2)
        self.caption, self.reading, self.source = QLabel(), QLabel(), QLabel()
        for label in (self.caption, self.reading, self.source):
            label.setTextFormat(Qt.PlainText)
            label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            box.addWidget(label)
        self.reading.setStyleSheet("font-size:15px;font-weight:600")
        self.source.setStyleSheet("font-size:11px;color:#b1c6da")
        self.graph = History([], [(1,MINT)])
        box.addWidget(self.graph)
        self.popup.hide()
        self.motion = QVariantAnimation(self)
        self.motion.setStartValue(0.)
        self.motion.setEndValue(360.)
        self.motion.setDuration(2400)
        self.frame = -1
        self.motion.setLoopCount(-1)
        self.motion.valueChanged.connect(self.advance)

    def advance(self, angle):
        frame = int(angle / 6)
        if frame != self.frame:
            self.frame = frame
            self.update()

    def showEvent(self, event):
        if self.rpm != 0:
            self.motion.start()

    def hideEvent(self, event):
        self.motion.stop()
        self.leaveEvent(None)

    def square(self):
        size = min(self.width(), self.height())
        return QRectF((self.width()-size)/2, (self.height()-size)/2, size, size)

    def record(self, models, cpu, load, temp, heat, ram, used, taken, total, sensors, stamp):
        ru = I18N.get_language() == "ru"
        unit = "ГБ" if ru else "GB"
        def fmt(value, suffix):
            return "—" if value is None else f"{value:.0f}{suffix}"

        def thermal(value, base):
            if value is None:
                return base
            return "#ff6756" if value >= 85 else "#ffc45b" if value >= 70 else base

        fans = sensors.get("Fans", [])
        case = next((f for f in fans if f.get("Unit") == "RPM"
                     and isinstance(f.get("Value"), (int, float)) and f["Value"] >= 0
                     and (f.get("Category") == "Chassis" or
                          (f.get("Category") == "Fans" and any(word in f.get("Sensor","").lower()
                           for word in ("chassis", "case fan", "sys_fan", "sys fan", "front fan"))))), None)
        source = case.get("Sensor", "Chassis") if case else None
        if source != self.fan_source:
            self.history["Sensors"].clear()
            self.fan_source = source
        self.rpm = case["Value"] if case else None
        if self.rpm == 0:
            self.motion.stop()
        else:
            duration = 2400 if self.rpm is None else int(1800000 / max(350,min(self.rpm,3000)))
            if duration != self.motion.duration():
                phase = self.motion.currentLoopTime() / self.motion.duration()
                self.motion.setDuration(duration)
                self.motion.setCurrentTime(int(duration * phase))
            if self.isVisible() and self.motion.state() != self.motion.Running:
                self.motion.start()
        self.heat = max(temp or 0, heat or 0)
        disk = 100*taken/total if total else None
        gpu_fan = next((f.get("Value") for f in fans if f.get("Category") == "GPU"
                        and f.get("Unit") == "%" and isinstance(f.get("Value"), (float,int))), None)
        fan_text = fmt(self.rpm, " RPM")
        if gpu_fan is not None:
            fan_text += "   ·   GPU " + fmt(gpu_fan, "%")
        self.details = {
            "CPU": ("Процессор" if ru else "Processor", f"{cpu}%   ·   {fmt(temp,'°C')}", models[0], cpu, thermal(temp,MINT)),
            "Video Adapters": ("Видеокарта" if ru else "Graphics", f"{fmt(load,'%')}   ·   {fmt(heat,'°C')}", models[1], load, thermal(heat,BLUE)),
            "Memory": ("Память" if ru else "Memory", f"{ram}%   ·   {used:.1f} {unit}", models[2], ram, LILAC),
            "Logical Drives": ("Системный диск" if ru else "System drive", fmt(disk,"%"), f"{taken:.0f} / {total:.0f} {unit}", disk, "#82c9f8"),
            "Sensors": ("Охлаждение" if ru else "Cooling", fan_text, source or
                        ("Нет датчика корпуса" if ru else "No chassis sensor"), self.rpm, thermal(self.heat,MINT)),
        }
        for key, (_, _, _, value, _) in self.details.items():
            rows = self.history[key]
            rows.append((stamp,value))
            while rows and stamp-rows[0][0] > 60:
                rows.popleft()
        self.refresh_popup()
        self.update()

    def refresh_popup(self):
        if self.hover not in self.details:
            self.popup.hide()
            return
        title, text, source, value, color = self.details[self.hover]
        rows = self.history[self.hover]
        limit = max([100]+[v for _,v in rows if v is not None])
        self.graph.samples = [(t, None if v is None else v*100/limit) for t,v in rows]
        self.graph.columns = [(1,color)]
        self.graph.setVisible(value is not None)
        self.graph.update()
        width = min(238, self.width()-6)
        height = min(116 if value is not None else 82, self.height()-4)
        _, top, _, h = self.bounds[self.hover]
        above = top+h/2 > .5
        if self.hover == "Sensors":
            above = not self.upper_fan
            width = min(width, int(self.square().left()+self.square().width()*.77))
        y = 2 if above else self.height()-height-2
        x = 3 if self.hover == "Sensors" else (self.width()-width)//2
        self.popup.setGeometry(x,y,width,height)
        self.caption.setStyleSheet(f"font-size:12px;color:{color};font-weight:600")
        self.caption.setText(title + ("   ·   60 с" if I18N.get_language()=="ru" else "   ·   60 s") if value is not None else title)
        self.reading.setText(text)
        self.source.setText(self.source.fontMetrics().elidedText(str(source),Qt.ElideRight,width-24))
        self.popup.show()

    def resizeEvent(self, event):
        self.refresh_popup()

    def hit(self, pos):
        r = self.square()
        if not r.width():
            return None
        point = (QPointF(pos)-r.topLeft()) / r.width()
        for name, rect in self.bounds.items():
            if QRectF(*rect).contains(point):
                return name
        if QRectF(.21,.17,.39,.07).contains(point):
            return "Sensors"

    def mouseMoveEvent(self, event):
        key = self.hit(event.pos())
        upper = key == "Sensors" and event.pos().x() < self.square().center().x()+self.square().width()*.2
        if self.hover != key or upper != self.upper_fan:
            self.upper_fan = upper
            self.hover = key
            self.setCursor(Qt.PointingHandCursor if key else Qt.ArrowCursor)
            self.refresh_popup()
            self.update()

    def leaveEvent(self, event):
        self.hover = None
        self.popup.hide()
        self.update()

    def mouseReleaseEvent(self, event):
        name = self.hit(event.pos())
        if name and event.button() == Qt.LeftButton:
            self.navigate(name)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        r = self.square()
        size = int(r.width()*self.devicePixelRatioF())
        if size != self.cached.width():
            self.cached = self.pix.scaledToWidth(size, Qt.SmoothTransformation)
        p.drawPixmap(r, self.cached, QRectF(self.cached.rect()))
        p.translate(r.topLeft())
        p.scale(r.width(), r.height())
        for name, bounds in self.bounds.items():
            if name not in self.details:
                continue
            _, _, _, value, accent = self.details[name]
            active = self.hover == name
            rect = QRectF(*bounds)
            if active:
                if name == "Sensors" and self.upper_fan:
                    rect = QRectF(.21, .17, .39, .07)
                p.setPen(QPen(QColor(accent), .004))
                p.setBrush(QColor("#20"+accent[1:]))
                p.drawRoundedRect(rect, .014, .014)
                p.setBrush(Qt.NoBrush)
            if name != "Sensors" and value is not None:
                # A slim indicator follows current utilization.
                p.setPen(QPen(QColor(accent), .006, Qt.SolidLine, Qt.RoundCap))
                start = rect.bottomLeft()
                p.drawLine(start, start+QPointF(rect.width()*min(100,max(0,value))/100,0))
        color = QColor('#ff6756' if self.heat >= 85 else '#ffc45b' if self.heat >= 70 else MINT)
        color.setAlpha(145)
        # Hub centers and ring radii in the original 1254 px tower artwork.
        p.scale(1 / 1254, 1 / 1254)
        p.setPen(QPen(color, 10, Qt.SolidLine, Qt.RoundCap))
        for cx, cy, tilt in ((1045, 375, -0.065), (1048, 649, -0.035), (1049, 924, -0.01)):
            p.save()
            p.translate(cx, cy)
            p.shear(tilt, 0)
            p.scale(48 / 104, 1)
            p.rotate(self.motion.currentValue() or 0)
            for _ in range(3):
                p.drawArc(QRectF(-104, -104, 208, 208), 0, 16 * 54)
                p.rotate(120)
            p.restore()


class Dashboard(QWidget):
    def __init__(self, summary, navigate, details):
        super().__init__()
        self.summary = summary
        self.samples = deque(maxlen=2600)
        self.net = None
        self.words = []
        self.setObjectName('overview')
        self.setStyleSheet("""
            QWidget#overview { background:#0b0f15; }
            QFrame#panel {background:#121923; border:1px solid #293745; border-radius:12px;}
            QLabel {background:transparent; color:#edf4fc; border:none; padding:0;}
            QPushButton {background:#192430; color:#c8d6e5; border:1px solid #30404e;
                         border-radius:6px; padding:5px 10px;}
            QPushButton:hover, QPushButton:checked {color:#64f3cd; border-color:#54e6bd;}
            QProgressBar {background:#293745; border:none; border-radius:4px;}
            QProgressBar::chunk {background:#54e6bd; border-radius:4px;}
        """)
        root = QVBoxLayout(self)
        root.setSpacing(12)
        top = QHBoxLayout()
        root.addLayout(top)
        title = QLabel()
        title.setStyleSheet('font-size:23px;font-weight:700')
        top.addWidget(title)
        live = QLabel()
        live.setStyleSheet('color:'+MINT)
        top.addWidget(art.glyph("activity",18))
        top.addWidget(live)
        top.addStretch()
        more = QPushButton()
        art.decorate(more, "report", 16)
        more.clicked.connect(details)
        top.addWidget(more)
        self.words.extend([(title,'Обзор системы','System overview'),
                           (live,'Демо','Demo') if is_demo_mode() else (live,'Мониторинг','Live'),
                           (more,'Характеристики','Specifications')])
        cards = QHBoxLayout()
        root.addLayout(cards)
        self.metrics = []
        for i, (ru,en,color,key) in enumerate([('Процессор','Processor',MINT,'CPU'),
                ('Видеокарта','Graphics',BLUE,'Video Adapters'),('Память','Memory',LILAC,'Memory')]):
            box = self.panel(cards)
            button = QPushButton()
            button.setIcon(art.icon(('cpu','gpu','ram')[i],color))
            button.clicked.connect(lambda _, k=key: navigate(k))
            self.words.append((button,ru,en))
            box.addWidget(button,0,Qt.AlignLeft)
            line = QHBoxLayout()
            box.addLayout(line)
            value = QLabel('—')
            value.setStyleSheet('font-size:26px;font-weight:700')
            line.addWidget(value)
            line.addWidget(History(self.samples, [(i+3,color)]))
            model = QLabel()
            model.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            model.setStyleSheet('color:#aabed2')
            box.addWidget(model)
            self.metrics.append((value,model))
        body = QHBoxLayout()
        root.addLayout(body,1)
        left = QVBoxLayout()
        body.addLayout(left, 3)
        chart = self.panel(left,1)
        head = QHBoxLayout()
        chart.addLayout(head)
        label = QLabel()
        self.words.append((label,'Загрузка','Utilization'))
        head.addWidget(art.glyph("chart"))
        head.addWidget(label)
        head.addStretch()
        self.plot = History(self.samples, [(1,MINT),(2,BLUE)], True)
        group = QButtonGroup(self)
        for seconds,ru,en in [(60,'1 мин','1 min'),(300,'5 мин','5 min'),(3600,'1 ч','1 h')]:
            b = QPushButton()
            self.words.append((b,ru,en))
            b.setCheckable(True)
            group.addButton(b,seconds)
            b.setChecked(seconds==60)
            head.addWidget(b)
        group.idClicked.connect(self.set_span)
        chart.addWidget(self.plot,1)
        self.legend = QLabel()
        chart.addWidget(self.legend)
        info = self.panel(left,0)
        disk = QHBoxLayout()
        info.addLayout(disk)
        self.storage = QLabel()
        disk.addWidget(art.glyph("disk"))
        disk.addWidget(self.storage)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        disk.addWidget(self.bar)
        self.speed = QLabel()
        net = QHBoxLayout()
        net.addWidget(art.glyph("network"))
        net.addWidget(self.speed,1)
        info.addLayout(net)
        right = self.panel(body,2)
        pc = QLabel()
        self.words.append((pc,'Мой компьютер','My computer'))
        heading = QHBoxLayout()
        heading.addWidget(art.glyph("screen"))
        heading.addWidget(pc,1)
        right.addLayout(heading)
        self.tower = Tower(navigate)
        right.addWidget(self.tower,1)
        self.uptime = QLabel()
        self.uptime.setStyleSheet('color:#aabed2')
        self.boot = psutil.boot_time()
        self.system = QLabel()
        self.system.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        right.addWidget(self.system)
        right.addWidget(self.uptime)
        self.translate()
        I18N.register_listener(self.translate)

    def translate(self, lang=None):
        for widget,ru,en in self.words:
            widget.setText(ru if I18N.get_language()=='ru' else en)

    @staticmethod
    def panel(layout, stretch=1):
        panel = QFrame()
        panel.setObjectName('panel')
        layout.addWidget(panel,stretch)
        box = QVBoxLayout(panel)
        box.setContentsMargins(14,12,14,12)
        box.setSpacing(8)
        return box

    def set_span(self, seconds):
        self.plot.span = seconds
        self.plot.update()

    def sample(self, cpu, ram, temp, sensors):
        now = time.monotonic()
        ru = I18N.get_language()=='ru'
        unit = 'ГБ' if ru else 'GB'
        def gpu(group):
            return next((s['Value'] for s in sensors.get(group,[]) if s.get('Category')=='GPU'
                         and isinstance(s.get('Value'), (int,float))), None)
        load, heat = gpu('Usage'), gpu('Temperatures')
        self.samples.append((now,cpu,load,temp,heat,ram))
        if is_demo_mode():
            used = get_demo_memory_info()['UsedGB']
            drive = get_demo_logical_drives()[0]
            taken, total = drive['UsedGB'], drive['TotalGB']
            rate = '—'
        else:
            used = psutil.virtual_memory().used/2**30
            disk = psutil.disk_usage(Path.home().anchor)
            taken, total = disk.used/2**30, disk.total/2**30
            counter = psutil.net_io_counters()
            rate = '—'
            if counter:
                if self.net and now > self.net[0]:
                    rate = f'{max(0,counter.bytes_recv-self.net[1])*8e-6/(now-self.net[0]):.1f}'
                self.net = now, counter.bytes_recv
        self.tower.record(self.summary.models, cpu, load, temp, heat, ram, used, taken, total, sensors, now)
        values = ['—'  if v is None else f'{v:.0f}°C' for v in (temp,heat)] + [f'{used:.1f} {unit}']
        for (value,model),text,name in zip(self.metrics, values,self.summary.models):
            value.setText(text)
            model.setText(model.fontMetrics().elidedText(name,Qt.ElideRight,model.width()))
            model.setToolTip(name)
        self.storage.setText(('Диск' if ru else 'Disk')+f'   {taken:.0f} / {total:.0f} {unit}')
        self.bar.setValue(round(100*taken/total) if total else 0)
        self.speed.setText(f'Сеть   {rate} Мбит/с' if ru else f'Network   {rate} Mbps')
        self.system.setText(self.summary.os_caption)
        elapsed = max(0,int(time.time()-self.boot))
        self.uptime.setText(('Время работы  ' if ru else 'Uptime  ')+f'{elapsed//3600:02}:{elapsed//60%60:02}:{elapsed%60:02}')
        gpu_value = '—' if load is None else f'{load:.0f}%'
        self.legend.setText(f'<font color="{MINT}">CPU  {cpu}%</font> &nbsp; &nbsp; <font color="{BLUE}">GPU  {gpu_value}</font>')
        for graph in self.findChildren(History):
            if graph.isVisible() and graph.span <= 300:
                graph.scroll.start()
            graph.update()
