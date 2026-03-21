#!/usr/bin/env python3
"""RaynOS Storage Sense - auto-clean temp files, apt cache, old logs"""
import sys,os,shutil,subprocess,threading
from pathlib import Path
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *

MG="#C026D3";MG_GLO="#E879F9";DARK="#0F0F0F";CARD="#161616";CARD2="#1E1E1E"
BORDER="#2A2A2A";WHITE="#F8F8F8";GREY="#777";GREEN="#22C55E";RED="#EF4444"

def fmt(n):
    for u in["B","KB","MB","GB"]:
        if n<1024:return f"{n:.1f} {u}"
        n/=1024
    return f"{n:.1f} TB"

def dir_size(path):
    try:return sum(f.stat().st_size for f in Path(path).rglob("*") if f.is_file())
    except:return 0

CLEAN_TARGETS=[
    {"name":"Temporary files","path":"/tmp","desc":"System temp files — safe to remove","auto":True},
    {"name":"apt package cache","path":"/var/cache/apt/archives","desc":"Downloaded .deb files after install","auto":True},
    {"name":"Thumbnail cache","path":str(Path.home()/".cache"/"thumbnails"),"desc":"Image previews — rebuilt automatically","auto":True},
    {"name":"User cache","path":str(Path.home()/".cache"),"desc":"Application cache files","auto":False},
    {"name":"Journal logs","path":"/var/log/journal","desc":"System logs older than 7 days","auto":True},
    {"name":"Trash","path":str(Path.home()/".local"/"share"/"Trash"/"files"),"desc":"Items in the Recycle Bin","auto":False},
    {"name":"pip cache","path":str(Path.home()/".cache"/"pip"),"desc":"Python package download cache","auto":True},
    {"name":"flatpak unused","path":"flatpak","desc":"Unused Flatpak runtimes","auto":False},
]

class CleanRow(QFrame):
    def __init__(self,item,parent=None):
        super().__init__(parent)
        self.item=item;self._checked=item["auto"]
        self.setStyleSheet(f"QFrame{{background:{CARD};border:1px solid {BORDER};border-radius:9px;}}QLabel{{background:transparent;}}")
        lay=QHBoxLayout(self);lay.setContentsMargins(14,10,14,10);lay.setSpacing(10)
        self._cb=QCheckBox();self._cb.setChecked(self._checked)
        self._cb.setStyleSheet("QCheckBox::indicator{width:18px;height:18px;border-radius:4px;border:2px solid #444;background:#1E1E1E;}QCheckBox::indicator:checked{background:#C026D3;border-color:#C026D3;}")
        info=QVBoxLayout();info.setSpacing(2)
        nm=QLabel(item["name"]);nm.setStyleSheet(f"color:{WHITE};font-size:13px;font-weight:600;")
        desc=QLabel(item["desc"]);desc.setStyleSheet(f"color:{GREY};font-size:12px;")
        info.addWidget(nm);info.addWidget(desc)
        self._size=QLabel("Calculating...");self._size.setStyleSheet(f"color:{MG_GLO};font-size:13px;font-weight:600;")
        lay.addWidget(self._cb);lay.addLayout(info,1);lay.addWidget(self._size)

    def set_size(self,s):self._size.setText(fmt(s) if s>0 else "Empty")
    def is_checked(self):return self._cb.isChecked()

class StorageSense(QMainWindow):
    size_sig=pyqtSignal(int,int)
    clean_done=pyqtSignal(int)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Storage Sense — RaynOS")
        self.resize(600,520)
        self.setStyleSheet(f"QMainWindow,QWidget{{background:{DARK};color:{WHITE};font-family:'Outfit',sans-serif;}}QPushButton{{background:{MG};color:white;border:none;border-radius:9px;padding:10px 24px;font-size:14px;font-weight:700;}}QPushButton:hover{{background:{MG_GLO};color:#000;}}QPushButton:disabled{{background:{CARD};color:{GREY};}}")
        self.size_sig.connect(self._on_size)
        self.clean_done.connect(self._on_clean_done)
        self._build()
        self._calc_sizes()

    def _build(self):
        central=QWidget();self.setCentralWidget(central)
        root=QVBoxLayout(central);root.setContentsMargins(16,14,16,14);root.setSpacing(10)
        hdr=QHBoxLayout()
        title=QLabel("🧹  Storage Sense");title.setStyleSheet(f"color:{MG_GLO};font-size:18px;font-weight:700;")
        self._total_lbl=QLabel("Calculating space to reclaim...");self._total_lbl.setStyleSheet(f"color:{GREY};font-size:13px;")
        hdr.addWidget(title);hdr.addStretch();hdr.addWidget(self._total_lbl)
        root.addLayout(hdr)
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea{border:none;background:transparent;}QScrollBar:vertical{background:#0F0F0F;width:5px;border-radius:3px;}QScrollBar::handle:vertical{background:#86198F;border-radius:3px;}")
        container=QWidget();vlay=QVBoxLayout(container);vlay.setContentsMargins(0,0,0,0);vlay.setSpacing(7)
        self._rows=[]
        for item in CLEAN_TARGETS:
            row=CleanRow(item);self._rows.append(row);vlay.addWidget(row)
        vlay.addStretch();scroll.setWidget(container);root.addWidget(scroll,1)
        self._prog=QProgressBar();self._prog.setFixedHeight(8);self._prog.hide()
        self._prog.setStyleSheet(f"QProgressBar{{background:{CARD2};border-radius:4px;border:none;}}QProgressBar::chunk{{background:{MG};border-radius:4px;}}")
        root.addWidget(self._prog)
        self._btn=QPushButton("🧹  Clean Selected Items");self._btn.clicked.connect(self._clean)
        root.addWidget(self._btn)
        self._sizes={}

    def _calc_sizes(self):
        def run():
            for i,item in enumerate(CLEAN_TARGETS):
                if item["path"]=="flatpak":
                    try:
                        r=subprocess.run(["flatpak","list","--unused","--columns=size"],capture_output=True,text=True)
                        self.size_sig.emit(i,0)
                    except:self.size_sig.emit(i,0)
                else:
                    s=dir_size(item["path"])
                    self.size_sig.emit(i,s)
        threading.Thread(target=run,daemon=True).start()

    def _on_size(self,i,s):
        self._rows[i].set_size(s);self._sizes[i]=s
        total=sum(self._sizes.get(j,0) for j,row in enumerate(self._rows) if row.is_checked())
        self._total_lbl.setText(f"Can reclaim: {fmt(total)}")

    def _clean(self):
        self._btn.setEnabled(False);self._prog.show();self._prog.setValue(0)
        selected=[(i,self._rows[i]) for i in range(len(self._rows)) if self._rows[i].is_checked()]
        def run():
            freed=0
            for idx,(i,row) in enumerate(selected):
                item=CLEAN_TARGETS[i]
                try:
                    if item["path"]=="flatpak":
                        subprocess.run(["flatpak","uninstall","--unused","-y"],capture_output=True)
                    elif item["name"]=="Journal logs":
                        subprocess.run(["pkexec","journalctl","--vacuum-time=7d"],capture_output=True)
                    elif item["name"]=="apt package cache":
                        subprocess.run(["pkexec","apt-get","clean"],capture_output=True)
                    else:
                        p=Path(item["path"])
                        if p.exists():
                            for f in p.iterdir():
                                try:
                                    if f.is_file():f.unlink()
                                    elif f.is_dir():shutil.rmtree(f)
                                    freed+=self._sizes.get(i,0)//max(1,len(list(p.iterdir())))
                                except:pass
                except:pass
            self.clean_done.emit(freed)
        threading.Thread(target=run,daemon=True).start()

    def _on_clean_done(self,freed):
        self._btn.setEnabled(True);self._prog.hide()
        QMessageBox.information(self,"Storage Sense","Cleanup complete! Reclaimed space will be reflected on next disk check.")
        self._calc_sizes()

def main():
    app=QApplication(sys.argv);app.setStyle("Fusion")
    w=StorageSense();w.show();sys.exit(app.exec())

if __name__=="__main__":main()
