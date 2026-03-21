#!/usr/bin/env python3
"""RaynOS File Manager — Windows-style with sidebar, toolbar, grid/list view"""
import sys, os, shutil, subprocess
from pathlib import Path
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *

MG="#C026D3"; MG_DIM="#86198F"; MG_GLO="#E879F9"
BLACK="#080808"; DARK="#0F0F0F"; CARD="#161616"; CARD2="#1E1E1E"
BORDER="#2A2A2A"; WHITE="#F8F8F8"; GREY="#777"; GREY2="#333"

QSS=f"""
QMainWindow,QWidget{{background:{DARK};color:{WHITE};font-family:'Ubuntu','Noto Sans',sans-serif;}}
QTreeWidget,QListWidget{{background:{CARD};color:{WHITE};border:none;outline:none;font-size:13px;}}
QTreeWidget::item:selected,QListWidget::item:selected{{background:{MG_DIM};}}
QTreeWidget::item:hover,QListWidget::item:hover{{background:{CARD2};}}
QHeaderView::section{{background:{CARD2};color:{GREY};border:none;padding:6px 10px;font-size:12px;}}
QLineEdit{{background:{CARD};color:{WHITE};border:1px solid {BORDER};border-radius:6px;padding:5px 10px;font-size:13px;}}
QLineEdit:focus{{border-color:{MG};}}
QPushButton{{background:{CARD};color:{WHITE};border:1px solid {BORDER};border-radius:6px;padding:6px 12px;font-size:12px;}}
QPushButton:hover{{background:{CARD2};border-color:{MG_DIM};}}
QSplitter::handle{{background:{BORDER};width:1px;}}
QScrollBar:vertical{{background:{DARK};width:6px;border-radius:3px;}}
QScrollBar::handle:vertical{{background:{MG_DIM};border-radius:3px;}}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{{height:0;}}
QMenu{{background:{CARD2};color:{WHITE};border:1px solid {BORDER};border-radius:8px;padding:4px;}}
QMenu::item{{padding:6px 18px;border-radius:4px;}}
QMenu::item:selected{{background:{MG_DIM};}}
"""

SIDEBAR_ITEMS=[
    ("Home",        "go-home",                str(Path.home())),
    ("Desktop",     "user-desktop",           str(Path.home()/"Desktop")),
    ("Documents",   "folder-documents",       str(Path.home()/"Documents")),
    ("Downloads",   "folder-download",        str(Path.home()/"Downloads")),
    ("Pictures",    "folder-pictures",        str(Path.home()/"Pictures")),
    ("Music",       "folder-music",           str(Path.home()/"Music")),
    ("Videos",      "folder-videos",          str(Path.home()/"Videos")),
    ("USB / Drives","drive-removable-media",  "/media"),
    ("Root",        "drive-harddisk",         "/"),
]

def icon_for(path:Path)->QIcon:
    ic=QIcon.fromTheme("folder" if path.is_dir() else "text-x-generic")
    return ic

class FileGrid(QListWidget):
    open_path=pyqtSignal(Path)
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setViewMode(QListWidget.ViewMode.IconMode)
        self.setIconSize(QSize(48,48))
        self.setGridSize(QSize(90,90))
        self.setMovement(QListWidget.Movement.Static)
        self.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.setWordWrap(True)
        self.itemDoubleClicked.connect(self._open)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._ctx)
        self._current=Path.home()

    def load(self,path:Path):
        self._current=path; self.clear()
        try:
            entries=sorted(path.iterdir(),key=lambda p:(not p.is_dir(),p.name.lower()))
        except PermissionError: return
        for entry in entries:
            if entry.name.startswith("."): continue
            item=QListWidgetItem(icon_for(entry),entry.name)
            item.setData(Qt.ItemDataRole.UserRole,entry)
            item.setToolTip(str(entry))
            self.addItem(item)

    def _open(self,item):
        p=item.data(Qt.ItemDataRole.UserRole)
        if p.is_dir(): self.open_path.emit(p)
        else:
            try: subprocess.Popen(["xdg-open",str(p)],start_new_session=True)
            except Exception: pass

    def _ctx(self,pos):
        item=self.itemAt(pos)
        menu=QMenu(self)
        if item:
            p=item.data(Qt.ItemDataRole.UserRole)
            menu.addAction("Open",lambda:self._open(item))
            menu.addAction("Open in Terminal",lambda:subprocess.Popen(["raynos-terminal","--dir",str(p.parent)],start_new_session=True))
            menu.addSeparator()
            menu.addAction("Copy",lambda:QApplication.clipboard().setText(str(p)))
            menu.addAction("Delete",lambda:self._delete(p))
            menu.addSeparator()
            menu.addAction("Properties",lambda:self._props(p))
        else:
            menu.addAction("New Folder",self._new_folder)
            menu.addAction("Open Terminal Here",lambda:subprocess.Popen(["raynos-terminal","--dir",str(self._current)],start_new_session=True))
        menu.exec(self.mapToGlobal(pos))

    def _delete(self,p:Path):
        reply=QMessageBox.question(self,"Delete",f"Delete {p.name}?",
            QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)
        if reply==QMessageBox.StandardButton.Yes:
            try:
                if p.is_dir(): shutil.rmtree(p)
                else: p.unlink()
                self.load(self._current)
            except Exception as e: QMessageBox.warning(self,"Error",str(e))

    def _new_folder(self):
        name,ok=QInputDialog.getText(self,"New Folder","Folder name:")
        if ok and name:
            try: (self._current/name).mkdir(exist_ok=True); self.load(self._current)
            except Exception as e: QMessageBox.warning(self,"Error",str(e))

    def _props(self,p:Path):
        stat=p.stat()
        size=stat.st_size; info=f"Path: {p}\nSize: {size:,} bytes\nType: {'Folder' if p.is_dir() else 'File'}"
        QMessageBox.information(self,"Properties",info)


class FileManager(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Files — RaynOS")
        self.resize(960,620)
        self.setStyleSheet(QSS)
        self._history=[Path.home()]; self._hist_idx=0
        self._build_ui()
        self._go(Path.home())

    def _build_ui(self):
        central=QWidget(); self.setCentralWidget(central)
        root=QVBoxLayout(central); root.setSpacing(0); root.setContentsMargins(0,0,0,0)
        root.addWidget(self._mk_toolbar())
        splitter=QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self._mk_sidebar())
        self._grid=FileGrid(); self._grid.open_path.connect(self._go)
        splitter.addWidget(self._grid)
        splitter.setSizes([200,760]); root.addWidget(splitter,1)
        root.addWidget(self._mk_statusbar())

    def _mk_toolbar(self):
        tb=QWidget(); tb.setFixedHeight(44); tb.setStyleSheet(f"background:{DARK};border-bottom:1px solid {BORDER};")
        lay=QHBoxLayout(tb); lay.setContentsMargins(10,4,10,4); lay.setSpacing(6)
        self._btn_back=QPushButton("←"); self._btn_back.setFixedWidth(34); self._btn_back.clicked.connect(self._back)
        self._btn_fwd=QPushButton("→");  self._btn_fwd.setFixedWidth(34);  self._btn_fwd.clicked.connect(self._forward)
        self._btn_up=QPushButton("↑");   self._btn_up.setFixedWidth(34);   self._btn_up.clicked.connect(self._up)
        self._btn_refresh=QPushButton("↻"); self._btn_refresh.setFixedWidth(34); self._btn_refresh.clicked.connect(lambda:self._go(self._history[self._hist_idx],False))
        self._path_bar=QLineEdit(); self._path_bar.returnPressed.connect(self._on_path_enter)
        self._search=QLineEdit(); self._search.setPlaceholderText("Search..."); self._search.setFixedWidth(200)
        self._search.textChanged.connect(self._on_search)
        for w in[self._btn_back,self._btn_fwd,self._btn_up,self._btn_refresh]:lay.addWidget(w)
        lay.addWidget(self._path_bar,1); lay.addWidget(self._search)
        return tb

    def _mk_sidebar(self):
        w=QWidget(); w.setFixedWidth(200); w.setStyleSheet(f"background:{CARD};border-right:1px solid {BORDER};")
        lay=QVBoxLayout(w); lay.setContentsMargins(0,8,0,8); lay.setSpacing(2)
        for name,icon_name,path in SIDEBAR_ITEMS:
            btn=QPushButton(f"  {name}"); btn.setFixedHeight(32)
            ic=QIcon.fromTheme(icon_name)
            if not ic.isNull(): btn.setIcon(ic)
            btn.setStyleSheet(f"QPushButton{{background:transparent;color:{GREY};border:none;text-align:left;padding:4px 14px;font-size:13px;border-radius:0;}}QPushButton:hover{{background:{CARD2};color:{WHITE};}}")
            p=Path(path); btn.clicked.connect(lambda _,p=p:self._go(p))
            lay.addWidget(btn)
        lay.addStretch()
        return w

    def _mk_statusbar(self):
        sb=QWidget(); sb.setFixedHeight(26); sb.setStyleSheet(f"background:{DARK};border-top:1px solid {BORDER};")
        lay=QHBoxLayout(sb); lay.setContentsMargins(12,0,12,0)
        self._status=QLabel("Ready"); self._status.setStyleSheet(f"color:{GREY};font-size:12px;")
        lay.addWidget(self._status); lay.addStretch()
        return sb

    def _go(self,path:Path,push=True):
        if not path.exists(): return
        if push:
            self._history=self._history[:self._hist_idx+1]
            self._history.append(path); self._hist_idx=len(self._history)-1
        self._path_bar.setText(str(path))
        self._grid.load(path)
        count=sum(1 for p in path.iterdir() if not p.name.startswith(".")) if path.is_dir() else 0
        self._status.setText(f"{count} items  —  {path}")
        self._btn_back.setEnabled(self._hist_idx>0)
        self._btn_fwd.setEnabled(self._hist_idx<len(self._history)-1)
        self._btn_up.setEnabled(path.parent!=path)

    def _back(self):
        if self._hist_idx>0: self._hist_idx-=1; self._go(self._history[self._hist_idx],False)
    def _forward(self):
        if self._hist_idx<len(self._history)-1: self._hist_idx+=1; self._go(self._history[self._hist_idx],False)
    def _up(self):
        cur=self._history[self._hist_idx]; self._go(cur.parent)

    def _on_path_enter(self):
        p=Path(self._path_bar.text())
        if p.exists(): self._go(p)
        else: QMessageBox.warning(self,"Not found",f"Path not found:\n{p}")

    def _on_search(self,text):
        if not text: self._go(self._history[self._hist_idx],False); return
        cur=self._history[self._hist_idx]; self._grid.clear()
        try:
            for entry in cur.iterdir():
                if text.lower() in entry.name.lower():
                    item=QListWidgetItem(icon_for(entry),entry.name)
                    item.setData(Qt.ItemDataRole.UserRole,entry)
                    self._grid.addItem(item)
        except PermissionError: pass

def main():
    app=QApplication(sys.argv); app.setStyle("Fusion")
    w=FileManager(); w.show(); sys.exit(app.exec())

if __name__=="__main__": main()
