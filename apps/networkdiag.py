#!/usr/bin/env python3
"""RaynOS Network Diagnostic - tells you exactly where connectivity fails"""
import sys,subprocess,threading
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *

MG="#C026D3";MG_GLO="#E879F9";DARK="#0F0F0F";CARD="#161616";CARD2="#1E1E1E"
BORDER="#2A2A2A";WHITE="#F8F8F8";GREY="#777";GREEN="#22C55E";RED="#EF4444";AM="#F59E0B"

CHECKS=[
    ("Network adapter","Check if network adapter is up","ip link show | grep -E 'UP|LOWER_UP'","ip link show"),
    ("IP address","Check if IP address assigned","ip addr show | grep 'inet '","ip addr"),
    ("Default gateway","Check default gateway exists","ip route show default","ip route"),
    ("Ping gateway","Ping the router","ping -c 2 -W 2 $(ip route show default | awk '{print $3}' | head -1)","ping -c 2 -W 2"),
    ("DNS resolution","Check DNS works","nslookup google.com 2>&1 | grep 'Address'","nslookup google.com"),
    ("Internet (ping)","Ping external server","ping -c 2 -W 3 8.8.8.8","ping -c 2 8.8.8.8"),
    ("HTTP access","Check HTTP works","curl -s --max-time 5 -o /dev/null -w '%{http_code}' https://google.com","curl check"),
]

class DiagRow(QFrame):
    def __init__(self,label,desc,parent=None):
        super().__init__(parent)
        self.setStyleSheet(f"QFrame{{background:{CARD};border:1px solid {BORDER};border-radius:8px;}}QLabel{{background:transparent;}}")
        lay=QHBoxLayout(self);lay.setContentsMargins(14,10,14,10);lay.setSpacing(12)
        self._status=QLabel("⏳");self._status.setFixedWidth(24)
        self._status.setStyleSheet("font-size:16px;")
        info=QVBoxLayout();info.setSpacing(2)
        lbl=QLabel(label);lbl.setStyleSheet(f"color:{WHITE};font-size:13px;font-weight:600;")
        self._desc=QLabel(desc);self._desc.setStyleSheet(f"color:{GREY};font-size:12px;")
        info.addWidget(lbl);info.addWidget(self._desc)
        lay.addWidget(self._status);lay.addLayout(info,1)

    def set_result(self,ok,detail=""):
        self._status.setText("✅" if ok else "❌")
        if detail:self._desc.setText(detail[:80])
        if not ok:self._desc.setStyleSheet(f"color:{RED};font-size:12px;")

    def set_running(self):
        self._status.setText("🔄")

class NetworkDiag(QMainWindow):
    result_sig=pyqtSignal(int,bool,str)
    done_sig=pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Network Diagnostics — RaynOS")
        self.resize(560,540)
        self.setStyleSheet(f"QMainWindow,QWidget{{background:{DARK};color:{WHITE};font-family:'Outfit',sans-serif;}}QPushButton{{background:{MG};color:white;border:none;border-radius:9px;padding:10px 24px;font-size:14px;font-weight:700;}}QPushButton:hover{{background:{MG_GLO};color:#000;}}QPushButton:disabled{{background:{CARD2};color:{GREY};}}")
        self.result_sig.connect(self._on_result)
        self.done_sig.connect(self._on_done)
        self._build()

    def _build(self):
        central=QWidget();self.setCentralWidget(central)
        root=QVBoxLayout(central);root.setContentsMargins(16,14,16,14);root.setSpacing(10)
        title=QLabel("🌐  Network Diagnostics");title.setStyleSheet(f"color:{MG_GLO};font-size:18px;font-weight:700;")
        sub=QLabel("Tests each step of your network connection and tells you exactly where it fails.")
        sub.setStyleSheet(f"color:{GREY};font-size:13px;");sub.setWordWrap(True)
        root.addWidget(title);root.addWidget(sub)
        self._rows=[]
        for label,desc,_,_ in CHECKS:
            row=DiagRow(label,desc);self._rows.append(row);root.addWidget(row)
        self._summary=QLabel("");self._summary.setStyleSheet(f"color:{WHITE};font-size:14px;font-weight:600;text-align:center;")
        self._summary.setAlignment(Qt.AlignmentFlag.AlignCenter);self._summary.hide()
        root.addWidget(self._summary)
        root.addStretch()
        self._run_btn=QPushButton("▶  Run Diagnostics")
        self._run_btn.clicked.connect(self._run)
        root.addWidget(self._run_btn)

    def _run(self):
        self._run_btn.setEnabled(False)
        self._summary.hide()
        for r in self._rows:r._status.setText("⏳")
        threading.Thread(target=self._run_checks,daemon=True).start()

    def _run_checks(self):
        results=[]
        for i,(label,desc,cmd,fallback) in enumerate(CHECKS):
            self.result_sig.emit(i,-1,"")  # running
            try:
                r=subprocess.run(cmd,shell=True,capture_output=True,text=True,timeout=10)
                ok=r.returncode==0 and bool(r.stdout.strip())
                detail=r.stdout.strip().split("\n")[0][:80] if ok else r.stderr.strip()[:80]
                results.append(ok)
                self.result_sig.emit(i,1 if ok else 0,detail)
            except Exception as e:
                results.append(False)
                self.result_sig.emit(i,0,str(e)[:80])
            import time;time.sleep(0.3)
        self.done_sig.emit()

    def _on_result(self,i,ok,detail):
        if ok==-1:self._rows[i].set_running()
        else:self._rows[i].set_result(bool(ok),detail)

    def _on_done(self):
        self._run_btn.setEnabled(True)
        # Find first failure
        for i,(label,_,_,_) in enumerate(CHECKS):
            if self._rows[i]._status.text()=="❌":
                self._summary.setText(f"Problem found at: {label} — see details above")
                self._summary.setStyleSheet(f"color:{RED};font-size:13px;font-weight:600;")
                self._summary.show();return
        self._summary.setText("✅ All checks passed — your internet connection is working")
        self._summary.setStyleSheet(f"color:{GREEN};font-size:13px;font-weight:600;")
        self._summary.show()

def main():
    app=QApplication(sys.argv);app.setStyle("Fusion")
    w=NetworkDiag();w.show();sys.exit(app.exec())

if __name__=="__main__":main()
