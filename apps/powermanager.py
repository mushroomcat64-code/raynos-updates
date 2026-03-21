#!/usr/bin/env python3
"""RaynOS Power Manager - battery percentage, sleep, hibernate, power plans"""
import sys,os,json,subprocess
from pathlib import Path
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *

MG="#C026D3";MG_GLO="#E879F9";MG_PALE="#3B0748"
DARK="#0F0F0F";CARD="#161616";CARD2="#1E1E1E";BORDER="#2A2A2A"
WHITE="#F8F8F8";GREY="#777";GREEN="#22C55E";RED="#EF4444";AM="#F59E0B"

def get_battery_info():
    info={"present":False,"level":0,"status":"Unknown","health":"Good","time_remaining":"--"}
    try:
        for p in Path("/sys/class/power_supply").iterdir():
            if (p/"type").read_text().strip()=="Battery":
                info["present"]=True
                info["level"]=int((p/"capacity").read_text().strip())
                info["status"]=(p/"status").read_text().strip()
                try:
                    full=int((p/"charge_full").read_text().strip())
                    design=int((p/"charge_full_design").read_text().strip())
                    health_pct=int(full/design*100)
                    info["health"]=f"{health_pct}% capacity"
                except:pass
                break
    except:pass
    return info

def set_governor(gov):
    """Set CPU frequency governor."""
    try:
        for cpu in Path("/sys/devices/system/cpu").glob("cpu[0-9]*"):
            govpath=cpu/"cpufreq"/"scaling_governor"
            if govpath.exists():
                subprocess.run(["pkexec","tee",str(govpath)],input=gov.encode(),capture_output=True)
    except:pass

def suspend():
    subprocess.run(["systemctl","suspend"])

def hibernate():
    subprocess.run(["systemctl","hibernate"])

def poweroff():
    subprocess.run(["systemctl","poweroff"])

def reboot():
    subprocess.run(["systemctl","reboot"])

class PowerManager(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Power Manager — RaynOS")
        self.resize(560,480)
        self.setStyleSheet(f"QMainWindow,QWidget{{background:{DARK};color:{WHITE};font-family:'Outfit','Ubuntu',sans-serif;}}QLabel{{background:transparent;}}QPushButton{{background:{CARD};color:{WHITE};border:1px solid {BORDER};border-radius:8px;padding:8px 16px;font-size:13px;}}QPushButton:hover{{border-color:{MG};}}QComboBox{{background:{CARD2};color:{WHITE};border:1px solid {BORDER};border-radius:7px;padding:6px 10px;font-size:13px;}}QSlider::groove:horizontal{{background:{BORDER};height:4px;border-radius:2px;}}QSlider::handle:horizontal{{background:{MG};width:14px;height:14px;border-radius:7px;margin:-5px 0;}}QSlider::sub-page:horizontal{{background:{MG};border-radius:2px;}}")
        self._build()
        self._refresh_battery()
        t=QTimer(self);t.timeout.connect(self._refresh_battery);t.start(10000)

    def _build(self):
        central=QWidget();self.setCentralWidget(central)
        root=QVBoxLayout(central);root.setContentsMargins(20,16,20,16);root.setSpacing(12)

        # Battery card
        bat_card=self._card()
        bc=QVBoxLayout(bat_card);bc.setContentsMargins(16,14,16,14);bc.setSpacing(10)
        hdr=QHBoxLayout()
        self._bat_lbl=QLabel("🔋 Battery")
        self._bat_lbl.setStyleSheet(f"color:{MG_GLO};font-size:15px;font-weight:700;")
        self._bat_pct=QLabel("--")
        self._bat_pct.setStyleSheet(f"color:{WHITE};font-size:22px;font-weight:700;")
        self._bat_status=QLabel("")
        self._bat_status.setStyleSheet(f"color:{GREY};font-size:13px;")
        hdr.addWidget(self._bat_lbl);hdr.addStretch();hdr.addWidget(self._bat_pct)
        bc.addLayout(hdr)
        self._bat_bar=QProgressBar();self._bat_bar.setFixedHeight(10)
        self._bat_bar.setStyleSheet(f"QProgressBar{{background:{CARD2};border-radius:5px;border:none;}}QProgressBar::chunk{{background:{GREEN};border-radius:5px;}}")
        bc.addWidget(self._bat_bar);bc.addWidget(self._bat_status)
        self._bat_health=QLabel("Health: --");self._bat_health.setStyleSheet(f"color:{GREY};font-size:12px;")
        bc.addWidget(self._bat_health)
        root.addWidget(bat_card)

        # Power plan
        plan_card=self._card()
        pc=QVBoxLayout(plan_card);pc.setContentsMargins(16,14,16,14);pc.setSpacing(10)
        plan_lbl=QLabel("⚡ Power Plan");plan_lbl.setStyleSheet(f"color:{MG_GLO};font-size:15px;font-weight:700;")
        pc.addWidget(plan_lbl)
        plans=[("Balanced","ondemand","Recommended for most use"),("Power Saver","powersave","Extends battery life"),("High Performance","performance","Maximum CPU speed")]
        for name,gov,desc in plans:
            row=QHBoxLayout()
            lbl=QLabel(name);lbl.setStyleSheet(f"color:{WHITE};font-size:13px;font-weight:600;")
            desc_lbl=QLabel(desc);desc_lbl.setStyleSheet(f"color:{GREY};font-size:12px;")
            btn=QPushButton("Apply");btn.setFixedWidth(80)
            btn.clicked.connect(lambda _,g=gov:set_governor(g))
            col=QVBoxLayout();col.addWidget(lbl);col.addWidget(desc_lbl)
            row.addLayout(col,1);row.addWidget(btn)
            pc.addLayout(row)
        root.addWidget(plan_card)

        # Sleep settings
        sleep_card=self._card()
        sc=QVBoxLayout(sleep_card);sc.setContentsMargins(16,14,16,14);sc.setSpacing(8)
        sleep_lbl=QLabel("😴 Sleep Settings");sleep_lbl.setStyleSheet(f"color:{MG_GLO};font-size:15px;font-weight:700;")
        sc.addWidget(sleep_lbl)
        for label,val in[("Sleep after","10 minutes"),("Screen off after","5 minutes")]:
            row=QHBoxLayout()
            row.addWidget(QLabel(label))
            cb=QComboBox();cb.addItems(["Never","2 minutes","5 minutes","10 minutes","30 minutes","1 hour"])
            cb.setCurrentText(val);row.addWidget(cb,1)
            sc.addLayout(row)
        root.addWidget(sleep_card)

        # Action buttons
        act=QHBoxLayout()
        for label,fn,color in[("Suspend",suspend,MG),("Hibernate",hibernate,CARD),("Reboot",reboot,CARD),("Power Off",poweroff,RED)]:
            b=QPushButton(label)
            b.setStyleSheet(f"QPushButton{{background:{color};color:{'white' if color!=CARD else WHITE};border:{'none' if color==MG or color==RED else f'1px solid {BORDER}'};border-radius:9px;padding:10px;font-size:13px;font-weight:600;}}QPushButton:hover{{opacity:.85;}}")
            b.clicked.connect(fn);act.addWidget(b)
        root.addLayout(act)

    def _card(self):
        f=QFrame();f.setStyleSheet(f"QFrame{{background:{CARD};border:1px solid {BORDER};border-radius:12px;}}");return f

    def _refresh_battery(self):
        info=get_battery_info()
        if info["present"]:
            lvl=info["level"]
            color=GREEN if lvl>20 else AM if lvl>10 else RED
            self._bat_pct.setText(f"{lvl}%")
            self._bat_bar.setValue(lvl)
            self._bat_bar.setStyleSheet(self._bat_bar.styleSheet().replace(GREEN,color).replace(AM,color).replace(RED,color).replace(CARD2,CARD2))
            self._bat_status.setText(f"Status: {info['status']}")
            self._bat_health.setText(f"Health: {info['health']}")
        else:
            self._bat_pct.setText("No battery")
            self._bat_status.setText("Desktop or Pi without battery")
            self._bat_bar.setValue(0)

def main():
    app=QApplication(sys.argv);app.setStyle("Fusion")
    w=PowerManager();w.show();sys.exit(app.exec())

if __name__=="__main__":main()
