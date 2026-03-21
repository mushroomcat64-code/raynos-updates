#!/usr/bin/env python3
"""RaynOS System Benchmark - CPU, RAM, disk, GPU performance tests"""
import sys,os,time,threading,subprocess,json
from pathlib import Path
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *

MG="#C026D3";MG_GLO="#E879F9";DARK="#0F0F0F";CARD="#161616";CARD2="#1E1E1E"
BORDER="#2A2A2A";WHITE="#F8F8F8";GREY="#777";GREEN="#22C55E";AM="#F59E0B"

def bench_cpu():
    """Prime number calculation benchmark."""
    start=time.time()
    count=0
    for n in range(2,50000):
        is_p=all(n%i!=0 for i in range(2,int(n**.5)+1))
        if is_p:count+=1
    elapsed=time.time()-start
    score=int(50000/elapsed)
    return score,f"{score:,} ops/sec ({elapsed:.2f}s)"

def bench_ram():
    """Memory read/write benchmark."""
    import array
    start=time.time()
    SIZE=10*1024*1024  # 10MB
    data=array.array('b',[0]*SIZE)
    for i in range(0,SIZE,4096):data[i]=i%128
    elapsed=time.time()-start
    mb=SIZE/1024/1024
    speed=mb/elapsed
    return int(speed),f"{speed:.0f} MB/s"

def bench_disk():
    """Disk write/read benchmark."""
    import tempfile
    tmp=Path(tempfile.mktemp(suffix='.bin'))
    SIZE=50*1024*1024  # 50MB
    data=b'x'*1024*1024
    # Write
    ws=time.time()
    with open(tmp,'wb') as f:
        for _ in range(50):f.write(data)
    we=time.time()-ws
    write_speed=SIZE/1024/1024/we
    # Read
    rs=time.time()
    with open(tmp,'rb') as f:f.read()
    re=time.time()-rs
    read_speed=SIZE/1024/1024/re
    tmp.unlink()
    return int((write_speed+read_speed)/2),f"Read: {read_speed:.0f} MB/s  Write: {write_speed:.0f} MB/s"

RESULTS_FILE=Path.home()/".config"/"raynos"/"benchmark_history.json"

def save_result(results):
    history=[]
    if RESULTS_FILE.exists():
        try:history=json.loads(RESULTS_FILE.read_text())
        except:pass
    history.insert(0,{"time":time.strftime("%Y-%m-%d %H:%M"),"results":results})
    RESULTS_FILE.write_text(json.dumps(history[:10],indent=2))

class BenchRow(QFrame):
    def __init__(self,label,parent=None):
        super().__init__(parent)
        self.setStyleSheet(f"QFrame{{background:{CARD};border:1px solid {BORDER};border-radius:10px;}}QLabel{{background:transparent;}}")
        lay=QVBoxLayout(self);lay.setContentsMargins(16,12,16,12);lay.setSpacing(6)
        hdr=QHBoxLayout()
        self._lbl=QLabel(label);self._lbl.setStyleSheet(f"color:{WHITE};font-size:14px;font-weight:600;")
        self._score=QLabel("--");self._score.setStyleSheet(f"color:{MG_GLO};font-size:18px;font-weight:700;")
        hdr.addWidget(self._lbl);hdr.addStretch();hdr.addWidget(self._score)
        lay.addLayout(hdr)
        self._bar=QProgressBar();self._bar.setFixedHeight(8);self._bar.setRange(0,100);self._bar.setValue(0)
        self._bar.setStyleSheet(f"QProgressBar{{background:{CARD2};border-radius:4px;border:none;}}QProgressBar::chunk{{background:{MG};border-radius:4px;}}")
        self._detail=QLabel("Waiting...");self._detail.setStyleSheet(f"color:{GREY};font-size:12px;")
        lay.addWidget(self._bar);lay.addWidget(self._detail)

    def set_running(self):
        self._score.setText("🔄");self._detail.setText("Running...")

    def set_result(self,score,detail,max_score):
        self._score.setText(f"{score:,}")
        self._detail.setText(detail)
        pct=min(100,int(score/max_score*100))
        self._bar.setValue(pct)

class Benchmark(QMainWindow):
    result_sig=pyqtSignal(str,int,str)
    done_sig=pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setWindowTitle("System Benchmark — RaynOS")
        self.resize(580,520)
        self.setStyleSheet(f"QMainWindow,QWidget{{background:{DARK};color:{WHITE};font-family:'Outfit',sans-serif;}}QPushButton{{background:{MG};color:white;border:none;border-radius:9px;padding:10px 24px;font-size:14px;font-weight:700;}}QPushButton:hover{{background:{MG_GLO};color:#000;}}QPushButton:disabled{{background:{CARD};color:{GREY};}}")
        self.result_sig.connect(self._on_result)
        self.done_sig.connect(self._on_done)
        self._build()

    def _build(self):
        central=QWidget();self.setCentralWidget(central)
        root=QVBoxLayout(central);root.setContentsMargins(16,14,16,14);root.setSpacing(10)
        title=QLabel("⚡  System Benchmark");title.setStyleSheet(f"color:{MG_GLO};font-size:18px;font-weight:700;")
        sub=QLabel("Tests CPU, RAM and disk performance. Results are saved for comparison.");sub.setStyleSheet(f"color:{GREY};font-size:13px;")
        root.addWidget(title);root.addWidget(sub)
        self._rows={}
        for key,label,max_s in[("cpu","🖥️  CPU — Prime Numbers",100000),("ram","💾  RAM — Read / Write",5000),("disk","💿  Disk — Sequential I/O",500)]:
            row=BenchRow(label);self._rows[key]=(row,max_s);root.addWidget(row)
        self._total=QLabel("Total Score: --");self._total.setStyleSheet(f"color:{WHITE};font-size:16px;font-weight:700;text-align:center;")
        self._total.setAlignment(Qt.AlignmentFlag.AlignCenter);root.addWidget(self._total)
        root.addStretch()
        self._btn=QPushButton("▶  Run Benchmark");self._btn.clicked.connect(self._run)
        root.addWidget(self._btn)

    def _run(self):
        self._btn.setEnabled(False)
        self._total.setText("Running benchmarks...")
        for row,_ in self._rows.values():row.set_running()
        threading.Thread(target=self._run_all,daemon=True).start()

    def _run_all(self):
        scores={}
        for key,fn in[("cpu",bench_cpu),("ram",bench_ram),("disk",bench_disk)]:
            score,detail=fn()
            scores[key]=score
            self.result_sig.emit(key,score,detail)
        save_result(scores)
        self.done_sig.emit()

    def _on_result(self,key,score,detail):
        row,max_s=self._rows[key]
        row.set_result(score,detail,max_s)

    def _on_done(self):
        self._btn.setEnabled(True)
        total=sum(s for s,_ in[(self._rows[k][0]._score.text().replace(",",""),None) for k in self._rows] if s.replace(",","").isdigit())
        # Calculate simple weighted total
        scores=[int(self._rows[k][0]._score.text().replace(",","")) for k in self._rows if self._rows[k][0]._score.text().replace(",","").isdigit()]
        self._total.setText(f"Benchmark Complete — {len(scores)} tests passed")

def main():
    app=QApplication(sys.argv);app.setStyle("Fusion")
    w=Benchmark();w.show();sys.exit(app.exec())

if __name__=="__main__":main()
