#!/usr/bin/env python3
"""
RaynOS Display Settings
Arrange monitors, set resolution, refresh rate, primary display.
Wraps xrandr with a clean PyQt6 GUI.
"""
import sys, os, subprocess, re
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *

MG="#C026D3"; MG_DIM="#86198F"; MG_GLO="#E879F9"
BLACK="#080808"; DARK="#0F0F0F"; CARD="#161616"; CARD2="#1E1E1E"
BORDER="#2A2A2A"; WHITE="#F8F8F8"; GREY="#777"; GREY2="#333"
GREEN="#22C55E"

QSS = f"""
QWidget{{background:{DARK};color:{WHITE};font-family:'Ubuntu','Noto Sans',sans-serif;}}
QLabel{{color:{WHITE};background:transparent;}}
QComboBox{{background:{CARD};color:{WHITE};border:1px solid {BORDER};border-radius:7px;padding:6px 10px;font-size:13px;}}
QComboBox::drop-down{{border:none;}}
QComboBox QAbstractItemView{{background:{CARD2};color:{WHITE};selection-background-color:{MG_DIM};}}
QPushButton{{background:{CARD};color:{WHITE};border:1px solid {BORDER};border-radius:7px;padding:7px 16px;font-size:13px;}}
QPushButton:hover{{border-color:{MG_DIM};}}
QScrollArea{{border:none;background:transparent;}}
QFrame{{background:transparent;}}
"""


def run_xrandr(*args):
    return subprocess.run(["xrandr"] + list(args), capture_output=True, text=True)


def get_display_info():
    """Parse xrandr output into monitor info."""
    result = run_xrandr()
    monitors = []
    current = None
    for line in result.stdout.splitlines():
        # Connected display line
        m = re.match(r'^(\S+) connected (?:primary )?(\d+)x(\d+)\+(\d+)\+(\d+)', line)
        if m:
            current = {
                "name": m.group(1),
                "w": int(m.group(2)), "h": int(m.group(3)),
                "x": int(m.group(4)), "y": int(m.group(5)),
                "primary": "primary" in line,
                "modes": [],
                "current_mode": f"{m.group(2)}x{m.group(3)}",
                "current_rate": "60",
                "connected": True,
            }
            monitors.append(current)
            continue
        # Disconnected
        m2 = re.match(r'^(\S+) disconnected', line)
        if m2:
            current = None
            continue
        # Mode line
        if current and re.match(r'^\s+\d+x\d+', line):
            parts = line.split()
            if parts:
                res = parts[0]
                rates = re.findall(r'[\d.]+[+*]?', " ".join(parts[1:]))
                rates = [r.rstrip("+*") for r in rates if re.match(r'[\d.]+', r)]
                # Check if this is the current mode
                is_current = "*" in line
                current["modes"].append({"res": res, "rates": rates})
                if is_current and rates:
                    current["current_mode"] = res
                    current["current_rate"] = rates[0]
    return monitors


class MonitorCard(QFrame):
    changed = pyqtSignal()

    def __init__(self, monitor: dict, all_monitors: list, parent=None):
        super().__init__(parent)
        self.monitor = monitor
        self.all_monitors = all_monitors
        self.setStyleSheet(
            f"QFrame{{background:{CARD};border:1px solid {BORDER};border-radius:12px;padding:4px;}}"
        )
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)

        # Header
        hdr = QHBoxLayout()
        name_lbl = QLabel(monitor["name"])
        name_lbl.setStyleSheet(f"color:{MG_GLO};font-size:15px;font-weight:bold;")
        self.primary_badge = QLabel("PRIMARY" if monitor["primary"] else "")
        self.primary_badge.setStyleSheet(
            f"color:{MG};font-size:10px;letter-spacing:1px;"
            f"background:{MG_DIM}44;border:1px solid {MG_DIM};"
            f"border-radius:4px;padding:1px 6px;"
        )
        hdr.addWidget(name_lbl)
        hdr.addStretch()
        if monitor["primary"]:
            hdr.addWidget(self.primary_badge)
        lay.addLayout(hdr)

        # Current info
        cur_lbl = QLabel(f"Current: {monitor['current_mode']} @ {monitor['current_rate']} Hz")
        cur_lbl.setStyleSheet(f"color:{GREY};font-size:12px;")
        lay.addWidget(cur_lbl)

        # Resolution selector
        res_row = QHBoxLayout()
        res_row.addWidget(QLabel("Resolution"))
        self.res_combo = QComboBox()
        resolutions = list(dict.fromkeys(m["res"] for m in monitor["modes"]))
        self.res_combo.addItems(resolutions)
        idx = self.res_combo.findText(monitor["current_mode"])
        if idx >= 0:
            self.res_combo.setCurrentIndex(idx)
        self.res_combo.currentTextChanged.connect(self._on_res_change)
        res_row.addWidget(self.res_combo, 1)
        lay.addLayout(res_row)

        # Refresh rate selector
        rate_row = QHBoxLayout()
        rate_row.addWidget(QLabel("Refresh rate"))
        self.rate_combo = QComboBox()
        self._populate_rates(monitor["current_mode"])
        rate_row.addWidget(self.rate_combo, 1)
        lay.addLayout(rate_row)

        # Position
        pos_row = QHBoxLayout()
        pos_row.addWidget(QLabel("Position X"))
        self.x_spin = QSpinBox()
        self.x_spin.setRange(0, 9999)
        self.x_spin.setValue(monitor["x"])
        self.x_spin.setStyleSheet(f"background:{CARD2};color:{WHITE};border:1px solid {BORDER};border-radius:6px;padding:4px;")
        pos_row.addWidget(self.x_spin)
        pos_row.addWidget(QLabel("Y"))
        self.y_spin = QSpinBox()
        self.y_spin.setRange(0, 9999)
        self.y_spin.setValue(monitor["y"])
        self.y_spin.setStyleSheet(self.x_spin.styleSheet())
        pos_row.addWidget(self.y_spin)
        lay.addLayout(pos_row)

        # Buttons
        btn_row = QHBoxLayout()
        if not monitor["primary"]:
            set_primary_btn = QPushButton("Set as Primary")
            set_primary_btn.setStyleSheet(
                f"QPushButton{{background:{MG_DIM};color:white;border:none;border-radius:7px;padding:6px 14px;font-size:12px;}}"
                f"QPushButton:hover{{background:{MG};}}"
            )
            set_primary_btn.clicked.connect(self._set_primary)
            btn_row.addWidget(set_primary_btn)

        off_btn = QPushButton("Turn Off")
        off_btn.setStyleSheet(
            f"QPushButton{{background:transparent;color:{GREY};border:1px solid {GREY2};border-radius:7px;padding:6px 14px;font-size:12px;}}"
            f"QPushButton:hover{{color:{WHITE};border-color:{MG_DIM};}}"
        )
        off_btn.clicked.connect(lambda: self._toggle_off())
        btn_row.addWidget(off_btn)
        btn_row.addStretch()
        lay.addLayout(btn_row)

    def _populate_rates(self, res: str):
        self.rate_combo.clear()
        for mode in self.monitor["modes"]:
            if mode["res"] == res:
                self.rate_combo.addItems(mode["rates"])
                idx = self.rate_combo.findText(self.monitor["current_rate"])
                if idx >= 0:
                    self.rate_combo.setCurrentIndex(idx)
                break

    def _on_res_change(self, res):
        self._populate_rates(res)

    def _set_primary(self):
        try:
            run_xrandr("--output", self.monitor["name"], "--primary")
            self.primary_badge.setText("PRIMARY")
            self.primary_badge.show()
            self.changed.emit()
        except Exception as e:
            QMessageBox.warning(self, "Error", str(e))

    def _toggle_off(self):
        reply = QMessageBox.question(
            self, "Turn Off Display",
            f"Turn off {self.monitor['name']}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            run_xrandr("--output", self.monitor["name"], "--off")

    def build_xrandr_args(self):
        """Build xrandr args for applying this monitor's settings."""
        res  = self.res_combo.currentText()
        rate = self.rate_combo.currentText()
        x    = str(self.x_spin.value())
        y    = str(self.y_spin.value())
        args = [
            "--output", self.monitor["name"],
            "--mode", res,
            "--rate", rate,
            "--pos", f"{x}x{y}",
        ]
        return args


class DisplaySettings(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(QSS)
        self._monitors = []
        self._cards = []
        self._build_ui()
        self._load()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(14)

        # Header
        title = QLabel("Display")
        title.setStyleSheet(f"color:{MG_GLO};font-size:18px;font-weight:bold;")
        root.addWidget(title)

        # Monitor diagram area
        self._diagram = MonitorDiagram()
        self._diagram.setFixedHeight(160)
        root.addWidget(self._diagram)

        # Arrange hint
        hint = QLabel("Drag monitors to rearrange. Changes apply when you click Apply.")
        hint.setStyleSheet(f"color:{GREY};font-size:12px;")
        root.addWidget(hint)

        # Monitor cards scroll
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._cards_container = QWidget()
        self._cards_layout = QVBoxLayout(self._cards_container)
        self._cards_layout.setSpacing(10)
        self._cards_layout.setContentsMargins(0, 0, 0, 0)
        scroll.setWidget(self._cards_container)
        root.addWidget(scroll, 1)

        # Buttons
        btn_row = QHBoxLayout()
        detect_btn = QPushButton("Detect Displays")
        detect_btn.clicked.connect(self._load)
        apply_btn = QPushButton("Apply Changes")
        apply_btn.setStyleSheet(
            f"QPushButton{{background:{MG};color:white;border:none;border-radius:8px;padding:8px 22px;font-size:14px;font-weight:bold;}}"
            f"QPushButton:hover{{background:{MG_GLO};color:#000;}}"
        )
        apply_btn.clicked.connect(self._apply)
        btn_row.addWidget(detect_btn)
        btn_row.addStretch()
        btn_row.addWidget(apply_btn)
        root.addLayout(btn_row)

    def _load(self):
        # Clear existing cards
        while self._cards_layout.count():
            item = self._cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._cards = []
        self._monitors = get_display_info()
        if not self._monitors:
            lbl = QLabel("No displays detected. Make sure xrandr is installed.")
            lbl.setStyleSheet(f"color:{GREY};font-size:14px;")
            self._cards_layout.addWidget(lbl)
            return
        for m in self._monitors:
            card = MonitorCard(m, self._monitors)
            self._cards_layout.addWidget(card)
            self._cards.append(card)
        self._cards_layout.addStretch()
        self._diagram.set_monitors(self._monitors)

    def _apply(self):
        args = ["xrandr"]
        for card in self._cards:
            args.extend(card.build_xrandr_args())
        try:
            result = subprocess.run(args, capture_output=True, text=True)
            if result.returncode == 0:
                from PyQt6.QtWidgets import QMessageBox
                QMessageBox.information(self, "Display", "Display settings applied successfully.")
                self._load()
            else:
                QMessageBox.warning(self, "Error", result.stderr or "xrandr failed")
        except Exception as e:
            QMessageBox.warning(self, "Error", str(e))


class MonitorDiagram(QWidget):
    """Visual diagram showing monitor arrangement."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._monitors = []
        self.setStyleSheet(f"background:{CARD};border:1px solid {BORDER};border-radius:10px;")

    def set_monitors(self, monitors: list):
        self._monitors = monitors
        self.update()

    def paintEvent(self, event):
        if not self._monitors:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        W, H = self.width(), self.height()

        # Find total extent
        max_x = max(m["x"] + m["w"] for m in self._monitors)
        max_y = max(m["y"] + m["h"] for m in self._monitors)
        scale = min((W - 40) / max_x, (H - 40) / max_y) if max_x and max_y else 0.1
        off_x = 20; off_y = 20

        for m in self._monitors:
            rx = int(m["x"] * scale) + off_x
            ry = int(m["y"] * scale) + off_y
            rw = int(m["w"] * scale)
            rh = int(m["h"] * scale)
            # Fill
            color = QColor("#C026D3" if m["primary"] else "#2A2A2A")
            p.fillRect(rx, ry, rw, rh, color)
            # Border
            pen = QPen(QColor("#E879F9" if m["primary"] else "#555"), 1)
            p.setPen(pen)
            p.drawRect(rx, ry, rw, rh)
            # Label
            p.setPen(QColor("#F8F8F8"))
            fnt = p.font(); fnt.setPointSize(8); p.setFont(fnt)
            p.drawText(
                rx + 4, ry + 4, rw - 8, rh - 8,
                Qt.AlignmentFlag.AlignCenter,
                f"{m['name']}\n{m['current_mode']}"
            )
        p.end()


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    w = DisplaySettings()
    w.setWindowTitle("Display Settings — RaynOS")
    w.resize(600, 520)
    w.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
