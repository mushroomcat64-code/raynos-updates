#!/usr/bin/env python3
"""RaynOS Port Scanner - see all devices and open ports on local network"""
import sys,subprocess,threading,socket
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *

MG="#C026D3";MG_GLO="#E879F9";DARK="#0F0F0F";CARD="#161616";CARD2="#1E1E1E"
BORDER="#2A2A2A";WHITE="#F8F8F8";GREY="#777";GREEN="#22C55E"

def get_local_net():
    try:
        r=subprocess.run(["ip","route","show","default"],capture_output=True,text=True)
        parts=r.stdout.split();idx=parts.index("src")+1 if "src" in parts else -1
        if idx>0:
            ip=parts[idx];parts2=ip.split(".");return ".".join(parts2[:3])+".1/24"
    except:pass
    return "192.168.1.1/24"

def scan_host(ip):
    """Quick scan of common ports on a host."""
    common_ports=[22,80,443,8080,8443,3389,5900,21,25,3306,5432]
    open_ports=[]
    for port in common_ports:
        try:
            s=socket.socket();s.settimeout(0.3)
            if s.connect_ex((ip,port))==0:open_ports.append(port)
            s.close()
        except:pass
    return open_ports

class PortScanner(QMainWindow):
    host_found=pyqtSignal(str,str,list)
    scan_done=pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Network Scanner — RaynOS")
        self.resize(680,500)
        self.setStyleSheet(f"QMainWindow,QWidget{{background:{DARK};color:{WHITE};font-family:'Outfit',sans-serif;}}QPushButton{{background:{MG};color:white;border:none;border-radius:8px;padding:8px 18px;font-size:13px;font-weight:600;}}QPushButton:hover{{background:{MG_GLO};color:#000;}}QPushButton:disabled{{background:{CARD};color:{GREY};}}")
        self.host_found.connect(self._add_host)
        self.scan_done.connect(self._on_done)
        self._build()

    def _build(self):
        central=QWidget();self.setCentralWidget(central)
        root=QVBoxLayout(central);root.setContentsMargins(14,12,14,12);root.setSpacing(10)
        hdr=QHBoxLayout()
        title=QLabel("🔍  Network Scanner");title.setStyleSheet(f"color:{MG_GLO};font-size:18px;font-weight:700;")
        self._net=QLineEdit(get_local_net());self._net.setStyleSheet(f"background:{CARD};color:{WHITE};border:1px solid {BORDER};border-radius:7px;padding:6px 12px;font-size:13px;")
        self._scan_btn=QPushButton("Scan Network");self._scan_btn.clicked.connect(self._scan)
        hdr.addWidget(title);hdr.addWidget(self._net);hdr.addWidget(self._scan_btn)
        root.addLayout(hdr)
        self._status=QLabel("Ready — enter subnet and click Scan");self._status.setStyleSheet(f"color:{GREY};font-size:12px;")
        root.addWidget(self._status)
        self._table=QTableWidget();self._table.setColumnCount(4)
        self._table.setHorizontalHeaderLabels(["IP Address","Hostname","Open Ports","Status"])
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setStyleSheet(f"QTableWidget{{background:{CARD};color:{WHITE};border:none;gridline-color:{BORDER};font-size:13px;}}QTableWidget::item{{padding:6px;}}QTableWidget::item:selected{{background:{MG};}}QHeaderView::section{{background:{CARD2};color:{GREY};border:none;padding:6px;border-bottom:1px solid {BORDER};}}")
        self._table.verticalHeader().hide()
        root.addWidget(self._table,1)

    def _scan(self):
        self._scan_btn.setEnabled(False);self._table.setRowCount(0)
        self._status.setText("Scanning...")
        threading.Thread(target=self._run_scan,daemon=True).start()

    def _run_scan(self):
        net=self._net.text().strip()
        # Use nmap if available, otherwise ping sweep
        if subprocess.run(["which","nmap"],capture_output=True).returncode==0:
            r=subprocess.run(["nmap","-sn",net],capture_output=True,text=True,timeout=30)
            for line in r.stdout.splitlines():
                if "Nmap scan report for" in line:
                    parts=line.split()
                    ip=parts[-1].strip("()")
                    hostname=parts[-2] if len(parts)>5 else ip
                    ports=scan_host(ip)
                    self.host_found.emit(ip,hostname,ports)
        else:
            base=".".join(net.split(".")[:3])
            for i in range(1,255):
                ip=f"{base}.{i}"
                r=subprocess.run(["ping","-c","1","-W","1",ip],capture_output=True)
                if r.returncode==0:
                    ports=scan_host(ip)
                    self.host_found.emit(ip,ip,ports)
        self.scan_done.emit()

    def _add_host(self,ip,hostname,ports):
        row=self._table.rowCount();self._table.insertRow(row)
        self._table.setItem(row,0,QTableWidgetItem(ip))
        self._table.setItem(row,1,QTableWidgetItem(hostname))
        port_str=", ".join(str(p) for p in ports) if ports else "None found"
        self._table.setItem(row,2,QTableWidgetItem(port_str))
        self._table.setItem(row,3,QTableWidgetItem("Online"))
        self._status.setText(f"Found {self._table.rowCount()} device(s)...")

    def _on_done(self):
        self._scan_btn.setEnabled(True)
        self._status.setText(f"Scan complete — {self._table.rowCount()} device(s) found")

def main():
    app=QApplication(sys.argv);app.setStyle("Fusion")
    w=PortScanner();w.show();sys.exit(app.exec())

if __name__=="__main__":main()
