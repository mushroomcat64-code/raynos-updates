#!/usr/bin/env python3
"""RaynOS Notification Centre - saves all notifications, bell icon in taskbar"""
import sys,os,json,time,subprocess,threading
from pathlib import Path
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *
import dbus,dbus.service,dbus.mainloop.glib
from gi.repository import GLib

MG="#C026D3";MG_GLO="#E879F9";MG_PALE="#3B0748"
DARK="#0F0F0F";CARD="#161616";CARD2="#1E1E1E";BORDER="#2A2A2A"
WHITE="#F8F8F8";GREY="#777"

LOG_FILE=Path.home()/".config"/"raynos"/"notifications.json"

def load_log():
    try:
        if LOG_FILE.exists():return json.loads(LOG_FILE.read_text())
    except:pass
    return []

def save_log(entries):
    LOG_FILE.parent.mkdir(parents=True,exist_ok=True)
    LOG_FILE.write_text(json.dumps(entries[-100:],indent=2))

def add_notif(app,summary,body):
    entries=load_log()
    entries.insert(0,{"app":app,"summary":summary,"body":body,
                      "time":time.strftime("%H:%M"),"date":time.strftime("%Y-%m-%d"),"read":False})
    save_log(entries)

class NotifCard(QFrame):
    def __init__(self,n,parent=None):
        super().__init__(parent)
        self.setStyleSheet(f"QFrame{{background:{'rgba(30,30,30,.5)' if n.get('read') else CARD};border:1px solid {BORDER};border-radius:10px;}}QLabel{{background:transparent;}}")
        lay=QHBoxLayout(self);lay.setContentsMargins(14,10,14,10);lay.setSpacing(10)
        dot=QLabel("●");dot.setStyleSheet(f"color:{'transparent' if n.get('read') else MG};font-size:8px;")
        info=QVBoxLayout();info.setSpacing(2)
        app_lbl=QLabel(n.get("app","RaynOS"));app_lbl.setStyleSheet(f"color:{MG_GLO};font-size:11px;font-weight:600;")
        sum_lbl=QLabel(n.get("summary",""));sum_lbl.setStyleSheet(f"color:{WHITE};font-size:13px;font-weight:600;")
        bod_lbl=QLabel(n.get("body",""));bod_lbl.setStyleSheet(f"color:{GREY};font-size:12px;")
        bod_lbl.setWordWrap(True)
        info.addWidget(app_lbl);info.addWidget(sum_lbl)
        if n.get("body"):info.addWidget(bod_lbl)
        time_lbl=QLabel(n.get("time",""));time_lbl.setStyleSheet(f"color:{GREY};font-size:11px;")
        lay.addWidget(dot);lay.addLayout(info,1);lay.addWidget(time_lbl)

class NotifCentre(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Notifications — RaynOS")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint|Qt.WindowType.Tool)
        self.resize(380,520)
        self.setStyleSheet(f"QWidget{{background:{DARK};color:{WHITE};font-family:'Outfit',sans-serif;}}QScrollArea{{border:none;background:transparent;}}QScrollBar:vertical{{background:{DARK};width:5px;border-radius:3px;}}QScrollBar::handle:vertical{{background:{MG};border-radius:3px;}}")
        self._build()

    def _build(self):
        root=QVBoxLayout(self);root.setContentsMargins(0,0,0,0);root.setSpacing(0)
        hdr=QWidget();hdr.setStyleSheet(f"background:#090909;border-bottom:1px solid {BORDER};")
        hl=QHBoxLayout(hdr);hl.setContentsMargins(16,12,16,12)
        title=QLabel("🔔  Notifications");title.setStyleSheet(f"color:{MG_GLO};font-size:15px;font-weight:700;")
        clear_btn=QPushButton("Clear All");clear_btn.setStyleSheet(f"QPushButton{{background:transparent;color:{GREY};border:none;font-size:12px;}}QPushButton:hover{{color:{WHITE};}}")
        clear_btn.clicked.connect(self._clear_all)
        hl.addWidget(title);hl.addStretch();hl.addWidget(clear_btn)
        root.addWidget(hdr)
        self._scroll=QScrollArea();self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._container=QWidget();self._vlay=QVBoxLayout(self._container)
        self._vlay.setContentsMargins(10,10,10,10);self._vlay.setSpacing(6)
        self._vlay.addStretch()
        self._scroll.setWidget(self._container)
        root.addWidget(self._scroll,1)
        self.refresh()

    def refresh(self):
        while self._vlay.count()>1:
            it=self._vlay.takeAt(0)
            if it.widget():it.widget().deleteLater()
        entries=load_log()
        if not entries:
            lbl=QLabel("No notifications yet");lbl.setStyleSheet(f"color:{GREY};font-size:13px;text-align:center;")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._vlay.insertWidget(0,lbl)
        else:
            for i,n in enumerate(entries[:30]):
                card=NotifCard(n)
                self._vlay.insertWidget(i,card)
        # Mark all as read
        entries=load_log()
        for e in entries:e["read"]=True
        save_log(entries)

    def _clear_all(self):
        save_log([]);self.refresh()

def main():
    app=QApplication(sys.argv)
    w=NotifCentre();w.show();sys.exit(app.exec())

if __name__=="__main__":main()
