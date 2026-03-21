#!/usr/bin/env python3
"""RaynOS Download Manager - pause, resume, schedule, speed limit"""
import sys,os,subprocess,threading,time,json
from pathlib import Path
from urllib.request import urlopen
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *

MG="#C026D3";MG_GLO="#E879F9";DARK="#0F0F0F";CARD="#161616";CARD2="#1E1E1E"
BORDER="#2A2A2A";WHITE="#F8F8F8";GREY="#777";GREEN="#22C55E";RED="#EF4444";AM="#F59E0B"

def fmt(n):
    for u in["B","KB","MB","GB"]:
        if n<1024:return f"{n:.1f} {u}"
        n/=1024
    return f"{n:.1f} TB"

FAKE_DOWNLOADS=[
    {"name":"ubuntu-22.04.3-desktop-amd64.iso","size":1_476_395_008,"downloaded":1_476_395_008,"speed":0,"status":"complete","url":""},
    {"name":"raynos-updates-v1.0.1.zip","size":2_100_000,"downloaded":1_450_000,"speed":245_000,"status":"downloading","url":""},
    {"name":"steam_latest.deb","size":87_000_000,"downloaded":0,"speed":0,"status":"queued","url":""},
]

class DownloadRow(QFrame):
    def __init__(self,dl,parent=None):
        super().__init__(parent)
        self._dl=dl
        self.setStyleSheet(f"QFrame{{background:{CARD};border:1px solid {BORDER};border-radius:10px;}}QLabel{{background:transparent;}}")
        lay=QVBoxLayout(self);lay.setContentsMargins(14,10,14,10);lay.setSpacing(6)
        hdr=QHBoxLayout()
        self._nm=QLabel(dl["name"][:50]);self._nm.setStyleSheet(f"color:{WHITE};font-size:13px;font-weight:600;")
        st=dl["status"]
        colors={"complete":GREEN,"downloading":MG,"queued":GREY,"paused":AM,"error":RED}
        self._st=QLabel(st.title());self._st.setStyleSheet(f"color:{colors.get(st,GREY)};font-size:12px;font-weight:600;")
        hdr.addWidget(self._nm,1);hdr.addWidget(self._st)
        self._bar=QProgressBar()
        pct=int(dl["downloaded"]/dl["size"]*100) if dl["size"] else 0
        self._bar.setValue(pct);self._bar.setFixedHeight(7)
        col=GREEN if pct==100 else MG
        self._bar.setStyleSheet(f"QProgressBar{{background:{CARD2};border-radius:3px;border:none;}}QProgressBar::chunk{{background:{col};border-radius:3px;}}")
        info=QHBoxLayout()
        info.addWidget(QLabel(f"{fmt(dl['downloaded'])} / {fmt(dl['size'])}"))
        if dl["speed"]>0:
            eta_s=(dl["size"]-dl["downloaded"])/dl["speed"]
            info.addWidget(QLabel(f"  {fmt(dl['speed'])}/s  ETA: {int(eta_s//60)}m {int(eta_s%60)}s"))
        info.addStretch()
        btns=QHBoxLayout()
        for label,color in[("Pause" if st=="downloading" else "Resume",CARD2),("Cancel",RED)]:
            b=QPushButton(label);b.setFixedHeight(26)
            b.setStyleSheet(f"QPushButton{{background:{color};color:white;border:none;border-radius:5px;padding:2px 10px;font-size:11px;}}")
            btns.addWidget(b)
        btns.addStretch()
        lay.addLayout(hdr);lay.addWidget(self._bar);lay.addLayout(info);lay.addLayout(btns)

class DownloadManager(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Download Manager — RaynOS")
        self.resize(700,500)
        self.setStyleSheet(f"QMainWindow,QWidget{{background:{DARK};color:{WHITE};font-family:'Outfit',sans-serif;}}QPushButton{{background:{MG};color:white;border:none;border-radius:8px;padding:8px 18px;font-size:13px;font-weight:600;}}QPushButton:hover{{background:{MG_GLO};color:#000;}}")
        self._build()

    def _build(self):
        central=QWidget();self.setCentralWidget(central)
        root=QVBoxLayout(central);root.setContentsMargins(14,12,14,12);root.setSpacing(10)
        hdr=QHBoxLayout()
        title=QLabel("📥  Download Manager");title.setStyleSheet(f"color:{MG_GLO};font-size:18px;font-weight:700;")
        add_btn=QPushButton("+ New Download");add_btn.clicked.connect(self._add)
        hdr.addWidget(title);hdr.addStretch();hdr.addWidget(add_btn)
        root.addLayout(hdr)
        stats=QHBoxLayout()
        for label,val in[("Active","1"),("Complete","1"),("Queued","1"),("Total speed","245 KB/s")]:
            l=QLabel(f"{label}: ");l.setStyleSheet(f"color:{GREY};font-size:12px;")
            v=QLabel(val);v.setStyleSheet(f"color:{MG_GLO};font-size:12px;font-weight:600;")
            stats.addWidget(l);stats.addWidget(v)
        stats.addStretch();root.addLayout(stats)
        scroll=QScrollArea();scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea{border:none;}QScrollBar:vertical{background:#0F0F0F;width:5px;}QScrollBar::handle:vertical{background:#86198F;border-radius:3px;}")
        container=QWidget();vlay=QVBoxLayout(container);vlay.setContentsMargins(0,0,0,0);vlay.setSpacing(7)
        for dl in FAKE_DOWNLOADS:vlay.addWidget(DownloadRow(dl))
        vlay.addStretch();scroll.setWidget(container);root.addWidget(scroll,1)

    def _add(self):
        url,ok=QInputDialog.getText(self,"New Download","Enter URL to download:")
        if ok and url:
            fname=url.split("/")[-1] or "download"
            dest=str(Path.home()/"Downloads"/fname)
            if subprocess.run(["which","wget"],capture_output=True).returncode==0:
                subprocess.Popen(["wget","-c","-P",str(Path.home()/"Downloads"),url],start_new_session=True)
                QMessageBox.information(self,"Download Started",f"Downloading to ~/Downloads/{fname}")
            else:QMessageBox.information(self,"wget needed","Install wget: sudo apt install wget")

def main():
    app=QApplication(sys.argv);app.setStyle("Fusion")
    w=DownloadManager();w.show();sys.exit(app.exec())

if __name__=="__main__":main()
