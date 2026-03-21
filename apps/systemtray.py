#!/usr/bin/env python3
"""RaynOS System Tray - battery, WiFi, volume, Bluetooth icons in taskbar"""
import sys,os,json,subprocess,threading,time
from pathlib import Path
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *

MG="#C026D3";MG_GLO="#E879F9";BLACK="#080808";CARD="#161616";CARD2="#1E1E1E"
BORDER="#2A2A2A";WHITE="#F8F8F8";GREY="#777";GREEN="#22C55E";RED="#EF4444";AM="#F59E0B"

def get_battery():
    try:
        for p in Path("/sys/class/power_supply").iterdir():
            t=(p/"type").read_text().strip()
            if t=="Battery":
                cap=int((p/"capacity").read_text().strip())
                status=(p/"status").read_text().strip()
                return cap,status
    except:pass
    return None,None

def get_wifi():
    try:
        r=subprocess.run(["nmcli","-t","-f","ACTIVE,SSID,SIGNAL","dev","wifi"],capture_output=True,text=True)
        for line in r.stdout.splitlines():
            if line.startswith("yes:"):
                parts=line.split(":")
                return parts[1] if len(parts)>1 else "WiFi",int(parts[2]) if len(parts)>2 else 100
    except:pass
    return None,0

def get_volume():
    try:
        r=subprocess.run(["pactl","get-sink-volume","@DEFAULT_SINK@"],capture_output=True,text=True)
        import re;m=re.search(r"(\d+)%",r.stdout)
        muted=subprocess.run(["pactl","get-sink-mute","@DEFAULT_SINK@"],capture_output=True,text=True)
        return int(m.group(1)) if m else 75,"yes" in muted.stdout
    except:return 75,False

def set_volume(v):
    subprocess.run(["pactl","set-sink-volume","@DEFAULT_SINK@",f"{v}%"],capture_output=True)

def toggle_mute():
    subprocess.run(["pactl","set-sink-mute","@DEFAULT_SINK@","toggle"],capture_output=True)

class TrayPopup(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent,Qt.WindowType.Popup|Qt.WindowType.FramelessWindowHint)
        self.setStyleSheet(f"QWidget{{background:{CARD};color:{WHITE};border:1px solid {BORDER};border-radius:12px;}}QLabel{{background:transparent;}}QSlider::groove:horizontal{{background:{BORDER};height:4px;border-radius:2px;}}QSlider::handle:horizontal{{background:{MG};width:14px;height:14px;border-radius:7px;margin:-5px 0;}}QSlider::sub-page:horizontal{{background:{MG};border-radius:2px;}}")
        self.setFixedWidth(280)
        lay=QVBoxLayout(self);lay.setContentsMargins(16,14,16,14);lay.setSpacing(10)

        # Battery
        self.bat_row=QHBoxLayout()
        self.bat_ico=QLabel("🔋");self.bat_txt=QLabel("Battery: --")
        self.bat_txt.setStyleSheet(f"color:{WHITE};font-size:13px;")
        self.bat_bar=QProgressBar();self.bat_bar.setFixedHeight(6)
        self.bat_bar.setStyleSheet(f"QProgressBar{{background:{BORDER};border-radius:3px;border:none;}}QProgressBar::chunk{{background:{GREEN};border-radius:3px;}}")
        self.bat_row.addWidget(self.bat_ico);self.bat_row.addWidget(self.bat_txt);self.bat_row.addWidget(self.bat_bar)
        lay.addLayout(self.bat_row)

        sep1=QFrame();sep1.setFrameShape(QFrame.Shape.HLine);sep1.setStyleSheet(f"color:{BORDER};");lay.addWidget(sep1)

        # WiFi
        wifi_row=QHBoxLayout()
        self.wifi_ico=QLabel("📶");self.wifi_txt=QLabel("WiFi: --")
        self.wifi_txt.setStyleSheet(f"color:{WHITE};font-size:13px;")
        wifi_btn=QPushButton("Settings")
        wifi_btn.setStyleSheet(f"QPushButton{{background:{CARD2};color:{GREY};border:1px solid {BORDER};border-radius:6px;padding:3px 10px;font-size:11px;}}QPushButton:hover{{color:{WHITE};}}")
        wifi_btn.clicked.connect(lambda:subprocess.Popen(["nm-connection-editor"]))
        wifi_row.addWidget(self.wifi_ico);wifi_row.addWidget(self.wifi_txt,1);wifi_row.addWidget(wifi_btn)
        lay.addLayout(wifi_row)

        sep2=QFrame();sep2.setFrameShape(QFrame.Shape.HLine);sep2.setStyleSheet(f"color:{BORDER};");lay.addWidget(sep2)

        # Volume
        vol_row=QHBoxLayout()
        self.vol_ico=QLabel("🔊");vol_row.addWidget(self.vol_ico)
        self.vol_slider=QSlider(Qt.Orientation.Horizontal);self.vol_slider.setRange(0,100)
        self.vol_slider.valueChanged.connect(set_volume)
        vol_row.addWidget(self.vol_slider)
        self.vol_pct=QLabel("75%");self.vol_pct.setStyleSheet(f"color:{GREY};font-size:12px;min-width:36px;")
        vol_row.addWidget(self.vol_pct)
        mute_btn=QPushButton("Mute");mute_btn.setStyleSheet(f"QPushButton{{background:{CARD2};color:{GREY};border:1px solid {BORDER};border-radius:6px;padding:3px 10px;font-size:11px;}}QPushButton:hover{{color:{WHITE};}}")
        mute_btn.clicked.connect(toggle_mute)
        vol_row.addWidget(mute_btn)
        lay.addLayout(vol_row)
        self.vol_slider.valueChanged.connect(lambda v:self.vol_pct.setText(f"{v}%"))

        sep3=QFrame();sep3.setFrameShape(QFrame.Shape.HLine);sep3.setStyleSheet(f"color:{BORDER};");lay.addWidget(sep3)

        # Quick actions
        qa=QHBoxLayout();qa.setSpacing(6)
        for label,cmd in[("Bluetooth","blueman-manager"),("Display","raynos-settings"),("Power","raynos-powermanager")]:
            b=QPushButton(label)
            b.setStyleSheet(f"QPushButton{{background:{CARD2};color:{WHITE};border:1px solid {BORDER};border-radius:8px;padding:7px;font-size:12px;}}QPushButton:hover{{border-color:{MG};}}")
            b.clicked.connect(lambda _,c=cmd:subprocess.Popen([c],start_new_session=True))
            qa.addWidget(b)
        lay.addLayout(qa)
        self.refresh()

    def refresh(self):
        cap,status=get_battery()
        if cap is not None:
            self.bat_txt.setText(f"Battery: {cap}% {'🔌' if status=='Charging' else ''}")
            self.bat_bar.setValue(cap)
            color=GREEN if cap>20 else AM if cap>10 else RED
            self.bat_bar.setStyleSheet(self.bat_bar.styleSheet().replace("background:{GREEN}",f"background:{color}"))
        else:
            self.bat_txt.setText("No battery");self.bat_bar.setValue(0)
        ssid,sig=get_wifi()
        self.wifi_txt.setText(f"{ssid} ({sig}%)" if ssid else "Not connected")
        vol,muted=get_volume()
        self.vol_slider.blockSignals(True);self.vol_slider.setValue(vol);self.vol_slider.blockSignals(False)
        self.vol_pct.setText(f"{vol}%")
        self.vol_ico.setText("🔇" if muted else "🔊")


class SystemTray(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.Tool|Qt.WindowType.FramelessWindowHint|Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedHeight(48)
        self._popup=None
        lay=QHBoxLayout(self);lay.setContentsMargins(4,0,4,0);lay.setSpacing(6)
        self._bat=QLabel("🔋");self._wifi=QLabel("📶");self._vol=QLabel("🔊")
        self._clk=QLabel()
        for lbl in[self._bat,self._wifi,self._vol]:
            lbl.setStyleSheet("color:rgba(255,255,255,.88);font-size:16px;cursor:pointer;background:transparent;")
            lbl.setCursor(Qt.CursorShape.PointingHandCursor)
            lbl.mousePressEvent=lambda e,l=lbl:self._show_popup(l)
            lay.addWidget(lbl)
        t=QTimer(self);t.timeout.connect(self._refresh);t.start(5000);self._refresh()

    def _refresh(self):
        cap,status=get_battery()
        if cap:
            ico="🔋" if cap>50 else "🪫" if cap>20 else "🔴"
            self._bat.setText(f"{ico} {cap}%")
        else:self._bat.setText("")
        ssid,sig=get_wifi()
        self._wifi.setText("📶" if ssid else "📵")
        vol,muted=get_volume()
        self._vol.setText("🔇" if muted else "🔊")

    def _show_popup(self,_):
        if self._popup and self._popup.isVisible():
            self._popup.hide();return
        self._popup=TrayPopup()
        self._popup.refresh()
        pos=QCursor.pos()
        self._popup.move(pos.x()-140,pos.y()-self._popup.sizeHint().height()-10)
        self._popup.show()

def main():
    app=QApplication(sys.argv)
    w=SystemTray()
    w.show()
    sys.exit(app.exec())

if __name__=="__main__":main()
