#!/usr/bin/env python3
"""RaynOS App Installer — GUI for .deb, .AppImage, .flatpak, .snap"""
import sys, os, subprocess, threading
from pathlib import Path
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *

MG="#C026D3";DARK="#0F0F0F";CARD="#161616";BORDER="#2A2A2A"
WHITE="#F8F8F8";GREY="#777";GREEN="#22C55E";RED="#EF4444"

class Installer(QDialog):
    progress_sig=pyqtSignal(int,str)
    done_sig=pyqtSignal(bool,str)

    def __init__(self,pkg_path:str,parent=None):
        super().__init__(parent)
        self.pkg=Path(pkg_path)
        self.setWindowTitle(f"Install {self.pkg.name}")
        self.setFixedWidth(460); self.setStyleSheet(f"QDialog{{background:{DARK};color:{WHITE};font-family:'Ubuntu',sans-serif;}}")
        lay=QVBoxLayout(self); lay.setContentsMargins(24,24,24,24); lay.setSpacing(14)

        title=QLabel(f"Installing: {self.pkg.name}")
        title.setStyleSheet(f"color:{MG};font-size:16px;font-weight:bold;")
        ext=self.pkg.suffix.lower()
        info_text={"deb":"Debian package — installs system-wide via dpkg",
                   "appimage":"AppImage — portable app, no install needed",
                   "flatpak":"Flatpak package — installs for current user",
                   "snap":"Snap package — installs via snapd",
                   "sh":"Shell installer — review before running"}.get(ext.lstrip("."),"Unknown format")
        info=QLabel(f"Type: {info_text}\nSize: {self.pkg.stat().st_size/1024/1024:.1f} MB\nLocation: {self.pkg.parent}")
        info.setStyleSheet(f"color:{GREY};font-size:13px;line-height:1.6;")
        self.progress=QProgressBar(); self.progress.setRange(0,0); self.progress.setFixedHeight(8)
        self.progress.setStyleSheet(f"QProgressBar{{background:{CARD};border-radius:4px;border:none;}}QProgressBar::chunk{{background:{MG};border-radius:4px;}}")
        self.progress.hide()
        self.status=QLabel("Ready to install"); self.status.setStyleSheet(f"color:{GREY};font-size:12px;")
        btns=QHBoxLayout()
        cancel=QPushButton("Cancel"); cancel.clicked.connect(self.reject)
        self.install_btn=QPushButton("Install"); self.install_btn.setStyleSheet(f"QPushButton{{background:{MG};color:white;border:none;border-radius:8px;padding:10px 24px;font-size:14px;font-weight:bold;}}QPushButton:hover{{opacity:.9;}}")
        self.install_btn.clicked.connect(self._do_install)
        btns.addWidget(cancel); btns.addStretch(); btns.addWidget(self.install_btn)
        for w in[title,info,self.progress,self.status]: lay.addWidget(w)
        lay.addLayout(btns)
        self.progress_sig.connect(self._on_progress)
        self.done_sig.connect(self._on_done)

    def _do_install(self):
        self.install_btn.setEnabled(False); self.progress.show()
        self.status.setText("Installing...")
        threading.Thread(target=self._install_thread,daemon=True).start()

    def _install_thread(self):
        pkg=self.pkg; ext=pkg.suffix.lower()
        try:
            if ext==".deb":
                r=subprocess.run(["pkexec","dpkg","-i",str(pkg)],capture_output=True,text=True)
                if r.returncode!=0:
                    subprocess.run(["pkexec","apt-get","install","-f","-y"],capture_output=True)
                    r=subprocess.run(["pkexec","dpkg","-i",str(pkg)],capture_output=True,text=True)
                self.done_sig.emit(r.returncode==0, r.stderr or r.stdout)
            elif ext==".appimage":
                dest=Path.home()/"Applications"/pkg.name
                dest.parent.mkdir(exist_ok=True)
                import shutil; shutil.copy2(str(pkg),str(dest)); dest.chmod(0o755)
                self.done_sig.emit(True,f"AppImage saved to {dest}")
            elif ext==".flatpak":
                r=subprocess.run(["flatpak","install","--user","-y",str(pkg)],capture_output=True,text=True)
                self.done_sig.emit(r.returncode==0,r.stderr or r.stdout)
            elif ext==".snap":
                r=subprocess.run(["pkexec","snap","install","--dangerous",str(pkg)],capture_output=True,text=True)
                self.done_sig.emit(r.returncode==0,r.stderr or r.stdout)
            elif ext==".sh":
                r=subprocess.run(["bash",str(pkg)],capture_output=True,text=True)
                self.done_sig.emit(r.returncode==0,r.stderr or r.stdout)
            else:
                self.done_sig.emit(False,"Unsupported file type")
        except Exception as e:
            self.done_sig.emit(False,str(e))

    def _on_progress(self,pct,msg):
        if pct>=0: self.progress.setRange(0,100); self.progress.setValue(pct)
        self.status.setText(msg)

    def _on_done(self,success,msg):
        self.progress.setRange(0,100); self.progress.setValue(100)
        if success:
            self.status.setStyleSheet(f"color:{GREEN};font-size:13px;")
            self.status.setText("Installation complete!")
            self.install_btn.setText("Close"); self.install_btn.setEnabled(True)
            self.install_btn.clicked.disconnect(); self.install_btn.clicked.connect(self.accept)
        else:
            self.status.setStyleSheet(f"color:{RED};font-size:13px;")
            self.status.setText(f"Failed: {msg[:200]}")
            self.install_btn.setText("Close"); self.install_btn.setEnabled(True)
            self.install_btn.clicked.disconnect(); self.install_btn.clicked.connect(self.reject)

def main():
    app=QApplication(sys.argv)
    pkg=sys.argv[1] if len(sys.argv)>1 else None
    if not pkg:
        pkg,_=QFileDialog.getOpenFileName(None,"Select Package","",
            "Packages (*.deb *.AppImage *.appimage *.flatpak *.snap *.sh)")
    if not pkg: sys.exit(0)
    dlg=Installer(pkg); dlg.exec(); sys.exit(0)

if __name__=="__main__": main()
