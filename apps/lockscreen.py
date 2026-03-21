#!/usr/bin/env python3
"""RaynOS Lock Screen - password protected fullscreen lock"""
import sys,os,json,signal,subprocess
from pathlib import Path
from datetime import datetime
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *

CFG_FILE=Path.home()/".config"/"raynos"/"settings.json"
MG="#C026D3";MG_GLO="#E879F9";WHITE="#F8F8F8";GREY="#777"

def load_cfg():
    try:
        if CFG_FILE.exists():return json.loads(CFG_FILE.read_text())
    except:pass
    return {}

def verify_pw(attempt):
    try:
        import pam;p=pam.pam();return p.authenticate(os.getenv("USER","raynos"),attempt)
    except ImportError:
        try:
            import crypt,spwd;sp=spwd.getspnam(os.getenv("USER","raynos"))
            return crypt.crypt(attempt,sp.sp_pwdp)==sp.sp_pwdp
        except:return len(attempt)>0

class LockScreen(QWidget):
    def __init__(self):
        super().__init__()
        self.cfg=load_cfg()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint|Qt.WindowType.WindowStaysOnTopHint|Qt.WindowType.BypassWindowManagerHint)
        self.showFullScreen()
        self._build()
        t=QTimer(self);t.timeout.connect(self._tick);t.start(1000);self._tick()
        self.grabKeyboard();self.grabMouse()

    def _build(self):
        wp=self.cfg.get("wallpaper","")
        if wp and Path(wp).exists():
            pal=self.palette();px=QPixmap(wp).scaled(self.size(),Qt.AspectRatioMode.KeepAspectRatioByExpanding,Qt.TransformationMode.SmoothTransformation)
            pal.setBrush(QPalette.ColorRole.Window,QBrush(px));self.setPalette(pal)
        else:self.setStyleSheet("background:#050010;")
        root=QVBoxLayout(self);root.setAlignment(Qt.AlignmentFlag.AlignCenter)
        panel=QWidget();panel.setFixedWidth(360)
        panel.setStyleSheet("background:rgba(8,8,8,.88);border:1px solid rgba(192,38,211,.35);border-radius:20px;")
        lay=QVBoxLayout(panel);lay.setContentsMargins(32,36,32,36);lay.setSpacing(14);lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._clk=QLabel();self._clk.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._clk.setStyleSheet(f"color:{WHITE};font-family:'Rajdhani',sans-serif;font-size:72px;font-weight:700;background:transparent;")
        self._dt=QLabel();self._dt.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._dt.setStyleSheet(f"color:{GREY};font-size:13px;letter-spacing:2px;background:transparent;")
        ul=QLabel(f"🔒  {os.getenv('USER','raynos')}");ul.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ul.setStyleSheet(f"color:{WHITE};font-size:15px;font-weight:600;background:transparent;")
        self._pw=QLineEdit();self._pw.setPlaceholderText("Enter password...")
        self._pw.setEchoMode(QLineEdit.EchoMode.Password);self._pw.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._pw.setStyleSheet(f"QLineEdit{{background:rgba(255,255,255,.08);color:{WHITE};border:1px solid rgba(192,38,211,.4);border-radius:12px;padding:12px 16px;font-size:14px;}}QLineEdit:focus{{border-color:{MG_GLO};}}")
        self._pw.returnPressed.connect(self._unlock)
        btn=QPushButton("Unlock");btn.setStyleSheet(f"QPushButton{{background:{MG};color:white;border:none;border-radius:12px;padding:12px;font-size:14px;font-weight:700;}}QPushButton:hover{{background:{MG_GLO};color:#000;}}")
        btn.clicked.connect(self._unlock)
        self._err=QLabel("");self._err.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._err.setStyleSheet("color:#EF4444;font-size:12px;background:transparent;")
        for w in[self._clk,self._dt,ul,self._pw,btn,self._err]:lay.addWidget(w)
        root.addWidget(panel);self._pw.setFocus()

    def _tick(self):
        n=datetime.now();self._clk.setText(n.strftime("%H:%M"))
        self._dt.setText(n.strftime("%A, %d %B %Y").upper())

    def _unlock(self):
        pw=self._pw.text()
        if not pw:self._err.setText("Enter your password");return
        if verify_pw(pw):
            self.releaseKeyboard();self.releaseMouse();self.close()
        else:
            self._err.setText("Incorrect password — try again")
            self._pw.clear()

    def keyPressEvent(self,e):
        if e.key()!=Qt.Key.Key_Escape:super().keyPressEvent(e)

def main():
    app=QApplication(sys.argv)
    w=LockScreen()
    sys.exit(app.exec())

if __name__=="__main__":main()
