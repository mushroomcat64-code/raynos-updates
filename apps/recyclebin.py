#!/usr/bin/env python3
"""RaynOS Recycle Bin - deleted files go here, restore or permanently delete"""
import sys,os,shutil,json,time
from pathlib import Path
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *

MG="#C026D3";MG_GLO="#E879F9";DARK="#0F0F0F";CARD="#161616";CARD2="#1E1E1E"
BORDER="#2A2A2A";WHITE="#F8F8F8";GREY="#777";RED="#EF4444"

TRASH_DIR=Path.home()/".local"/"share"/"Trash"
TRASH_FILES=TRASH_DIR/"files"
TRASH_INFO=TRASH_DIR/"info"

def get_trash_items():
    items=[]
    if not TRASH_FILES.exists():return items
    for f in TRASH_FILES.iterdir():
        info_file=TRASH_INFO/(f.name+".trashinfo")
        orig="Unknown";deleted=time.strftime("%Y-%m-%d")
        if info_file.exists():
            try:
                for line in info_file.read_text().splitlines():
                    if line.startswith("Path="):orig=line[5:]
                    if line.startswith("DeletionDate="):deleted=line[13:][:10]
            except:pass
        size=f.stat().st_size if f.is_file() else sum(ff.stat().st_size for ff in f.rglob("*") if ff.is_file())
        items.append({"name":f.name,"original":orig,"deleted":deleted,
                      "size":_fmt(size),"path":str(f),"info":str(info_file)})
    return sorted(items,key=lambda x:x["deleted"],reverse=True)

def _fmt(n):
    for u in["B","KB","MB","GB"]:
        if n<1024:return f"{n:.1f} {u}"
        n/=1024
    return f"{n:.1f} TB"

def restore_item(item):
    src=Path(item["path"])
    dst=Path(item["original"])
    dst.parent.mkdir(parents=True,exist_ok=True)
    shutil.move(str(src),str(dst))
    info=Path(item["info"])
    if info.exists():info.unlink()

def delete_permanently(item):
    p=Path(item["path"])
    if p.is_dir():shutil.rmtree(p)
    elif p.exists():p.unlink()
    info=Path(item["info"])
    if info.exists():info.unlink()

def empty_trash():
    if TRASH_FILES.exists():shutil.rmtree(TRASH_FILES);TRASH_FILES.mkdir()
    if TRASH_INFO.exists():shutil.rmtree(TRASH_INFO);TRASH_INFO.mkdir()

class RecycleBin(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Recycle Bin — RaynOS")
        self.resize(680,460)
        self.setStyleSheet(f"QMainWindow,QWidget{{background:{DARK};color:{WHITE};font-family:'Outfit',sans-serif;}}QTableWidget{{background:{CARD};color:{WHITE};border:none;gridline-color:{BORDER};font-size:13px;}}QTableWidget::item{{padding:6px;}}QTableWidget::item:selected{{background:{MG};}}QHeaderView::section{{background:{CARD2};color:{GREY};border:none;padding:6px 10px;font-size:12px;border-bottom:1px solid {BORDER};}}QPushButton{{background:{CARD};color:{WHITE};border:1px solid {BORDER};border-radius:7px;padding:7px 14px;font-size:12px;}}QPushButton:hover{{border-color:{MG};}}")
        self._build()
        self._load()

    def _build(self):
        central=QWidget();self.setCentralWidget(central)
        root=QVBoxLayout(central);root.setContentsMargins(16,12,16,12);root.setSpacing(10)
        # Header
        hdr=QHBoxLayout()
        title=QLabel("🗑️  Recycle Bin");title.setStyleSheet(f"color:{MG_GLO};font-size:18px;font-weight:700;")
        self._count=QLabel("");self._count.setStyleSheet(f"color:{GREY};font-size:13px;")
        empty_btn=QPushButton("Empty Recycle Bin")
        empty_btn.setStyleSheet(f"QPushButton{{background:{RED};color:white;border:none;border-radius:7px;padding:7px 14px;font-size:12px;font-weight:600;}}QPushButton:hover{{opacity:.85;}}")
        empty_btn.clicked.connect(self._empty)
        hdr.addWidget(title);hdr.addWidget(self._count);hdr.addStretch();hdr.addWidget(empty_btn)
        root.addLayout(hdr)
        # Table
        self._table=QTableWidget()
        self._table.setColumnCount(4)
        self._table.setHorizontalHeaderLabels(["Name","Original Location","Deleted","Size"])
        self._table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeMode.Stretch)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.verticalHeader().hide()
        root.addWidget(self._table,1)
        # Action buttons
        act=QHBoxLayout()
        restore_btn=QPushButton("↩  Restore Selected")
        restore_btn.setStyleSheet(f"QPushButton{{background:{MG};color:white;border:none;border-radius:7px;padding:8px 18px;font-size:13px;font-weight:600;}}QPushButton:hover{{opacity:.85;}}")
        restore_btn.clicked.connect(self._restore)
        del_btn=QPushButton("✕  Delete Permanently")
        del_btn.clicked.connect(self._delete_perm)
        refresh_btn=QPushButton("⟳  Refresh")
        refresh_btn.clicked.connect(self._load)
        act.addWidget(restore_btn);act.addWidget(del_btn);act.addStretch();act.addWidget(refresh_btn)
        root.addLayout(act)
        self._items=[]

    def _load(self):
        self._items=get_trash_items()
        self._table.setRowCount(len(self._items))
        for i,item in enumerate(self._items):
            self._table.setItem(i,0,QTableWidgetItem(item["name"]))
            self._table.setItem(i,1,QTableWidgetItem(item["original"]))
            self._table.setItem(i,2,QTableWidgetItem(item["deleted"]))
            self._table.setItem(i,3,QTableWidgetItem(item["size"]))
        self._count.setText(f"{len(self._items)} item{'s' if len(self._items)!=1 else ''}")

    def _restore(self):
        rows=set(i.row() for i in self._table.selectedItems())
        for r in rows:
            try:restore_item(self._items[r])
            except Exception as e:QMessageBox.warning(self,"Error",str(e))
        self._load()

    def _delete_perm(self):
        rows=set(i.row() for i in self._table.selectedItems())
        if not rows:return
        reply=QMessageBox.question(self,"Delete Permanently",f"Permanently delete {len(rows)} item(s)? This cannot be undone.",QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)
        if reply==QMessageBox.StandardButton.Yes:
            for r in rows:
                try:delete_permanently(self._items[r])
                except Exception as e:QMessageBox.warning(self,"Error",str(e))
            self._load()

    def _empty(self):
        reply=QMessageBox.question(self,"Empty Recycle Bin","Permanently delete all items in the Recycle Bin?",QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)
        if reply==QMessageBox.StandardButton.Yes:
            empty_trash();self._load()

def main():
    app=QApplication(sys.argv);app.setStyle("Fusion")
    w=RecycleBin();w.show();sys.exit(app.exec())

if __name__=="__main__":main()
