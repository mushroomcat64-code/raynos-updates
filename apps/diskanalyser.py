#!/usr/bin/env python3
"""RaynOS Disk Analyser - visual treemap of what is filling your drive"""
import sys,os,subprocess,threading,math
from pathlib import Path
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *

MG="#C026D3";MG_GLO="#E879F9";DARK="#0F0F0F";CARD="#161616"
BORDER="#2A2A2A";WHITE="#F8F8F8";GREY="#777";RED="#EF4444"

COLORS=["#C026D3","#7C3AED","#2563EB","#059669","#D97706","#DC2626","#DB2777","#0891B2","#65A30D","#9333EA"]

def fmt(n):
    for u in["B","KB","MB","GB","TB"]:
        if n<1024:return f"{n:.1f} {u}"
        n/=1024
    return f"{n:.1f} PB"

def scan_dir(path,depth=0,max_depth=3):
    total=0;children=[]
    try:
        for item in sorted(Path(path).iterdir()):
            if item.name.startswith(".") and depth==0:continue
            try:
                if item.is_file():
                    s=item.stat().st_size;total+=s
                    children.append({"name":item.name,"size":s,"path":str(item),"children":[]})
                elif item.is_dir() and depth<max_depth:
                    sub=scan_dir(str(item),depth+1,max_depth)
                    total+=sub["size"];children.append(sub)
            except:pass
    except:pass
    children.sort(key=lambda x:x["size"],reverse=True)
    return {"name":Path(path).name,"path":str(path),"size":total,"children":children[:20]}

class TreemapWidget(QWidget):
    item_clicked=pyqtSignal(dict)
    def __init__(self,parent=None):
        super().__init__(parent)
        self._data=None;self._rects=[]
        self.setMinimumHeight(300)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_data(self,data):self._data=data;self._rects=[];self.update()

    def paintEvent(self,_):
        if not self._data:return
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(),QColor(CARD))
        self._rects=[]
        self._draw(p,self._data.get("children",[]),QRect(2,2,self.width()-4,self.height()-4),0)
        p.end()

    def _draw(self,p,items,rect,depth):
        if not items or rect.width()<4 or rect.height()<4:return
        total=sum(i["size"] for i in items)
        if total==0:return
        x,y,w,h=rect.x(),rect.y(),rect.width(),rect.height()
        horiz=w>=h
        pos=x if horiz else y
        for i,item in enumerate(items):
            ratio=item["size"]/total
            if horiz:
                sw=int(w*ratio) if i<len(items)-1 else x+w-pos
                r=QRect(pos,y,sw,h)
                pos+=sw
            else:
                sh=int(h*ratio) if i<len(items)-1 else y+h-pos
                r=QRect(x,pos,w,sh)
                pos+=sh
            if r.width()<2 or r.height()<2:continue
            col=QColor(COLORS[depth%len(COLORS)])
            col.setAlpha(180-depth*30)
            p.fillRect(r,col)
            p.setPen(QColor(DARK));p.drawRect(r)
            if r.width()>60 and r.height()>30:
                p.setPen(QColor(WHITE))
                fnt=p.font();fnt.setPointSize(max(7,10-depth));p.setFont(fnt)
                name=item["name"][:20]
                p.drawText(r.adjusted(3,3,-3,-3),Qt.AlignmentFlag.AlignTop|Qt.AlignmentFlag.AlignLeft,name)
                if r.height()>50:
                    p.setPen(QColor(GREY))
                    fnt.setPointSize(max(6,8-depth));p.setFont(fnt)
                    p.drawText(r.adjusted(3,18,-3,-3),Qt.AlignmentFlag.AlignTop|Qt.AlignmentFlag.AlignLeft,fmt(item["size"]))
            self._rects.append((r,item))
            if item.get("children") and r.width()>30 and r.height()>30:
                self._draw(p,item["children"],r.adjusted(1,1,-1,-1),depth+1)

    def mousePressEvent(self,e):
        for r,item in reversed(self._rects):
            if r.contains(e.pos()):self.item_clicked.emit(item);return

class DiskAnalyser(QMainWindow):
    scan_done=pyqtSignal(dict)
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Disk Analyser — RaynOS")
        self.resize(800,580)
        self.setStyleSheet(f"QMainWindow,QWidget{{background:{DARK};color:{WHITE};font-family:'Outfit',sans-serif;}}QPushButton{{background:{MG};color:white;border:none;border-radius:8px;padding:8px 18px;font-size:13px;font-weight:600;}}QPushButton:hover{{background:{MG_GLO};color:#000;}}QPushButton:disabled{{background:{CARD};color:{GREY};}}")
        self.scan_done.connect(self._on_scan_done)
        self._build()

    def _build(self):
        central=QWidget();self.setCentralWidget(central)
        root=QVBoxLayout(central);root.setContentsMargins(14,12,14,12);root.setSpacing(10)
        hdr=QHBoxLayout()
        title=QLabel("💾  Disk Analyser");title.setStyleSheet(f"color:{MG_GLO};font-size:18px;font-weight:700;")
        self._path=QLineEdit(str(Path.home()))
        self._path.setStyleSheet(f"background:{CARD};color:{WHITE};border:1px solid {BORDER};border-radius:7px;padding:6px 12px;font-size:13px;")
        self._scan_btn=QPushButton("Scan");self._scan_btn.clicked.connect(self._scan)
        hdr.addWidget(title);hdr.addWidget(self._path,1);hdr.addWidget(self._scan_btn)
        root.addLayout(hdr)
        # Stats bar
        self._stats=QLabel("Click Scan to analyse a folder");self._stats.setStyleSheet(f"color:{GREY};font-size:12px;")
        root.addWidget(self._stats)
        # Treemap
        self._treemap=TreemapWidget()
        self._treemap.item_clicked.connect(self._on_click)
        root.addWidget(self._treemap,1)
        # Details
        self._detail=QLabel("")
        self._detail.setStyleSheet(f"color:{GREY};font-size:12px;")
        root.addWidget(self._detail)

    def _scan(self):
        path=self._path.text()
        if not Path(path).exists():return
        self._scan_btn.setEnabled(False)
        self._stats.setText(f"Scanning {path}...")
        threading.Thread(target=lambda:self.scan_done.emit(scan_dir(path)),daemon=True).start()

    def _on_scan_done(self,data):
        self._scan_btn.setEnabled(True)
        self._treemap.set_data(data)
        self._stats.setText(f"Total: {fmt(data['size'])}  —  {len(data.get('children',[]))} items shown")

    def _on_click(self,item):
        self._detail.setText(f"📁 {item['path']}  —  {fmt(item['size'])}")
        if QMessageBox.question(self,"Open folder?",f"Open {item['path']} in Files?",QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes:
            import subprocess;subprocess.Popen(["raynos-filemanager"])

def main():
    app=QApplication(sys.argv);app.setStyle("Fusion")
    w=DiskAnalyser();w.show();sys.exit(app.exec())

if __name__=="__main__":main()
