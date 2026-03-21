#!/usr/bin/env python3
"""RaynOS Launcher — live refresh on app install via SIGUSR1"""
import sys, os, json, subprocess, math, signal, configparser
from pathlib import Path
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *

MG="#C026D3";MG_DIM="#86198F";MG_GLO="#E879F9";MG_PALE="#3B0748"
BLACK="#080808";DARK="#111111";CARD="#1A1A1A";CARD2="#222222"
BORDER="#2A2A2A";WHITE="#F8F8F8";GREY="#777777"
CFG_DIR=Path.home()/".config"/"raynos";CFG_FILE=CFG_DIR/"settings.json"

DESKTOP_DIRS=[
    Path.home()/".local/share/applications",
    Path("/usr/share/applications"),
    Path("/var/lib/flatpak/exports/share/applications"),
    Path.home()/".local/share/flatpak/exports/share/applications",
]
CAT_MAP={"Game":"games","game":"games","Network":"internet","WebBrowser":"internet",
         "AudioVideo":"media","Audio":"media","Video":"media","Development":"dev",
         "IDE":"dev","System":"system","Settings":"system","Utility":"system",
         "Chat":"social","InstantMessaging":"social","Office":"tools","Graphics":"tools"}
SYSTEM_APPS=[
    {"id":"files",    "name":"Files",     "icon":"system-file-manager",   "cmd":"raynos-filemanager","cat":"system"},
    {"id":"terminal", "name":"Terminal",  "icon":"utilities-terminal",    "cmd":"raynos-terminal",  "cat":"system"},
    {"id":"settings", "name":"Settings",  "icon":"preferences-system",    "cmd":"raynos-settings",  "cat":"system"},
    {"id":"store",    "name":"App Store", "icon":"system-software-install","cmd":"raynos-store",     "cat":"system"},
    {"id":"ai",       "name":"AI",        "icon":"applications-science",  "cmd":"raynos-ai",        "cat":"system"},
    {"id":"music",    "name":"Music",     "icon":"rhythmbox",             "cmd":"raynos-music",     "cat":"media"},
    {"id":"bluetooth","name":"Bluetooth", "icon":"bluetooth",             "cmd":"blueman-manager",  "cat":"system"},
]

def load_cfg():
    d={"wallpaper":"","taskbar_color":MG,"ollama_model":"mistral","controller_profile":"xbox"}
    try:
        if CFG_FILE.exists():d.update(json.loads(CFG_FILE.read_text()))
    except Exception:pass
    return d

def parse_desktop(path):
    try:
        cp=configparser.ConfigParser(strict=False,interpolation=None)
        cp.read(str(path),encoding="utf-8")
        if "Desktop Entry" not in cp:return None
        de=cp["Desktop Entry"]
        if de.get("NoDisplay","false").lower()=="true":return None
        if de.get("Hidden","false").lower()=="true":return None
        if de.get("Type","")!="Application":return None
        name=de.get("Name","")
        if not name:return None
        cmd=de.get("Exec","").split("%")[0].strip()
        icon=de.get("Icon","application-x-executable")
        cat="tools"
        for c in de.get("Categories","").split(";"):
            if c in CAT_MAP:cat=CAT_MAP[c];break
        return{"id":path.stem,"name":name,"icon":icon,"cmd":cmd,"cat":cat}
    except Exception:return None

def scan_apps():
    seen=set();apps=[]
    for a in SYSTEM_APPS:seen.add(a["id"]);apps.append(a)
    for d in DESKTOP_DIRS:
        if not d.exists():continue
        for f in sorted(d.glob("*.desktop")):
            app=parse_desktop(f)
            if app and app["id"] not in seen:seen.add(app["id"]);apps.append(app)
    return apps

class RefreshSig(QObject):
    refresh=pyqtSignal()

class AppCard(QFrame):
    launched=pyqtSignal(dict)
    def __init__(self,app,parent=None):
        super().__init__(parent);self.app=app;self._f=False
        self.setFixedSize(118,128);self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        lay=QVBoxLayout(self);lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.setSpacing(8);lay.setContentsMargins(8,12,8,8)
        self.ico=QLabel();self.ico.setAlignment(Qt.AlignmentFlag.AlignCenter);self.ico.setFixedSize(52,52)
        ic=QIcon.fromTheme(app.get("icon",""))
        if not ic.isNull():self.ico.setPixmap(ic.pixmap(QSize(44,44)))
        else:self.ico.setText(app["name"][0]);self.ico.setStyleSheet(f"background:{MG_DIM};color:white;border-radius:14px;font-size:22px;font-weight:bold;")
        self.lbl=QLabel(app["name"]);self.lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl.setStyleSheet(f"color:{WHITE};font-size:11px;");self.lbl.setWordWrap(True)
        lay.addWidget(self.ico);lay.addWidget(self.lbl);self._upd()
    def set_focused(self,v):self._f=v;self._upd()
    def _upd(self):
        if self._f:self.setStyleSheet(f"QFrame{{background:{CARD2};border:2px solid {MG};border-radius:16px;}}");self.lbl.setStyleSheet(f"color:{MG_GLO};font-size:11px;")
        else:self.setStyleSheet(f"QFrame{{background:{CARD};border:1px solid {BORDER};border-radius:16px;}}");self.lbl.setStyleSheet(f"color:{WHITE};font-size:11px;")
    def enterEvent(self,_):self.set_focused(True)
    def leaveEvent(self,_):self.set_focused(False)
    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:self.launched.emit(self.app)

class PS2BG(QWidget):
    def __init__(self,p=None):
        super().__init__(p);self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._t=0;import random;r=random.random
        self._orbs=[{"x":r(),"y":r(),"r":r()*1.8+0.8,"al":r()*.45+.25,"ph":r()*6.28,"sp":r()*.007+.003,"dx":(r()-.5)*.00012,"dy":(r()-.5)*.00012}for _ in range(24)]
        self._arcs=[{"cx":.22,"cy":.44,"n":7,"r":.08,"s":-.6,"w":1.2,"ph":0,"sp":.003},{"cx":.27,"cy":.37,"n":5,"r":.05,"s":.4,"w":.9,"ph":1,"sp":-.004},{"cx":.18,"cy":.56,"n":4,"r":.06,"s":-.3,"w":.8,"ph":2,"sp":.005}]
        t=QTimer(self);t.timeout.connect(self._tick);t.start(33)
    def _tick(self):
        self._t+=1
        for o in self._orbs:o["x"]=(o["x"]+o["dx"])%1.0;o["y"]=(o["y"]+o["dy"])%1.0
        self.update()
    def paintEvent(self,_):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        W,H=self.width(),self.height();t=self._t
        p.fillRect(0,0,W,H,QColor(0,0,0))
        g=QRadialGradient(W*.35,H*.5,W*.6);g.setColorAt(0,QColor(10,8,30,110));g.setColorAt(1,QColor(0,0,0,0));p.fillRect(0,0,W,H,g)
        for arc in self._arcs:
            for i in range(arc["n"]):
                a=arc["s"]+(arc["w"]/(arc["n"]-1))*i+t*arc["sp"]+arc["ph"]*.01
                px=int((arc["cx"]+math.cos(a)*arc["r"])*W);py=int((arc["cy"]+math.sin(a)*arc["r"])*H)
                pulse=.5+.5*math.sin(t*.04+i*.8+arc["ph"]);al=int((.6+pulse*.4)*255);sz=2.2+pulse*1.4
                g2=QRadialGradient(px,py,sz*5);g2.setColorAt(0,QColor(180,220,255,int(al*.35)));g2.setColorAt(1,QColor(0,0,0,0))
                p.setBrush(g2);p.setPen(Qt.PenStyle.NoPen);p.drawEllipse(QPointF(px,py),sz*5,sz*5)
                p.setBrush(QColor(210,235,255,al));p.drawEllipse(QPointF(px,py),sz,sz)
        for o in self._orbs:
            pulse=.4+.6*math.sin(t*o["sp"]+o["ph"]);al=o["al"]*pulse*.35;px,py,r=o["x"]*W,o["y"]*H,o["r"]
            g3=QRadialGradient(px,py,r*7);g3.setColorAt(0,QColor(140,180,255,int(al*255)));g3.setColorAt(1,QColor(0,0,0,0))
            p.setBrush(g3);p.drawEllipse(QPointF(px,py),r*7,r*7)
            p.setBrush(QColor(180,210,255,int(al*2*255)));p.drawEllipse(QPointF(px,py),r,r)
        p.end()

class CtrlWorker(QThread):
    nav=pyqtSignal(str);btn=pyqtSignal(str)
    def run(self):
        try:
            import evdev;from evdev import InputDevice,ecodes as e
            pads=[InputDevice(p) for p in evdev.list_devices() if e.BTN_SOUTH in InputDevice(p).capabilities().get(e.EV_KEY,[])]
            if not pads:return
            gp=pads[0];astate={}
            BMAP={e.BTN_SOUTH:"cross",e.BTN_EAST:"circle",e.BTN_WEST:"square",e.BTN_NORTH:"triangle",e.BTN_START:"start",e.BTN_MODE:"home",e.BTN_DPAD_UP:"up",e.BTN_DPAD_DOWN:"down",e.BTN_DPAD_LEFT:"left",e.BTN_DPAD_RIGHT:"right"}
            AMAP={e.ABS_X:("left","right"),e.ABS_Y:("up","down"),e.ABS_HAT0X:("left","right"),e.ABS_HAT0Y:("up","down")}
            for ev in gp.read_loop():
                if ev.type==e.EV_ABS and ev.code in AMAP:
                    inf=gp.absinfo(ev.code);c=(inf.max+inf.min)//2;d=(inf.max-inf.min)//4
                    nd,pd=AMAP[ev.code];was=astate.get(ev.code,c);astate[ev.code]=ev.value
                    if ev.value<c-d and was>=c-d:self.nav.emit(nd)
                    elif ev.value>c+d and was<=c+d:self.nav.emit(pd)
                elif ev.type==e.EV_KEY and ev.value==1 and ev.code in BMAP:
                    s=BMAP[ev.code]
                    if s in("up","down","left","right"):self.nav.emit(s)
                    else:self.btn.emit(s)
        except Exception:pass

class RaynLauncher(QMainWindow):
    def __init__(self):
        super().__init__()
        self.cfg=load_cfg();self.all_apps=scan_apps()
        self._ps2=False;self._fidx=0;self._cat="all";self._search=""
        self._cards=[];self._filtered=[]
        self.setWindowTitle("RaynOS")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint|Qt.WindowType.WindowStaysOnBottomHint)
        self.showFullScreen()
        self.setStyleSheet(f"QMainWindow,QWidget{{background:{BLACK};color:{WHITE};font-family:'Ubuntu','Noto Sans',sans-serif;}}QScrollArea{{border:none;background:transparent;}}QScrollBar:vertical{{background:{DARK};width:6px;border-radius:3px;}}QScrollBar::handle:vertical{{background:{MG_DIM};border-radius:3px;min-height:20px;}}QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{{height:0;}}QLineEdit{{background:{CARD};color:{WHITE};border:1px solid #444;border-radius:20px;padding:8px 18px;font-size:14px;}}QLineEdit:focus{{border-color:{MG};}}QLabel{{color:{WHITE};background:transparent;}}QPushButton{{background:{CARD};color:{WHITE};border:1px solid #444;border-radius:8px;padding:8px 16px;font-size:13px;}}QPushButton:hover{{background:{MG_DIM};border-color:{MG};}}")
        self._apply_wp();self._build_ui();self._start_ctrl()
        self._sig=RefreshSig()
        self._sig.refresh.connect(self._on_refresh)
        signal.signal(signal.SIGUSR1,lambda *_:self._sig.refresh.emit())
        signal.signal(signal.SIGUSR2,lambda *_:self._reload_theme())

    def _apply_wp(self):
        wp=self.cfg.get("wallpaper","")
        if wp and Path(wp).exists():
            pal=self.palette();px=QPixmap(wp).scaled(self.size(),Qt.AspectRatioMode.KeepAspectRatioByExpanding,Qt.TransformationMode.SmoothTransformation)
            pal.setBrush(QPalette.ColorRole.Window,QBrush(px));self.setPalette(pal)

    def _reload_theme(self):
        self.cfg=load_cfg();self._apply_wp()
        self._tb.setStyleSheet(f"background:{self.cfg.get('taskbar_color',MG)};border-top:1px solid rgba(255,255,255,.1);")

    def _on_refresh(self):
        old=len(self.all_apps);self.all_apps=scan_apps();new=len(self.all_apps)
        self._rebuild_grid()
        if new>old:
            diff=new-old;toast=QLabel(f"✓  {diff} new app{'s' if diff>1 else ''} added to launcher",self)
            toast.setStyleSheet(f"background:{MG_PALE};color:{MG_GLO};border:1px solid {MG_DIM};border-radius:20px;padding:8px 20px;font-size:13px;font-weight:600;")
            toast.adjustSize();toast.move(self.width()//2-toast.width()//2,12);toast.show();toast.raise_()
            QTimer.singleShot(3000,toast.deleteLater)

    def _build_ui(self):
        c=QWidget();self.setCentralWidget(c)
        root=QVBoxLayout(c);root.setSpacing(0);root.setContentsMargins(0,0,0,0)
        self._ps2_bg=PS2BG(c);self._ps2_bg.hide();self._ps2_bg.setGeometry(0,0,self.width(),self.height())
        self._norm=self._mk_normal();root.addWidget(self._norm,1)
        self._ps2w=self._mk_ps2();self._ps2w.hide();root.addWidget(self._ps2w,1)
        self._tb=self._mk_tb();root.addWidget(self._tb)

    def _mk_normal(self):
        w=QWidget();lay=QVBoxLayout(w);lay.setContentsMargins(0,0,0,0);lay.setSpacing(0)
        hdr=QWidget();hdr.setFixedHeight(68);hdr.setStyleSheet(f"background:{DARK};")
        hl=QHBoxLayout(hdr);hl.setContentsMargins(32,0,32,0)
        t=QLabel("RaynOS");t.setStyleSheet(f"color:{MG_GLO};font-size:28px;font-weight:bold;letter-spacing:4px;")
        s=QLabel("Pro Edition");s.setStyleSheet(f"color:{GREY};font-size:13px;");s.setAlignment(Qt.AlignmentFlag.AlignBottom)
        hl.addWidget(t);hl.addWidget(s);hl.addStretch();lay.addWidget(hdr)
        catbar=QWidget();catbar.setFixedHeight(40)
        cl=QHBoxLayout(catbar);cl.setContentsMargins(20,4,20,4);cl.setSpacing(6)
        self._catbtns={}
        for lbl,key in[("All","all"),("System","system"),("Internet","internet"),("Dev","dev"),("Media","media"),("Games","games"),("Social","social")]:
            b=QPushButton(lbl);b.setCheckable(True);b.setFixedHeight(28);b.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            b.clicked.connect(lambda _,k=key:self._filter_cat(k));self._catbtns[key]=b;cl.addWidget(b)
        cl.addStretch();self._catbtns["all"].setChecked(True);self._style_cats();lay.addWidget(catbar)
        sep=QFrame();sep.setFrameShape(QFrame.Shape.HLine);sep.setStyleSheet(f"color:{BORDER};");lay.addWidget(sep)
        self._scroll=QScrollArea();self._scroll.setWidgetResizable(True);self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._gcont=QWidget();self._grid=QGridLayout(self._gcont);self._grid.setSpacing(14);self._grid.setContentsMargins(24,16,24,16)
        self._scroll.setWidget(self._gcont);lay.addWidget(self._scroll,1);self._rebuild_grid();return w

    def _rebuild_grid(self):
        while self._grid.count():
            it=self._grid.takeAt(0)
            if it.widget():it.widget().deleteLater()
        self._cards=[];self._filtered=[]
        apps=[a for a in self.all_apps if(self._cat=="all" or a["cat"]==self._cat)and(not self._search or self._search.lower() in a["name"].lower())]
        self._filtered=apps;cols=max(1,(self.width()-80)//132)
        for i,app in enumerate(apps):
            card=AppCard(app);card.launched.connect(self._launch)
            self._grid.addWidget(card,i//cols,i%cols);self._cards.append(card)
        self._fidx=0;self._update_focus()

    def _style_cats(self):
        for k,b in self._catbtns.items():
            if b.isChecked():b.setStyleSheet(f"QPushButton{{background:{MG};color:white;border:none;border-radius:14px;padding:4px 14px;font-size:12px;font-weight:bold;}}")
            else:b.setStyleSheet(f"QPushButton{{background:{CARD};color:{GREY};border:1px solid {BORDER};border-radius:14px;padding:4px 14px;font-size:12px;}}QPushButton:hover{{color:{WHITE};border-color:{MG_DIM};}}")

    def _filter_cat(self,cat):
        self._cat=cat
        for k,b in self._catbtns.items():b.setChecked(k==cat)
        self._style_cats();self._rebuild_grid()

    def _update_focus(self):
        for i,c in enumerate(self._cards):c.set_focused(i==self._fidx)

    def _mk_ps2(self):
        w=QWidget();w.setStyleSheet("background:transparent;")
        lay=QVBoxLayout(w);lay.setContentsMargins(0,0,0,0);lay.setSpacing(0)
        top=QWidget();top.setFixedHeight(38);top.setStyleSheet("background:transparent;")
        tl=QHBoxLayout(top);tl.setContentsMargins(20,6,20,6)
        self._p2sys=QLabel("RaynOS Pro  \u00b7  Storage: 52.4 GB Free");self._p2sys.setStyleSheet("color:rgba(200,200,200,140);font-size:12px;")
        self._p2sel=QLabel();self._p2sel.setStyleSheet("color:#d4c400;font-size:17px;font-weight:bold;");self._p2sel.hide()
        self._p2clk=QLabel();self._p2clk.setStyleSheet("color:rgba(200,200,200,140);font-size:12px;")
        tl.addWidget(self._p2sys);tl.addStretch();tl.addWidget(self._p2sel);tl.addWidget(self._p2clk);lay.addWidget(top)
        mid=QWidget();mid.setStyleSheet("background:transparent;");ml=QHBoxLayout(mid);ml.setContentsMargins(0,0,0,0);ml.setSpacing(0)
        catw=QWidget();catw.setFixedWidth(165);catw.setStyleSheet("background:transparent;")
        cl2=QVBoxLayout(catw);cl2.setContentsMargins(20,0,0,0);cl2.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self._p2cats=[("Browser","all"),("System Config","system"),("Internet","internet"),("Games & Media","games"),("Developer","dev"),("Version Info","_ver")]
        self._p2ci=0;self._p2clbls={}
        for lbl,key in self._p2cats:
            lb=QLabel(lbl);lb.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            idx=len(self._p2clbls);lb.mousePressEvent=lambda e,k=key,i=idx:self._p2cat(i,k)
            self._p2clbls[key]=lb;cl2.addWidget(lb)
        cl2.addStretch();ml.addWidget(catw)
        self._p2iw=QWidget();self._p2iw.setStyleSheet("background:transparent;")
        self._p2il=QGridLayout(self._p2iw);self._p2il.setSpacing(18);self._p2il.setContentsMargins(20,20,20,20)
        self._p2il.setAlignment(Qt.AlignmentFlag.AlignTop|Qt.AlignmentFlag.AlignLeft)
        ml.addWidget(self._p2iw,1);lay.addWidget(mid,1)
        hints=QWidget();hints.setFixedHeight(34);hints.setStyleSheet("background:transparent;")
        hl2=QHBoxLayout(hints);hl2.setAlignment(Qt.AlignmentFlag.AlignCenter);hl2.setSpacing(36)
        for sym,col,lbl in[("\u2715","#6699ff","Enter"),("\u25cb","#ff6666","Back"),("\u25b3","#66bb66","Options"),("\u25a1","#ff88bb","Display")]:
            rw=QHBoxLayout();rw.setSpacing(5)
            ic=QLabel(sym);ic.setStyleSheet(f"color:{col};font-size:12px;border:1.5px solid {col};border-radius:10px;padding:1px 5px;")
            tx=QLabel(lbl);tx.setStyleSheet("color:rgba(220,220,220,160);font-size:13px;")
            rw.addWidget(ic);rw.addWidget(tx);rw_w=QWidget();rw_w.setLayout(rw);rw_w.setStyleSheet("background:transparent;");hl2.addWidget(rw_w)
        lay.addWidget(hints)
        self._p2upcats();self._p2bicons("all")
        ct=QTimer(self);ct.timeout.connect(self._p2tclk);ct.start(1000);self._p2tclk();return w

    def _p2tclk(self):
        from datetime import datetime;n=datetime.now();self._p2clk.setText(n.strftime("%Y/%m/%d  %H:%M:%S"))
    def _p2cat(self,idx,key):self._p2ci=idx;self._p2upcats();self._p2bicons(key)
    def _p2upcats(self):
        for i,(lbl,key) in enumerate(self._p2cats):
            lb=self._p2clbls[key];d=abs(i-self._p2ci)
            if d==0:lb.setStyleSheet("color:#00c8ff;font-size:15px;font-weight:bold;border-left:2px solid rgba(0,200,255,.5);padding-left:12px;")
            elif d==1:lb.setStyleSheet("color:rgba(180,180,180,128);font-size:14px;padding-left:14px;")
            else:lb.setStyleSheet("color:rgba(120,120,120,76);font-size:13px;padding-left:14px;")
    def _p2bicons(self,cat):
        while self._p2il.count():
            it=self._p2il.takeAt(0)
            if it.widget():it.widget().deleteLater()
        if cat=="_ver":
            kern=os.popen("uname -r").read().strip();arch=os.popen("uname -m").read().strip()
            lb=QLabel(f"<div style='text-align:center;color:#d4c400;font-size:17px;margin-bottom:18px'>Version Information</div><table style='color:rgba(180,180,180,.7);font-size:14px;margin:auto'><tr><td align=right style='color:rgba(140,140,140,.5);padding:4px 28px 4px 0'>OS</td><td>RaynOS Pro</td></tr><tr><td align=right style='color:rgba(140,140,140,.5);padding:4px 28px 4px 0'>Kernel</td><td>{kern}</td></tr><tr><td align=right style='color:rgba(140,140,140,.5);padding:4px 28px 4px 0'>Architecture</td><td>{arch}</td></tr></table>")
            lb.setTextFormat(Qt.TextFormat.RichText);lb.setStyleSheet("color:white;background:transparent;");lb.setAlignment(Qt.AlignmentFlag.AlignCenter);self._p2il.addWidget(lb,0,0);return
        apps=self.all_apps if cat=="all" else[a for a in self.all_apps if a["cat"]==cat]
        for i,app in enumerate(apps):
            w=QWidget();w.setStyleSheet("background:transparent;");w.setFixedSize(90,100);w.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            lay=QVBoxLayout(w);lay.setContentsMargins(0,0,0,0);lay.setSpacing(5);lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
            il=QLabel();il.setAlignment(Qt.AlignmentFlag.AlignCenter);il.setFixedSize(60,60)
            ic=QIcon.fromTheme(app.get("icon",""))
            if not ic.isNull():il.setPixmap(ic.pixmap(QSize(48,48)))
            else:il.setText(app["name"][0]);il.setStyleSheet("color:white;font-size:28px;")
            nl=QLabel(app["name"]);nl.setAlignment(Qt.AlignmentFlag.AlignCenter);nl.setStyleSheet("color:rgba(180,210,255,0);font-size:10px;background:transparent;");nl.setWordWrap(True)
            lay.addWidget(il);lay.addWidget(nl)
            def enter(_,n=nl,a=app):n.setStyleSheet("color:rgba(255,255,255,128);font-size:10px;background:transparent;");self._p2sel.setText(a["name"].upper());self._p2sel.show();self._p2clk.hide()
            def leave(_,n=nl):n.setStyleSheet("color:rgba(180,210,255,0);font-size:10px;background:transparent;");self._p2sel.hide();self._p2clk.show()
            def click(_,a=app):self._launch(a)
            w.enterEvent=enter;w.leaveEvent=leave;w.mousePressEvent=click
            self._p2il.addWidget(w,i//4,i%4)

    def _mk_tb(self):
        tb=QWidget();tb.setFixedHeight(48);color=self.cfg.get("taskbar_color",MG)
        tb.setStyleSheet(f"background:{color};border-top:1px solid rgba(255,255,255,.1);")
        lay=QHBoxLayout(tb);lay.setContentsMargins(12,0,12,0);lay.setSpacing(8)
        st=QPushButton("\u2b21  RaynOS");st.setFixedWidth(108)
        st.setStyleSheet(f"QPushButton{{background:rgba(0,0,0,.3);color:white;border:1px solid rgba(255,255,255,.2);border-radius:8px;font-weight:bold;font-size:13px;letter-spacing:2px;padding:4px 10px;}}QPushButton:hover{{background:rgba(0,0,0,.5);}}")
        st.clicked.connect(self._tog_l)
        self._srch=QLineEdit();self._srch.setPlaceholderText("  Search apps...");self._srch.setFixedWidth(256)
        self._srch.setStyleSheet(f"background:rgba(0,0,0,.3);border:1px solid rgba(255,255,255,.15);border-radius:20px;padding:4px 14px;font-size:13px;color:white;")
        self._srch.textChanged.connect(lambda t:self._on_search(t))
        self._clk=QLabel();self._clk.setStyleSheet("color:rgba(255,255,255,.9);font-family:'Ubuntu Mono','Monospace';font-size:12px;")
        ct=QTimer(self);ct.timeout.connect(self._tclk);ct.start(1000);self._tclk()
        p2b=QPushButton("\u25a3 PS2");p2b.setFixedWidth(68)
        p2b.setStyleSheet(f"QPushButton{{background:rgba(0,0,0,.3);color:white;border:1px solid rgba(255,255,255,.2);border-radius:6px;font-size:11px;font-weight:bold;}}QPushButton:hover{{background:rgba(0,0,30,.7);}}")
        p2b.clicked.connect(self._tog_ps2)
        aib=QPushButton("\u2726 AI");aib.setFixedWidth(58);aib.setStyleSheet(p2b.styleSheet())
        aib.clicked.connect(lambda:subprocess.Popen(["raynos-ai"],start_new_session=True))
        lay.addWidget(st);lay.addWidget(self._srch);lay.addStretch();lay.addWidget(p2b);lay.addWidget(aib);lay.addWidget(self._clk)
        return tb

    def _tclk(self):
        from datetime import datetime;n=datetime.now();self._clk.setText(n.strftime("%a %d %b   %H:%M"))
    def _tog_l(self):
        if self._ps2:self._tog_ps2()
    def _tog_ps2(self):
        self._ps2=not self._ps2
        if self._ps2:self._norm.hide();self._ps2_bg.show();self._ps2_bg.setGeometry(0,0,self.width(),self.height());self._ps2_bg.raise_();self._ps2w.show();self._ps2w.raise_()
        else:self._ps2w.hide();self._ps2_bg.hide();self._norm.show()
    def _on_search(self,text):self._search=text;self._rebuild_grid()
    def _launch(self,app):
        cmd=app["cmd"].split()
        try:subprocess.Popen(cmd,start_new_session=True)
        except FileNotFoundError:subprocess.Popen(["raynos-store"],start_new_session=True)
    def _start_ctrl(self):
        self._ctrl=CtrlWorker();self._ctrl.nav.connect(self._on_nav);self._ctrl.btn.connect(self._on_btn);self._ctrl.start()
    def _on_nav(self,d):
        if self._ps2 or not self._cards:return
        cols=max(1,(self.width()-80)//132);n=len(self._cards);i=self._fidx
        if d=="right":i=min(n-1,i+1)
        elif d=="left":i=max(0,i-1)
        elif d=="down":i=min(n-1,i+cols)
        elif d=="up":i=max(0,i-cols)
        self._fidx=i;self._update_focus()
    def _on_btn(self,b):
        if b=="cross":
            if self._cards and not self._ps2:self._launch(self._filtered[self._fidx])
        elif b in("circle","start","home"):
            if self._ps2:self._tog_ps2()
        elif b=="triangle":subprocess.Popen(["raynos-settings"],start_new_session=True)
        elif b=="square":subprocess.Popen(["raynos-store"],start_new_session=True)
    def resizeEvent(self,e):
        super().resizeEvent(e)
        if hasattr(self,"_ps2_bg"):self._ps2_bg.setGeometry(0,0,self.width(),self.height())

def main():
    app=QApplication(sys.argv);app.setApplicationName("RaynOS");app.setStyle("Fusion")
    pal=QPalette()
    for role,col in[(QPalette.ColorRole.Window,BLACK),(QPalette.ColorRole.WindowText,WHITE),(QPalette.ColorRole.Base,CARD),(QPalette.ColorRole.Text,WHITE),(QPalette.ColorRole.Button,CARD),(QPalette.ColorRole.ButtonText,WHITE),(QPalette.ColorRole.Highlight,MG),(QPalette.ColorRole.HighlightedText,WHITE)]:
        pal.setColor(role,QColor(col))
    app.setPalette(pal);w=RaynLauncher();w.show();sys.exit(app.exec())

if __name__=="__main__":main()
