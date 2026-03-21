#!/usr/bin/env python3
"""RaynOS App Store — install apps via Flatpak and apt"""
import sys, subprocess, threading
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *

MG="#C026D3";MG_DIM="#86198F";MG_GLO="#E879F9"
BLACK="#080808";DARK="#0F0F0F";CARD="#161616";CARD2="#1E1E1E"
BORDER="#2A2A2A";WHITE="#F8F8F8";GREY="#777";GREEN="#22C55E";RED="#EF4444"

QSS=f"""
QMainWindow,QWidget{{background:{DARK};color:{WHITE};font-family:'Ubuntu','Noto Sans',sans-serif;}}
QLineEdit{{background:{CARD};color:{WHITE};border:1px solid {BORDER};border-radius:20px;padding:8px 18px;font-size:14px;}}
QLineEdit:focus{{border-color:{MG};}}
QScrollArea{{border:none;background:transparent;}}
QScrollBar:vertical{{background:{DARK};width:6px;border-radius:3px;}}
QScrollBar::handle:vertical{{background:{MG_DIM};border-radius:3px;}}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{{height:0;}}
QPushButton{{background:{CARD};color:{WHITE};border:1px solid {BORDER};border-radius:8px;padding:6px 14px;font-size:12px;}}
QPushButton:hover{{border-color:{MG_DIM};}}
QLabel{{color:{WHITE};background:transparent;}}
"""

CATALOG=[
    {"name":"Brave Browser",  "desc":"Fast, private browser",     "icon":"brave-browser",        "flatpak":"com.brave.Browser",                "cat":"Internet"},
    {"name":"Discord",        "desc":"Voice & text chat",          "icon":"discord",              "flatpak":"com.discordapp.Discord",            "cat":"Social"},
    {"name":"OBS Studio",     "desc":"Screen recording & streaming","icon":"obs",                 "flatpak":"com.obsproject.Studio",             "cat":"Media"},
    {"name":"Steam",          "desc":"Gaming platform (PC only)",  "icon":"steam",                "flatpak":"com.valvesoftware.Steam",           "cat":"Games"},
    {"name":"Epic (Heroic)",  "desc":"Epic Games via Heroic",      "icon":"heroic",               "flatpak":"com.heroicgameslauncher.hgl",       "cat":"Games"},
    {"name":"Unity Hub",      "desc":"Unity engine manager",       "icon":"unityhub",             "flatpak":"com.unity.UnityHub",               "cat":"Dev"},
    {"name":"GIMP",           "desc":"Image editor",               "icon":"gimp",                 "flatpak":"org.gimp.GIMP",                    "cat":"Media"},
    {"name":"VLC",            "desc":"Universal media player",     "icon":"vlc",                  "flatpak":"org.videolan.VLC",                 "cat":"Media"},
    {"name":"Inkscape",       "desc":"Vector graphics editor",     "icon":"inkscape",             "flatpak":"org.inkscape.Inkscape",            "cat":"Media"},
    {"name":"LibreOffice",    "desc":"Office suite",               "icon":"libreoffice-writer",   "flatpak":"org.libreoffice.LibreOffice",      "cat":"Office"},
    {"name":"Kdenlive",       "desc":"Video editor",               "icon":"kdenlive",             "flatpak":"org.kde.kdenlive",                 "cat":"Media"},
    {"name":"Blender",        "desc":"3D creation suite",          "icon":"blender",              "flatpak":"org.blender.Blender",              "cat":"Dev"},
    {"name":"Spotify",        "desc":"Music streaming",            "icon":"spotify",              "flatpak":"com.spotify.Client",               "cat":"Media"},
    {"name":"Firefox",        "desc":"Web browser",                "icon":"firefox",              "flatpak":"org.mozilla.firefox",              "cat":"Internet"},
    {"name":"Telegram",       "desc":"Messaging app",              "icon":"telegram",             "flatpak":"org.telegram.desktop",             "cat":"Social"},
    {"name":"Audacity",       "desc":"Audio editor",               "icon":"audacity",             "flatpak":"org.audacityteam.Audacity",        "cat":"Media"},
    {"name":"Krita",          "desc":"Digital painting",           "icon":"krita",                "flatpak":"org.kde.krita",                    "cat":"Media"},
    {"name":"DaVinci Resolve","desc":"Professional video editing", "icon":"video-x-generic",      "flatpak":"com.blackmagicdesign.resolve",      "cat":"Media"},
    {"name":"Android Studio", "desc":"Android development IDE",    "icon":"android-studio",       "flatpak":"com.google.AndroidStudio",         "cat":"Dev"},
    {"name":"Postman",        "desc":"API testing tool",           "icon":"applications-internet","flatpak":"com.getpostman.Postman",           "cat":"Dev"},
]

def is_installed(flatpak_id):
    try:
        r=subprocess.run(["flatpak","info","--user",flatpak_id],capture_output=True)
        if r.returncode==0: return True
        r=subprocess.run(["flatpak","info",flatpak_id],capture_output=True)
        return r.returncode==0
    except Exception: return False


class AppCard(QFrame):
    def __init__(self,app,parent=None):
        super().__init__(parent); self.app=app
        self.setStyleSheet(f"QFrame{{background:{CARD};border:1px solid {BORDER};border-radius:12px;}}QFrame:hover{{border-color:{MG_DIM};}}")
        self.setFixedHeight(84)
        lay=QHBoxLayout(self); lay.setContentsMargins(16,12,16,12); lay.setSpacing(14)
        # Icon
        ico_lbl=QLabel(); ico_lbl.setFixedSize(48,48)
        ic=QIcon.fromTheme(app.get("icon",""))
        if not ic.isNull(): ico_lbl.setPixmap(ic.pixmap(QSize(40,40)))
        else: ico_lbl.setText(app["name"][0]); ico_lbl.setStyleSheet(f"background:{MG_DIM};color:white;border-radius:12px;font-size:20px;font-weight:bold;text-align:center;")
        ico_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        # Text
        txt=QVBoxLayout(); txt.setSpacing(3)
        nm=QLabel(app["name"]); nm.setStyleSheet(f"color:{WHITE};font-size:14px;font-weight:bold;")
        ds=QLabel(app["desc"]); ds.setStyleSheet(f"color:{GREY};font-size:12px;")
        cat=QLabel(app.get("cat","App")); cat.setStyleSheet(f"color:{MG_GLO};font-size:11px;")
        txt.addWidget(nm); txt.addWidget(ds); txt.addWidget(cat)
        # Button
        installed=is_installed(app.get("flatpak",""))
        self.btn=QPushButton("Installed" if installed else "Install")
        self.btn.setFixedWidth(90); self.btn.setFixedHeight(32)
        if installed: self.btn.setStyleSheet(f"QPushButton{{background:{CARD2};color:{GREY};border:1px solid {BORDER};border-radius:8px;font-size:12px;}}")
        else: self.btn.setStyleSheet(f"QPushButton{{background:{MG};color:white;border:none;border-radius:8px;font-size:12px;font-weight:bold;}}QPushButton:hover{{background:{MG_DIM};}}")
        self.btn.clicked.connect(self._install)
        lay.addWidget(ico_lbl); lay.addLayout(txt,1); lay.addWidget(self.btn)

    def _install(self):
        if self.btn.text()=="Installed": return
        self.btn.setText("Installing..."); self.btn.setEnabled(False)
        app=self.app
        def run():
            fid=app.get("flatpak","")
            if fid:
                subprocess.run(["flatpak","install","-y","--user","flathub",fid],capture_output=True)
            QTimer.singleShot(0,self._done)
        threading.Thread(target=run,daemon=True).start()

    def _done(self):
        self.btn.setText("Installed"); self.btn.setEnabled(True)
        self.btn.setStyleSheet(f"QPushButton{{background:{CARD2};color:{GREY};border:1px solid {BORDER};border-radius:8px;font-size:12px;}}")


class AppStore(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("App Store — RaynOS")
        self.resize(780,620); self.setStyleSheet(QSS)
        self._filter_cat="All"; self._search=""
        self._build_ui()

    def _build_ui(self):
        c=QWidget(); self.setCentralWidget(c)
        root=QVBoxLayout(c); root.setSpacing(0); root.setContentsMargins(0,0,0,0)
        # Header
        hdr=QWidget(); hdr.setFixedHeight(64); hdr.setStyleSheet(f"background:{BLACK};border-bottom:1px solid {BORDER};")
        hl=QHBoxLayout(hdr); hl.setContentsMargins(24,0,24,0)
        title=QLabel("App Store"); title.setStyleSheet(f"color:{MG_GLO};font-size:22px;font-weight:bold;letter-spacing:2px;")
        self.srch=QLineEdit(); self.srch.setPlaceholderText("Search apps..."); self.srch.setFixedWidth(280)
        self.srch.textChanged.connect(lambda t:(setattr(self,"_search",t),self._rebuild())[1])
        hl.addWidget(title); hl.addStretch(); hl.addWidget(self.srch)
        root.addWidget(hdr)
        # Categories
        cats=QWidget(); cats.setFixedHeight(40); cats.setStyleSheet(f"background:{DARK};border-bottom:1px solid {BORDER};")
        cl=QHBoxLayout(cats); cl.setContentsMargins(20,4,20,4); cl.setSpacing(6)
        self._catbtns={}
        for cat in["All","Internet","Social","Media","Games","Dev","Office"]:
            b=QPushButton(cat); b.setCheckable(True); b.setFixedHeight(28)
            b.clicked.connect(lambda _,c=cat:(setattr(self,"_filter_cat",c),self._rebuild())[1])
            self._catbtns[cat]=b; cl.addWidget(b)
        cl.addStretch(); self._catbtns["All"].setChecked(True); self._style_cats()
        root.addWidget(cats)
        # Scroll area
        self.scroll=QScrollArea(); self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.container=QWidget(); self.vlay=QVBoxLayout(self.container)
        self.vlay.setContentsMargins(20,16,20,16); self.vlay.setSpacing(8)
        self.vlay.addStretch(); self.scroll.setWidget(self.container)
        root.addWidget(self.scroll,1)
        self._rebuild()

    def _style_cats(self):
        for k,b in self._catbtns.items():
            if b.isChecked(): b.setStyleSheet(f"QPushButton{{background:{MG};color:white;border:none;border-radius:14px;padding:4px 14px;font-size:12px;font-weight:bold;}}")
            else: b.setStyleSheet(f"QPushButton{{background:{CARD};color:{GREY};border:1px solid {BORDER};border-radius:14px;padding:4px 14px;font-size:12px;}}QPushButton:hover{{color:{WHITE};border-color:{MG_DIM};}}")

    def _rebuild(self):
        while self.vlay.count()>1:
            it=self.vlay.takeAt(0)
            if it.widget(): it.widget().deleteLater()
        filtered=[a for a in CATALOG
                  if(self._filter_cat=="All" or a.get("cat")==self._filter_cat)
                  and(not self._search or self._search.lower() in a["name"].lower()
                      or self._search.lower() in a["desc"].lower())]
        for app in filtered:
            card=AppCard(app); self.vlay.insertWidget(self.vlay.count()-1,card)

def main():
    app=QApplication(sys.argv); app.setStyle("Fusion")
    w=AppStore(); w.show(); sys.exit(app.exec())

if __name__=="__main__": main()
