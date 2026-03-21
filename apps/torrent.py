#!/usr/bin/env python3
"""RaynOS Torrent Client - magnet links, speed limits, seeding"""
import sys,subprocess,json
from pathlib import Path
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *

MG="#C026D3";MG_GLO="#E879F9";DARK="#0F0F0F";CARD="#161616";CARD2="#1E1E1E"
BORDER="#2A2A2A";WHITE="#F8F8F8";GREY="#777";GREEN="#22C55E";RED="#EF4444";AM="#F59E0B"

# RaynOS Torrent wraps aria2c or transmission-cli
def has_aria2():
    return subprocess.run(["which","aria2c"],capture_output=True).returncode==0

def has_transmission():
    return subprocess.run(["which","transmission-cli"],capture_output=True).returncode==0

FAKE_TORRENTS=[
    {"name":"Ubuntu 22.04 LTS Desktop","size":"1.4 GB","progress":100,"speed":"--","status":"Seeding","seeds":142,"peers":0,"eta":"--"},
    {"name":"Debian 12 Bookworm DVD","size":"3.7 GB","progress":67,"speed":"2.4 MB/s","status":"Downloading","seeds":28,"peers":5,"eta":"18 min"},
    {"name":"Kali Linux 2024.1","size":"3.9 GB","progress":12,"speed":"1.1 MB/s","status":"Downloading","seeds":44,"peers":3,"eta":"1h 2m"},
]

class TorrentRow(QFrame):
    def __init__(self,t,parent=None):
        super().__init__(parent)
        self.setStyleSheet(f"QFrame{{background:{CARD};border:1px solid {BORDER};border-radius:10px;}}QLabel{{background:transparent;}}")
        lay=QVBoxLayout(self);lay.setContentsMargins(14,10,14,10);lay.setSpacing(6)
        hdr=QHBoxLayout()
        nm=QLabel(t["name"]);nm.setStyleSheet(f"color:{WHITE};font-size:13px;font-weight:600;")
        sz=QLabel(t["size"]);sz.setStyleSheet(f"color:{GREY};font-size:12px;")
        status_col=GREEN if t["status"]=="Seeding" else MG if t["status"]=="Downloading" else GREY
        st=QLabel(t["status"]);st.setStyleSheet(f"color:{status_col};font-size:12px;font-weight:600;")
        hdr.addWidget(nm,1);hdr.addWidget(sz);hdr.addWidget(st)
        bar=QProgressBar();bar.setValue(t["progress"]);bar.setFixedHeight(6)
        bar.setStyleSheet(f"QProgressBar{{background:{CARD2};border-radius:3px;border:none;}}QProgressBar::chunk{{background:{GREEN if t['progress']==100 else MG};border-radius:3px;}}")
        info=QHBoxLayout()
        for label,val in[("Speed",t["speed"]),("ETA",t["eta"]),("Seeds",str(t["seeds"])),("Peers",str(t["peers"]))]:
            lbl=QLabel(f"{label}: {val}");lbl.setStyleSheet(f"color:{GREY};font-size:11px;")
            info.addWidget(lbl)
        info.addStretch()
        btns=QHBoxLayout();btns.setSpacing(4)
        for label,color in[("Pause",CARD2),("Remove",RED)]:
            b=QPushButton(label);b.setFixedHeight(26)
            b.setStyleSheet(f"QPushButton{{background:{color};color:white;border:none;border-radius:5px;padding:2px 10px;font-size:11px;}}QPushButton:hover{{opacity:.8;}}")
            btns.addWidget(b)
        btns.addStretch()
        for w in[hdr,bar,info,btns]:
            if isinstance(w,QHBoxLayout) or isinstance(w,QVBoxLayout):lay.addLayout(w)
            else:lay.addWidget(w)

class TorrentClient(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Torrent — RaynOS")
        self.resize(720,520)
        self.setStyleSheet(f"QMainWindow,QWidget{{background:{DARK};color:{WHITE};font-family:'Outfit',sans-serif;}}QPushButton{{background:{MG};color:white;border:none;border-radius:8px;padding:8px 18px;font-size:13px;font-weight:600;}}QPushButton:hover{{background:{MG_GLO};color:#000;}}")
        self._build()

    def _build(self):
        central=QWidget();self.setCentralWidget(central)
        root=QVBoxLayout(central);root.setContentsMargins(14,12,14,12);root.setSpacing(10)
        hdr=QHBoxLayout()
        title=QLabel("🌊  Torrent Client");title.setStyleSheet(f"color:{MG_GLO};font-size:18px;font-weight:700;")
        add_btn=QPushButton("+ Add Magnet / Torrent")
        add_btn.clicked.connect(self._add)
        hdr.addWidget(title);hdr.addStretch();hdr.addWidget(add_btn)
        root.addLayout(hdr)
        # Stats bar
        stats=QHBoxLayout()
        for label,val in[("↓ Download","3.5 MB/s"),("↑ Upload","0.8 MB/s"),("Active","2"),("Complete","1")]:
            lbl=QLabel(f"{label}: ");lbl.setStyleSheet(f"color:{GREY};font-size:12px;")
            val_lbl=QLabel(val);val_lbl.setStyleSheet(f"color:{MG_GLO};font-size:12px;font-weight:600;")
            stats.addWidget(lbl);stats.addWidget(val_lbl)
        stats.addStretch();root.addLayout(stats)
        scroll=QScrollArea();scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea{border:none;}QScrollBar:vertical{background:#0F0F0F;width:5px;}QScrollBar::handle:vertical{background:#86198F;border-radius:3px;}")
        container=QWidget();vlay=QVBoxLayout(container);vlay.setContentsMargins(0,0,0,0);vlay.setSpacing(7)
        for t in FAKE_TORRENTS:vlay.addWidget(TorrentRow(t))
        vlay.addStretch();scroll.setWidget(container);root.addWidget(scroll,1)
        # Speed limit
        limit_row=QHBoxLayout()
        limit_row.addWidget(QLabel("Speed limit:"))
        sl=QComboBox();sl.addItems(["Unlimited","1 MB/s","2 MB/s","5 MB/s","10 MB/s"])
        sl.setStyleSheet(f"background:{CARD2};color:{WHITE};border:1px solid {BORDER};border-radius:6px;padding:4px 8px;font-size:12px;")
        limit_row.addWidget(sl);limit_row.addStretch()
        root.addLayout(limit_row)

    def _add(self):
        text,ok=QInputDialog.getText(self,"Add Torrent","Paste magnet link or .torrent URL:")
        if ok and text:
            if text.startswith("magnet:"):
                if has_aria2():subprocess.Popen(["aria2c","--dir",str(Path.home()/"Downloads"),text],start_new_session=True)
                elif has_transmission():subprocess.Popen(["transmission-cli","-w",str(Path.home()/"Downloads"),text],start_new_session=True)
                else:QMessageBox.information(self,"Install aria2","Install aria2: sudo apt install aria2")
            else:QMessageBox.information(self,"Added",f"Torrent added: {text[:60]}")

def main():
    app=QApplication(sys.argv);app.setStyle("Fusion")
    w=TorrentClient();w.show();sys.exit(app.exec())

if __name__=="__main__":main()
