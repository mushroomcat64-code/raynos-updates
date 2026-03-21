#!/usr/bin/env python3
"""RaynOS Bottles/Wine Launcher - run Windows apps on RaynOS"""
import sys,subprocess
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *

MG="#C026D3";MG_GLO="#E879F9";DARK="#0F0F0F";CARD="#161616";BORDER="#2A2A2A";WHITE="#F8F8F8";GREY="#777"

def has_bottles():return subprocess.run(["which","bottles"],capture_output=True).returncode==0
def has_wine():return subprocess.run(["which","wine"],capture_output=True).returncode==0
def install_bottles():subprocess.Popen(["flatpak","install","-y","--user","flathub","com.usebottles.bottles"],start_new_session=True)

class BottlesLauncher(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Windows App Compatibility — RaynOS")
        self.resize(520,380)
        self.setStyleSheet(f"QMainWindow,QWidget{{background:{DARK};color:{WHITE};font-family:'Outfit',sans-serif;}}QPushButton{{background:{MG};color:white;border:none;border-radius:9px;padding:10px 24px;font-size:14px;font-weight:700;}}QPushButton:hover{{background:{MG_GLO};color:#000;}}")
        self._build()

    def _build(self):
        central=QWidget();self.setCentralWidget(central)
        root=QVBoxLayout(central);root.setContentsMargins(24,20,24,20);root.setSpacing(14)
        title=QLabel("🍷  Windows App Compatibility");title.setStyleSheet(f"color:{MG_GLO};font-size:18px;font-weight:700;")
        desc=QLabel("Run Windows applications on RaynOS using Bottles (Wine frontend).\n\nBottles creates isolated containers for Windows software so they don't\naffect your system. Install once, then add any Windows .exe file.")
        desc.setStyleSheet(f"color:{GREY};font-size:13px;line-height:1.6;");desc.setWordWrap(True)
        root.addWidget(title);root.addWidget(desc)
        if has_bottles():
            btn=QPushButton("▶  Open Bottles");btn.clicked.connect(lambda:subprocess.Popen(["bottles"],start_new_session=True))
        elif has_wine():
            btn=QPushButton("Open with Wine directly");btn.clicked.connect(self._wine_open)
        else:
            btn=QPushButton("Install Bottles via Flatpak");btn.clicked.connect(install_bottles)
        note=QLabel("Note: Not all Windows apps work. Games generally run better through Steam (Proton).\nCheck WineHQ AppDB for compatibility: appdb.winehq.org")
        note.setStyleSheet(f"color:{GREY};font-size:12px;");note.setWordWrap(True)
        root.addWidget(btn);root.addWidget(note);root.addStretch()

    def _wine_open(self):
        f,_=QFileDialog.getOpenFileName(self,"Select Windows .exe","",".exe Files (*.exe *.EXE)")
        if f:subprocess.Popen(["wine",f],start_new_session=True)

def main():
    app=QApplication(sys.argv);app.setStyle("Fusion")
    w=BottlesLauncher();w.show();sys.exit(app.exec())

if __name__=="__main__":main()
