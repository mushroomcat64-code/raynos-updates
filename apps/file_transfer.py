#!/usr/bin/env python3
"""
RaynOS File Transfer Server
Runs a local web server on the LAN so any phone or device
can upload/download files via browser — no app, no cable, no cloud.
Accessible from Settings → File Transfer
"""
import sys, os, json, threading, socket, time, mimetypes
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import unquote, parse_qs
import qrcode
from io import BytesIO
import base64

CFG_DIR  = Path.home() / ".config" / "raynos"
CFG_FILE = CFG_DIR / "settings.json"

DEFAULT_PORT     = 8080
DEFAULT_DEST     = str(Path.home() / "Downloads")
TRANSFER_LOG     = CFG_DIR / "transfer_log.json"

# ── HTML served to phone browsers ──────────────────────────────────────────
WEB_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<meta name="theme-color" content="#C026D3">
<title>RaynOS File Transfer</title>
<style>
*{box-sizing:border-box;margin:0;padding:0;}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;
     background:#080808;color:#F8F8F8;min-height:100vh;padding:20px;}
.header{text-align:center;padding:24px 0 20px;}
.logo{font-size:28px;font-weight:700;color:#E879F9;letter-spacing:4px;}
.sub{font-size:13px;color:#777;margin-top:4px;}
.card{background:#161616;border:1px solid #2A2A2A;border-radius:14px;
      padding:20px;margin-bottom:16px;}
.card h2{font-size:15px;font-weight:600;color:#E879F9;margin-bottom:14px;}
.drop-zone{border:2px dashed #2A2A2A;border-radius:10px;padding:32px 20px;
           text-align:center;cursor:pointer;transition:all .2s;margin-bottom:12px;}
.drop-zone:hover,.drop-zone.drag{border-color:#C026D3;background:rgba(192,38,211,.08);}
.drop-icon{font-size:40px;margin-bottom:10px;}
.drop-text{font-size:15px;font-weight:600;color:#F8F8F8;}
.drop-sub{font-size:12px;color:#777;margin-top:4px;}
#file-input{display:none;}
.btn{width:100%;padding:14px;border-radius:10px;border:none;font-size:15px;
     font-weight:600;cursor:pointer;transition:all .2s;}
.btn-primary{background:#C026D3;color:#fff;}
.btn-primary:hover{background:#E879F9;color:#000;}
.btn-primary:disabled{background:#444;color:#777;cursor:not-allowed;}
.progress{display:none;margin-top:12px;}
.progress-bar{width:100%;height:8px;background:#2A2A2A;border-radius:4px;overflow:hidden;}
.progress-fill{height:100%;background:#C026D3;border-radius:4px;width:0;transition:width .3s;}
.progress-text{font-size:12px;color:#777;text-align:center;margin-top:6px;}
.file-list{list-style:none;}
.file-item{display:flex;align-items:center;justify-content:space-between;
           padding:10px 0;border-bottom:1px solid #2A2A2A;}
.file-item:last-child{border-bottom:none;}
.file-name{font-size:13px;color:#F8F8F8;flex:1;min-width:0;
           overflow:hidden;text-overflow:ellipsis;white-space:nowrap;margin-right:10px;}
.file-size{font-size:11px;color:#777;margin-right:10px;white-space:nowrap;}
.dl-btn{background:#3B0748;color:#E879F9;border:1px solid #86198F;
        border-radius:6px;padding:5px 12px;font-size:12px;cursor:pointer;
        text-decoration:none;white-space:nowrap;}
.success{background:#0a2e0a;border:1px solid #22C55E;border-radius:8px;
         padding:12px;color:#22C55E;font-size:13px;display:none;margin-top:10px;text-align:center;}
.empty{color:#777;font-size:13px;text-align:center;padding:16px 0;}
</style>
</head>
<body>
<div class="header">
  <div class="logo">RaynOS</div>
  <div class="sub">File Transfer — Local Network</div>
</div>

<div class="card">
  <h2>📤 Upload to Computer</h2>
  <div class="drop-zone" id="drop-zone" onclick="document.getElementById('file-input').click()">
    <div class="drop-icon">📁</div>
    <div class="drop-text">Tap to choose files</div>
    <div class="drop-sub">Photos · Videos · Documents · Any file</div>
  </div>
  <input type="file" id="file-input" multiple onchange="handleFiles(this.files)">
  <button class="btn btn-primary" id="upload-btn" onclick="uploadFiles()" disabled>Upload Files</button>
  <div class="progress" id="progress">
    <div class="progress-bar"><div class="progress-fill" id="progress-fill"></div></div>
    <div class="progress-text" id="progress-text">Uploading...</div>
  </div>
  <div class="success" id="success">✓ Files uploaded successfully!</div>
</div>

<div class="card">
  <h2>📥 Download from Computer</h2>
  <ul class="file-list" id="file-list">
    <li class="empty">Loading files...</li>
  </ul>
</div>

<script>
let selectedFiles = [];

const dropZone = document.getElementById('drop-zone');
dropZone.addEventListener('dragover', e => { e.preventDefault(); dropZone.classList.add('drag'); });
dropZone.addEventListener('dragleave', () => dropZone.classList.remove('drag'));
dropZone.addEventListener('drop', e => { e.preventDefault(); dropZone.classList.remove('drag'); handleFiles(e.dataTransfer.files); });

function handleFiles(files) {
  selectedFiles = Array.from(files);
  if (selectedFiles.length > 0) {
    document.getElementById('drop-text').textContent = selectedFiles.length + ' file(s) selected';
    document.getElementById('drop-sub').textContent = selectedFiles.map(f => f.name).join(', ').substring(0, 60);
    document.getElementById('upload-btn').disabled = false;
  }
}

async function uploadFiles() {
  if (!selectedFiles.length) return;
  const btn = document.getElementById('upload-btn');
  const prog = document.getElementById('progress');
  const fill = document.getElementById('progress-fill');
  const txt  = document.getElementById('progress-text');
  const succ = document.getElementById('success');
  btn.disabled = true; prog.style.display = 'block'; succ.style.display = 'none';
  for (let i = 0; i < selectedFiles.length; i++) {
    const f = selectedFiles[i];
    txt.textContent = 'Uploading ' + f.name + '...';
    fill.style.width = ((i / selectedFiles.length) * 100) + '%';
    const fd = new FormData(); fd.append('file', f);
    await fetch('/upload', { method: 'POST', body: fd });
  }
  fill.style.width = '100%';
  txt.textContent = 'Done!';
  setTimeout(() => { prog.style.display = 'none'; succ.style.display = 'block'; loadFiles(); }, 500);
  btn.disabled = false; selectedFiles = [];
  document.getElementById('drop-text').textContent = 'Tap to choose files';
  document.getElementById('drop-sub').textContent = 'Photos · Videos · Documents · Any file';
  document.getElementById('upload-btn').disabled = true;
}

async function loadFiles() {
  const list = document.getElementById('file-list');
  try {
    const res = await fetch('/files');
    const files = await res.json();
    if (!files.length) { list.innerHTML = '<li class="empty">No files available to download</li>'; return; }
    list.innerHTML = files.map(f =>
      '<li class="file-item"><span class="file-name">' + f.name + '</span>' +
      '<span class="file-size">' + f.size + '</span>' +
      '<a class="dl-btn" href="/download/' + encodeURIComponent(f.name) + '" download="' + f.name + '">Download</a></li>'
    ).join('');
  } catch(e) { list.innerHTML = '<li class="empty">Could not load files</li>'; }
}
loadFiles();
</script>
</body>
</html>"""

def sizeof_fmt(num):
    for unit in ['B','KB','MB','GB']:
        if abs(num) < 1024.0:
            return f"{num:.1f} {unit}"
        num /= 1024.0
    return f"{num:.1f} TB"


class TransferHandler(BaseHTTPRequestHandler):
    dest_dir = Path.home() / "Downloads"
    password  = ""

    def log_message(self, format, *args):
        pass  # Suppress default logging

    def _check_auth(self):
        if not self.password:
            return True
        auth = self.headers.get("Authorization", "")
        if auth.startswith("Basic "):
            import base64
            try:
                decoded = base64.b64decode(auth[6:]).decode()
                _, pw = decoded.split(":", 1)
                return pw == self.password
            except Exception:
                pass
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="RaynOS Transfer"')
        self.end_headers()
        return False

    def do_GET(self):
        if not self._check_auth(): return
        if self.path == "/" or self.path == "/index.html":
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(WEB_PAGE.encode())
        elif self.path == "/files":
            files = []
            try:
                for f in sorted(self.dest_dir.iterdir()):
                    if f.is_file() and not f.name.startswith("."):
                        files.append({"name": f.name, "size": sizeof_fmt(f.stat().st_size)})
            except Exception:
                pass
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(files).encode())
        elif self.path.startswith("/download/"):
            fname = unquote(self.path[10:])
            fpath = self.dest_dir / fname
            if fpath.exists() and fpath.is_file():
                mime, _ = mimetypes.guess_type(str(fpath))
                self.send_response(200)
                self.send_header("Content-Type", mime or "application/octet-stream")
                self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
                self.send_header("Content-Length", str(fpath.stat().st_size))
                self.end_headers()
                with open(fpath, "rb") as f:
                    self.wfile.write(f.read())
            else:
                self.send_response(404); self.end_headers()
        else:
            self.send_response(404); self.end_headers()

    def do_POST(self):
        if not self._check_auth(): return
        if self.path == "/upload":
            try:
                content_type = self.headers.get("Content-Type", "")
                content_len  = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(content_len)
                # Parse multipart
                boundary = content_type.split("boundary=")[1].encode()
                parts = body.split(b"--" + boundary)
                saved = []
                for part in parts[1:-1]:
                    if b"filename=" not in part:
                        continue
                    header, _, data = part.partition(b"\r\n\r\n")
                    data = data.rstrip(b"\r\n")
                    header_str = header.decode("utf-8", errors="ignore")
                    fname = ""
                    for seg in header_str.split(";"):
                        seg = seg.strip()
                        if seg.startswith('filename="'):
                            fname = seg[10:].rstrip('"')
                    if fname:
                        # Auto-sort by type
                        ext = Path(fname).suffix.lower()
                        if ext in ('.jpg','.jpeg','.png','.webp','.gif','.bmp','.svg'):
                            dest = Path.home()/"Pictures"
                        elif ext in ('.mp4','.mkv','.avi','.mov','.webm','.flv'):
                            dest = Path.home()/"Videos"
                        elif ext in ('.mp3','.wav','.ogg','.flac','.aac','.m4a'):
                            dest = Path.home()/"Music"
                        elif ext in ('.pdf','.doc','.docx','.xls','.xlsx','.ppt','.pptx','.txt','.md'):
                            dest = Path.home()/"Documents"
                        else:
                            dest = self.dest_dir
                        dest.mkdir(parents=True, exist_ok=True)
                        out_path = dest / fname
                        # Avoid overwriting
                        counter = 1
                        while out_path.exists():
                            stem = Path(fname).stem
                            suffix = Path(fname).suffix
                            out_path = dest / f"{stem}_{counter}{suffix}"
                            counter += 1
                        out_path.write_bytes(data)
                        saved.append(str(out_path))
                        # Log transfer
                        self._log_transfer(fname, len(data))

                self.send_response(200)
                self.send_header("Content-Type","application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"ok":True,"saved":saved}).encode())
            except Exception as e:
                self.send_response(500)
                self.end_headers()
                self.wfile.write(str(e).encode())
        else:
            self.send_response(404); self.end_headers()

    def _log_transfer(self, filename, size):
        try:
            log = []
            if TRANSFER_LOG.exists():
                log = json.loads(TRANSFER_LOG.read_text())
            log.insert(0, {
                "file": filename,
                "size": sizeof_fmt(size),
                "time": time.strftime("%Y-%m-%d %H:%M:%S")
            })
            log = log[:50]  # keep last 50
            TRANSFER_LOG.write_text(json.dumps(log, indent=2))
        except Exception:
            pass


class FileTransferServer:
    def __init__(self):
        self._server = None
        self._thread = None
        self.port    = DEFAULT_PORT
        self.dest    = DEFAULT_DEST
        self.password = ""
        self.running = False

    def get_local_ip(self):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except Exception:
            return "127.0.0.1"

    def start(self, port=None, dest=None, password=None):
        if self.running:
            return
        if port:     self.port     = port
        if dest:     self.dest     = dest
        if password is not None: self.password = password
        TransferHandler.dest_dir = Path(self.dest)
        TransferHandler.password = self.password
        self._server = HTTPServer(("0.0.0.0", self.port), TransferHandler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        self.running = True

    def stop(self):
        if self._server:
            self._server.shutdown()
            self._server = None
        self.running = False

    def get_url(self):
        return f"http://{self.get_local_ip()}:{self.port}"

    def get_qr(self, size=200):
        """Generate QR code as base64 PNG."""
        try:
            qr = qrcode.QRCode(box_size=6, border=2)
            qr.add_data(self.get_url())
            qr.make(fit=True)
            img = qr.make_image(fill_color="#C026D3", back_color="#080808")
            buf = BytesIO()
            img.save(buf, format="PNG")
            return base64.b64encode(buf.getvalue()).decode()
        except Exception:
            return ""

    def get_log(self):
        try:
            if TRANSFER_LOG.exists():
                return json.loads(TRANSFER_LOG.read_text())
        except Exception:
            pass
        return []


# ── PyQt6 Settings Panel ───────────────────────────────────────────────────
def build_panel(parent_widget):
    """Called by settings.py to embed this panel into the Settings window."""
    try:
        from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout,
                                      QLabel, QPushButton, QLineEdit,
                                      QComboBox, QFrame, QScrollArea,
                                      QFileDialog, QSpinBox)
        from PyQt6.QtCore import Qt, QTimer
        from PyQt6.QtGui import QPixmap, QFont

        MG="#C026D3"; MG_GLO="#E879F9"; MG_PALE="#3B0748"; MG_DIM="#86198F"
        DARK="#0F0F0F"; CARD="#161616"; CARD2="#1E1E1E"
        BORDER="#2A2A2A"; WHITE="#F8F8F8"; GREY="#777"; GREEN="#22C55E"; RED="#EF4444"

        server = FileTransferServer()

        w = QWidget(); w.setStyleSheet(f"background:{DARK};color:{WHITE};")
        root = QVBoxLayout(w); root.setContentsMargins(20,16,20,16); root.setSpacing(12)

        # Status card
        status_frame = QFrame()
        status_frame.setStyleSheet(f"QFrame{{background:{CARD};border:1px solid {BORDER};border-radius:10px;padding:4px;}}")
        sf = QHBoxLayout(status_frame); sf.setContentsMargins(14,10,14,10)
        dot = QLabel("●"); dot.setStyleSheet(f"color:{GREY};font-size:16px;background:transparent;")
        status_lbl = QLabel("File Transfer is OFF")
        status_lbl.setStyleSheet(f"color:{WHITE};font-size:14px;font-weight:600;background:transparent;")
        url_lbl = QLabel("")
        url_lbl.setStyleSheet(f"color:{MG_GLO};font-size:12px;font-family:'JetBrains Mono',monospace;background:transparent;")
        sf.addWidget(dot); sf.addWidget(status_lbl); sf.addStretch(); sf.addWidget(url_lbl)
        root.addWidget(status_frame)

        # QR code
        qr_lbl = QLabel(); qr_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        qr_lbl.setFixedHeight(0); qr_lbl.setStyleSheet("background:transparent;")
        root.addWidget(qr_lbl)

        # Toggle button
        toggle_btn = QPushButton("▶  Start File Transfer")
        toggle_btn.setStyleSheet(f"QPushButton{{background:{MG};color:white;border:none;border-radius:9px;padding:11px;font-size:14px;font-weight:bold;}}QPushButton:hover{{background:{MG_GLO};color:#000;}}")
        toggle_btn.setFixedHeight(44)
        root.addWidget(toggle_btn)

        # Settings row
        settings_frame = QFrame()
        settings_frame.setStyleSheet(f"QFrame{{background:{CARD};border:1px solid {BORDER};border-radius:10px;}}")
        settings_lay = QVBoxLayout(settings_frame); settings_lay.setContentsMargins(14,12,14,12); settings_lay.setSpacing(10)

        # Port
        port_row = QHBoxLayout()
        port_row.addWidget(QLabel("Port"))
        port_spin = QSpinBox(); port_spin.setRange(1024,65535); port_spin.setValue(DEFAULT_PORT)
        port_spin.setStyleSheet(f"background:{CARD2};color:{WHITE};border:1px solid {BORDER};border-radius:6px;padding:4px 8px;font-size:13px;")
        port_row.addWidget(port_spin); port_row.addStretch()
        settings_lay.addLayout(port_row)

        # Destination
        dest_row = QHBoxLayout()
        dest_row.addWidget(QLabel("Save uploads to"))
        dest_edit = QLineEdit(DEFAULT_DEST)
        dest_edit.setStyleSheet(f"background:{CARD2};color:{WHITE};border:1px solid {BORDER};border-radius:6px;padding:4px 8px;font-size:12px;")
        browse_btn = QPushButton("Browse")
        browse_btn.setStyleSheet(f"QPushButton{{background:{CARD2};color:{WHITE};border:1px solid {BORDER};border-radius:6px;padding:4px 10px;font-size:12px;}}QPushButton:hover{{border-color:{MG_DIM};}}")
        def browse():
            d = QFileDialog.getExistingDirectory(w, "Choose folder")
            if d: dest_edit.setText(d)
        browse_btn.clicked.connect(browse)
        dest_row.addWidget(dest_edit,1); dest_row.addWidget(browse_btn)
        settings_lay.addLayout(dest_row)

        # Password
        pw_row = QHBoxLayout()
        pw_row.addWidget(QLabel("Password (optional)"))
        pw_edit = QLineEdit(); pw_edit.setPlaceholderText("Leave blank for no password")
        pw_edit.setEchoMode(QLineEdit.EchoMode.Password)
        pw_edit.setStyleSheet(dest_edit.styleSheet())
        pw_row.addWidget(pw_edit,1)
        settings_lay.addLayout(pw_row)

        root.addWidget(settings_frame)

        # Auto-sort notice
        notice = QLabel("📂 Files are auto-sorted: Photos→Pictures  Videos→Videos  Music→Music  Docs→Documents")
        notice.setStyleSheet(f"color:{GREY};font-size:11px;background:transparent;")
        notice.setWordWrap(True)
        root.addWidget(notice)

        # Transfer log
        log_label = QLabel("Recent Transfers")
        log_label.setStyleSheet(f"color:{MG_GLO};font-size:13px;font-weight:600;background:transparent;")
        root.addWidget(log_label)

        log_frame = QFrame()
        log_frame.setStyleSheet(f"QFrame{{background:{CARD};border:1px solid {BORDER};border-radius:10px;}}")
        log_lay = QVBoxLayout(log_frame); log_lay.setContentsMargins(12,10,12,10); log_lay.setSpacing(4)
        log_container = QWidget(); log_container.setStyleSheet("background:transparent;")
        log_inner = QVBoxLayout(log_container); log_inner.setSpacing(4); log_inner.setContentsMargins(0,0,0,0)
        log_lay.addWidget(log_container)
        root.addWidget(log_frame)

        root.addStretch()

        def refresh_log():
            while log_inner.count():
                item = log_inner.takeAt(0)
                if item.widget(): item.widget().deleteLater()
            entries = server.get_log()
            if not entries:
                lbl = QLabel("No transfers yet")
                lbl.setStyleSheet(f"color:{GREY};font-size:12px;background:transparent;")
                log_inner.addWidget(lbl)
            else:
                for e in entries[:8]:
                    row = QHBoxLayout()
                    nm = QLabel(e["file"][:30]+("…" if len(e["file"])>30 else ""))
                    nm.setStyleSheet(f"color:{WHITE};font-size:12px;background:transparent;")
                    sz = QLabel(e["size"])
                    sz.setStyleSheet(f"color:{GREY};font-size:11px;background:transparent;")
                    tm = QLabel(e["time"][11:16])
                    tm.setStyleSheet(f"color:{MG_GLO};font-size:11px;background:transparent;")
                    row.addWidget(nm,1); row.addWidget(sz); row.addWidget(tm)
                    row_w = QWidget(); row_w.setLayout(row); row_w.setStyleSheet("background:transparent;")
                    log_inner.addWidget(row_w)

        def update_ui():
            if server.running:
                dot.setStyleSheet(f"color:{GREEN};font-size:16px;background:transparent;")
                status_lbl.setText("File Transfer is ON")
                url_lbl.setText(server.get_url())
                toggle_btn.setText("■  Stop File Transfer")
                toggle_btn.setStyleSheet(f"QPushButton{{background:{CARD2};color:{WHITE};border:1px solid {BORDER};border-radius:9px;padding:11px;font-size:14px;font-weight:bold;}}QPushButton:hover{{border-color:{RED};}}")
                # Show QR code
                qr_b64 = server.get_qr()
                if qr_b64:
                    pix = QPixmap(); pix.loadFromData(bytes(qr_b64, 'ascii'), 'base64') if False else None
                    import base64 as b64m
                    raw = b64m.b64decode(qr_b64)
                    pix2 = QPixmap(); pix2.loadFromData(raw)
                    qr_lbl.setPixmap(pix2.scaled(160,160,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
                    qr_lbl.setFixedHeight(170)
            else:
                dot.setStyleSheet(f"color:{GREY};font-size:16px;background:transparent;")
                status_lbl.setText("File Transfer is OFF")
                url_lbl.setText("")
                toggle_btn.setText("▶  Start File Transfer")
                toggle_btn.setStyleSheet(f"QPushButton{{background:{MG};color:white;border:none;border-radius:9px;padding:11px;font-size:14px;font-weight:bold;}}QPushButton:hover{{background:{MG_GLO};color:#000;}}")
                qr_lbl.clear(); qr_lbl.setFixedHeight(0)
            refresh_log()

        def toggle():
            if server.running:
                server.stop()
            else:
                server.start(
                    port=port_spin.value(),
                    dest=dest_edit.text(),
                    password=pw_edit.text()
                )
            update_ui()

        toggle_btn.clicked.connect(toggle)

        # Auto-refresh log
        timer = QTimer(w); timer.timeout.connect(refresh_log); timer.start(3000)
        refresh_log()
        return w

    except ImportError as e:
        from PyQt6.QtWidgets import QLabel
        lbl = QLabel(f"PyQt6 not available: {e}")
        return lbl


if __name__ == "__main__":
    # Standalone mode — just run the server
    import sys
    srv = FileTransferServer()
    srv.start()
    print(f"RaynOS File Transfer running at {srv.get_url()}")
    print("Press Ctrl+C to stop")
    try:
        while True: time.sleep(1)
    except KeyboardInterrupt:
        srv.stop()
