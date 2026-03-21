#!/usr/bin/env python3
"""RaynOS Quick Settings - WiFi, Bluetooth, volume, brightness popup panel"""
import sys,os,subprocess
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *

MG="#C026D3";MG_GLO="#E879F9";MG_PALE="#3B0748"
CARD="#161616";CARD2="#1E1E1E";BORDER="#2A2A2A";WHITE="#F8F8F8";GREY="#777"

def run(cmd):
    return subprocess.run(cmd,capture_output=True,text=True,shell=isinstance(cmd,str))

class Toggle(QWidget):
    toggled=pyqtSignal(bool)
    def __init__(self,icon,label,state=False,parent=None):
        super().__init__(parent)
        self._on=state
        self.setFixedSize(120,80)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        lay=QVBoxLayout(self);lay.setAlignment(Qt.AlignmentFlag.AlignCenter);lay.setSpacing(6)
        self._ico=QLabel(icon);self._ico.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._ico.setStyleSheet("font-size:22px;background:transparent;")
        self._lbl=QLabel(label);self._lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl.setStyleSheet(f"color:{GREY};font-size:11px;background:transparent;")
        lay.addWidget(self._ico);lay.addWidget(self._lbl)
        self._update()

    def _update(self):
        if self._on:
            self.setStyleSheet(f"QWidget{{background:{MG_PALE};border:2px solid {MG};border-radius:12px;}}")
            self._lbl.setStyleSheet(f"color:{MG_GLO};font-size:11px;font-weight:600;background:transparent;")
        else:
            self.setStyleSheet(f"QWidget{{background:{CARD2};border:1px solid {BORDER};border-radius:12px;}}")
            self._lbl.setStyleSheet(f"color:{GREY};font-size:11px;background:transparent;")

    def mousePressEvent(self,e):
        self._on=not self._on;self._update();self.toggled.emit(self._on)

class QuickSettings(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint|Qt.WindowType.Tool|Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedWidth(320)
        self._build()
        # Position bottom right above taskbar
        screen=QApplication.primaryScreen().geometry()
        self.move(screen.width()-self.width()-10,screen.height()-self.sizeHint().height()-58)

    def _build(self):
        outer=QVBoxLayout(self);outer.setContentsMargins(0,0,0,0)
        panel=QWidget()
        panel.setStyleSheet(f"QWidget{{background:rgba(15,15,15,.96);border:1px solid {BORDER};border-radius:16px;}}QLabel{{background:transparent;}}QSlider::groove:horizontal{{background:{BORDER};height:4px;border-radius:2px;}}QSlider::handle:horizontal{{background:{MG};width:14px;height:14px;border-radius:7px;margin:-5px 0;}}QSlider::sub-page:horizontal{{background:{MG};border-radius:2px;}}")
        lay=QVBoxLayout(panel);lay.setContentsMargins(16,14,16,16);lay.setSpacing(12)
        outer.addWidget(panel)

        title=QLabel("Quick Settings")
        title.setStyleSheet(f"color:{MG_GLO};font-size:14px;font-weight:700;")
        lay.addWidget(title)

        # Toggle grid
        grid=QHBoxLayout();grid.setSpacing(8)
        self._wifi_tog=Toggle("📶","WiFi",True)
        self._bt_tog=Toggle("📶","Bluetooth",False)
        self._dnd_tog=Toggle("🔕","Do Not Disturb",False)
        self._night_tog=Toggle("🌙","Night Mode",False)
        self._wifi_tog.toggled.connect(lambda on:run(f"nmcli radio wifi {'on' if on else 'off'}"))
        self._bt_tog.toggled.connect(lambda on:run(f"rfkill {'unblock' if on else 'block'} bluetooth"))
        self._night_tog.toggled.connect(lambda on:run(f"redshift -P -O {'4000' if on else '6500'}"))
        for t in[self._wifi_tog,self._bt_tog,self._dnd_tog,self._night_tog]:
            grid.addWidget(t)
        lay.addLayout(grid)

        sep=QFrame();sep.setFrameShape(QFrame.Shape.HLine);sep.setStyleSheet(f"color:{BORDER};")
        lay.addWidget(sep)

        # Volume
        vol_row=QHBoxLayout()
        vol_row.addWidget(QLabel("🔊"))
        self._vol_sl=QSlider(Qt.Orientation.Horizontal);self._vol_sl.setRange(0,100);self._vol_sl.setValue(75)
        self._vol_sl.valueChanged.connect(lambda v:run(f"pactl set-sink-volume @DEFAULT_SINK@ {v}%"))
        vol_row.addWidget(self._vol_sl,1)
        self._vol_lbl=QLabel("75%");self._vol_lbl.setStyleSheet(f"color:{GREY};font-size:12px;min-width:34px;")
        self._vol_sl.valueChanged.connect(lambda v:self._vol_lbl.setText(f"{v}%"))
        vol_row.addWidget(self._vol_lbl)
        lay.addLayout(vol_row)

        # Brightness
        br_row=QHBoxLayout()
        br_row.addWidget(QLabel("☀️"))
        self._br_sl=QSlider(Qt.Orientation.Horizontal);self._br_sl.setRange(10,100);self._br_sl.setValue(80)
        self._br_sl.valueChanged.connect(lambda v:run(f"brightnessctl set {v}%"))
        br_row.addWidget(self._br_sl,1)
        self._br_lbl=QLabel("80%");self._br_lbl.setStyleSheet(f"color:{GREY};font-size:12px;min-width:34px;")
        self._br_sl.valueChanged.connect(lambda v:self._br_lbl.setText(f"{v}%"))
        br_row.addWidget(self._br_lbl)
        lay.addLayout(br_row)

        sep2=QFrame();sep2.setFrameShape(QFrame.Shape.HLine);sep2.setStyleSheet(f"color:{BORDER};")
        lay.addWidget(sep2)

        # Action buttons
        btns=QHBoxLayout();btns.setSpacing(6)
        for label,cmd in[("Settings","raynos-settings"),("Power","raynos-powermanager"),("Lock","raynos-lockscreen")]:
            b=QPushButton(label)
            b.setStyleSheet(f"QPushButton{{background:{CARD2};color:{WHITE};border:1px solid {BORDER};border-radius:8px;padding:8px;font-size:12px;}}QPushButton:hover{{border-color:{MG};}}")
            b.clicked.connect(lambda _,c=cmd:subprocess.Popen([c],start_new_session=True))
            btns.addWidget(b)
        lay.addLayout(btns)

    def mousePressEvent(self,e):
        if not self.rect().contains(e.pos()):self.close()

def main():
    app=QApplication(sys.argv)
    w=QuickSettings();w.show()
    # Close when clicking outside
    app.installEventFilter(w)
    sys.exit(app.exec())

if __name__=="__main__":main()
