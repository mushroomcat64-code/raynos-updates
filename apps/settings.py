#!/usr/bin/env python3
"""
RaynOS Settings App
Windows-style settings with magenta/black/white theme.
"""

import sys, os, json, subprocess
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QLabel, QPushButton, QListWidget, QListWidgetItem, QStackedWidget,
    QLineEdit, QSlider, QFileDialog, QColorDialog, QFrame, QScrollArea,
    QCheckBox, QComboBox
)
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QColor, QPixmap, QIcon, QPalette, QBrush

MAGENTA     = "#C026D3"
MAGENTA_DIM = "#86198F"
MAGENTA_GLO = "#E879F9"
BLACK       = "#0A0A0A"
DARK        = "#111111"
CARD        = "#1A1A1A"
CARD2       = "#222222"
WHITE       = "#FFFFFF"
GREY        = "#888888"
GREY_DIM    = "#333333"
SUCCESS     = "#22C55E"

CONFIG_FILE = os.path.expanduser("~/.config/raynos/settings.json")

STYLE = f"""
QMainWindow, QWidget {{ background: {BLACK}; color: {WHITE}; font-family: 'Segoe UI','Ubuntu',sans-serif; }}
QLabel {{ color: {WHITE}; background: transparent; }}
QListWidget {{
    background: {DARK}; border: none; border-right: 1px solid {GREY_DIM};
    font-size: 14px; outline: none;
}}
QListWidget::item {{
    padding: 14px 20px; color: {GREY}; border-radius: 0;
}}
QListWidget::item:selected {{
    background: {MAGENTA_DIM}; color: {WHITE};
    border-left: 3px solid {MAGENTA};
}}
QListWidget::item:hover {{ background: {CARD}; color: {WHITE}; }}
QLineEdit {{
    background: {CARD}; color: {WHITE};
    border: 1px solid {GREY_DIM}; border-radius: 8px;
    padding: 10px 14px; font-size: 14px;
}}
QLineEdit:focus {{ border-color: {MAGENTA}; }}
QComboBox {{
    background: {CARD}; color: {WHITE};
    border: 1px solid {GREY_DIM}; border-radius: 8px;
    padding: 8px 12px; font-size: 14px; min-width: 200px;
}}
QComboBox::drop-down {{ border: none; }}
QComboBox QAbstractItemView {{
    background: {CARD2}; color: {WHITE}; selection-background-color: {MAGENTA_DIM};
}}
QCheckBox {{ color: {WHITE}; font-size: 14px; spacing: 10px; }}
QCheckBox::indicator {{
    width: 20px; height: 20px;
    border: 2px solid {GREY_DIM}; border-radius: 5px;
    background: {CARD};
}}
QCheckBox::indicator:checked {{ background: {MAGENTA}; border-color: {MAGENTA}; }}
QScrollArea {{ border: none; background: transparent; }}
"""

def load_config():
    defaults = {
        "wallpaper":      "",
        "taskbar_color":  MAGENTA,
        "theme":          "dark",
        "startup_sound":  "",
        "bluetooth":      True,
        "auto_update":    True,
        "taskbar_pos":    "bottom",
    }
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE) as f:
                saved = json.load(f)
                defaults.update(saved)
        except Exception:
            pass
    return defaults

def save_config(cfg: dict):
    os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        json.dump(cfg, f, indent=2)


def section_title(text):
    lbl = QLabel(text)
    lbl.setStyleSheet(f"color: {MAGENTA_GLO}; font-size: 18px; font-weight: bold; margin-bottom: 4px;")
    return lbl

def row_label(text):
    lbl = QLabel(text)
    lbl.setStyleSheet(f"color: {WHITE}; font-size: 14px;")
    lbl.setFixedWidth(220)
    return lbl

def sub_label(text):
    lbl = QLabel(text)
    lbl.setStyleSheet(f"color: {GREY}; font-size: 12px;")
    return lbl

def divider():
    f = QFrame()
    f.setFrameShape(QFrame.Shape.HLine)
    f.setStyleSheet(f"color: {GREY_DIM}; margin: 8px 0;")
    return f

def save_btn():
    b = QPushButton("Save Changes")
    b.setStyleSheet(f"""
        QPushButton {{
            background: {MAGENTA}; color: white; border: none;
            border-radius: 8px; padding: 10px 24px; font-size: 14px; font-weight: bold;
        }}
        QPushButton:hover {{ background: {MAGENTA_GLO}; color: {BLACK}; }}
    """)
    return b


# ── Settings Panels ───────────────────────────────────────────

class PersonalisePage(QWidget):
    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        layout = QVBoxLayout(inner)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(16)
        layout.addWidget(section_title("Personalise"))
        layout.addWidget(divider())

        # Wallpaper
        wp_row = QHBoxLayout()
        wp_row.addWidget(row_label("Wallpaper"))
        wp_col = QVBoxLayout()
        self.wp_label = QLabel(cfg.get("wallpaper") or "Default")
        self.wp_label.setStyleSheet(f"color: {GREY}; font-size: 13px;")
        wp_btn = QPushButton("Browse...")
        wp_btn.setFixedWidth(120)
        wp_btn.clicked.connect(self._pick_wallpaper)
        wp_col.addWidget(self.wp_label)
        wp_col.addWidget(wp_btn)
        wp_row.addLayout(wp_col)
        layout.addLayout(wp_row)

        # Taskbar colour
        tc_row = QHBoxLayout()
        tc_row.addWidget(row_label("Taskbar colour"))
        tc_col = QVBoxLayout()
        self.colour_preview = QLabel("          ")
        self.colour_preview.setFixedSize(80, 30)
        self._set_colour_preview(cfg.get("taskbar_color", MAGENTA))
        colour_btn = QPushButton("Pick colour...")
        colour_btn.setFixedWidth(120)
        colour_btn.clicked.connect(self._pick_colour)
        tc_col.addWidget(self.colour_preview)
        tc_col.addWidget(colour_btn)
        tc_row.addLayout(tc_col)
        layout.addLayout(tc_row)

        # Taskbar position
        pos_row = QHBoxLayout()
        pos_row.addWidget(row_label("Taskbar position"))
        self.pos_combo = QComboBox()
        self.pos_combo.addItems(["Bottom", "Top"])
        self.pos_combo.setCurrentText(cfg.get("taskbar_pos", "bottom").capitalize())
        pos_row.addWidget(self.pos_combo)
        layout.addLayout(pos_row)

        layout.addWidget(divider())
        sb = save_btn()
        sb.clicked.connect(self._save)
        layout.addWidget(sb)
        layout.addStretch()
        scroll.setWidget(inner)
        QVBoxLayout(self).addWidget(scroll)

    def _pick_wallpaper(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Wallpaper",
            os.path.expanduser("~/Pictures"),
            "Images (*.jpg *.jpeg *.png *.bmp *.webp)"
        )
        if path:
            self.cfg["wallpaper"] = path
            self.wp_label.setText(os.path.basename(path))
            self.wp_label.setStyleSheet(f"color: {SUCCESS}; font-size: 13px;")

    def _pick_colour(self):
        col = QColorDialog.getColor(QColor(self.cfg.get("taskbar_color", MAGENTA)), self)
        if col.isValid():
            self.cfg["taskbar_color"] = col.name()
            self._set_colour_preview(col.name())

    def _set_colour_preview(self, hex_col):
        self.colour_preview.setStyleSheet(
            f"background: {hex_col}; border-radius: 6px; border: 1px solid #555;"
        )

    def _save(self):
        self.cfg["taskbar_pos"] = self.pos_combo.currentText().lower()
        save_config(self.cfg)
        subprocess.Popen(["raynos-apply-theme"], start_new_session=True)


class SoundPage(QWidget):
    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(16)
        layout.addWidget(section_title("Sound"))
        layout.addWidget(divider())

        row = QHBoxLayout()
        row.addWidget(row_label("Startup sound"))
        col = QVBoxLayout()
        self.snd_label = QLabel(os.path.basename(cfg.get("startup_sound","")) or "Default")
        self.snd_label.setStyleSheet(f"color: {GREY}; font-size: 13px;")
        snd_btn = QPushButton("Browse...")
        snd_btn.setFixedWidth(120)
        snd_btn.clicked.connect(self._pick_sound)
        preview_btn = QPushButton("Preview")
        preview_btn.setFixedWidth(120)
        preview_btn.clicked.connect(self._preview)
        col.addWidget(self.snd_label)
        col.addWidget(snd_btn)
        col.addWidget(preview_btn)
        row.addLayout(col)
        layout.addLayout(row)
        layout.addWidget(divider())
        sb = save_btn()
        sb.clicked.connect(lambda: save_config(self.cfg))
        layout.addWidget(sb)
        layout.addStretch()

    def _pick_sound(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Startup Sound",
            os.path.expanduser("~/Music"),
            "Audio (*.mp3 *.wav *.ogg *.flac)"
        )
        if path:
            self.cfg["startup_sound"] = path
            self.snd_label.setText(os.path.basename(path))

    def _preview(self):
        p = self.cfg.get("startup_sound","")
        if p and os.path.exists(p):
            subprocess.Popen(["paplay", p], start_new_session=True)


class SecurityPage(QWidget):
    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(16)
        layout.addWidget(section_title("Security & Privacy"))
        layout.addWidget(divider())

        layout.addWidget(row_label("Change password"))
        self.pw_current = QLineEdit(); self.pw_current.setPlaceholderText("Current password"); self.pw_current.setEchoMode(QLineEdit.EchoMode.Password)
        self.pw_new     = QLineEdit(); self.pw_new.setPlaceholderText("New password");     self.pw_new.setEchoMode(QLineEdit.EchoMode.Password)
        self.pw_confirm = QLineEdit(); self.pw_confirm.setPlaceholderText("Confirm new"); self.pw_confirm.setEchoMode(QLineEdit.EchoMode.Password)
        self.pw_status  = QLabel(""); self.pw_status.setStyleSheet(f"color:{GREY};font-size:12px;")

        pw_btn = QPushButton("Change Password")
        pw_btn.setStyleSheet(f"""
            QPushButton {{
                background: {CARD}; color: {WHITE};
                border: 1px solid {GREY_DIM}; border-radius: 8px;
                padding: 10px 20px; font-size: 14px;
            }}
            QPushButton:hover {{ border-color: {MAGENTA}; }}
        """)
        pw_btn.clicked.connect(self._change_pw)

        for w in [self.pw_current, self.pw_new, self.pw_confirm, self.pw_status, pw_btn]:
            layout.addWidget(w)
        layout.addWidget(divider())

        # Lock screen toggle
        lock_row = QHBoxLayout()
        lock_row.addWidget(row_label("Auto lock screen"))
        self.lock_cb = QCheckBox()
        self.lock_cb.setChecked(cfg.get("auto_lock", True))
        lock_row.addWidget(self.lock_cb)
        layout.addLayout(lock_row)

        layout.addStretch()

    def _change_pw(self):
        if self.pw_new.text() != self.pw_confirm.text():
            self.pw_status.setText("Passwords do not match."); return
        if len(self.pw_new.text()) < 6:
            self.pw_status.setText("Password too short (min 6)."); return
        try:
            user = os.environ.get("USER","raynos")
            subprocess.run(["chpasswd"],
                           input=f"{user}:{self.pw_new.text()}".encode(),
                           check=True)
            self.pw_status.setStyleSheet(f"color:{SUCCESS};font-size:12px;")
            self.pw_status.setText("Password changed successfully.")
        except Exception as e:
            self.pw_status.setStyleSheet(f"color:#EF4444;font-size:12px;")
            self.pw_status.setText(f"Failed: {e}")


class BluetoothPage(QWidget):
    def __init__(self, cfg):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(16)
        layout.addWidget(section_title("Bluetooth"))
        layout.addWidget(divider())

        open_btn = QPushButton("Open Bluetooth Manager")
        open_btn.setStyleSheet(f"""
            QPushButton {{
                background: {MAGENTA}; color: white; border: none;
                border-radius: 8px; padding: 12px 24px; font-size: 14px; font-weight: bold;
            }}
            QPushButton:hover {{ background: {MAGENTA_GLO}; color: {BLACK}; }}
        """)
        open_btn.clicked.connect(lambda: subprocess.Popen(["blueman-manager"]))
        layout.addWidget(open_btn)

        info = QLabel(
            "Pair headphones, keyboards, mice and other Bluetooth devices.\n"
            "Bluetooth audio is supported via PipeWire."
        )
        info.setStyleSheet(f"color: {GREY}; font-size: 14px; line-height: 1.6;")
        info.setWordWrap(True)
        layout.addWidget(info)
        layout.addStretch()


class AboutPage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(16)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        logo = QLabel("⬡")
        logo.setStyleSheet(f"color: {MAGENTA}; font-size: 72px;")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)

        name = QLabel("RaynOS Pro")
        name.setStyleSheet(f"color: {MAGENTA_GLO}; font-size: 28px; font-weight: bold;")
        name.setAlignment(Qt.AlignmentFlag.AlignCenter)

        info_lines = [
            ("Version",     "1.0.0"),
            ("Base",        "Debian 12 Bookworm"),
            ("Kernel",      subprocess.getoutput("uname -r")),
            ("Architecture",subprocess.getoutput("uname -m")),
            ("Hostname",    subprocess.getoutput("hostname")),
        ]
        for label, value in info_lines:
            row = QHBoxLayout()
            l = QLabel(label)
            l.setStyleSheet(f"color: {GREY}; font-size: 14px;"); l.setFixedWidth(180)
            v = QLabel(value)
            v.setStyleSheet(f"color: {WHITE}; font-size: 14px;")
            row.addWidget(l); row.addWidget(v); row.addStretch()
            layout.addLayout(row)

        update_btn = QPushButton("Check for Updates")
        update_btn.setStyleSheet(f"""
            QPushButton {{
                background: {CARD}; color: {WHITE}; border: 1px solid {GREY_DIM};
                border-radius: 8px; padding: 10px 24px; font-size: 14px;
            }}
            QPushButton:hover {{ border-color: {MAGENTA}; }}
        """)
        update_btn.clicked.connect(lambda: subprocess.Popen(["raynos-update"]))

        layout.insertWidget(0, logo)
        layout.insertWidget(1, name)
        layout.addWidget(update_btn)
        layout.addStretch()


# ── Main Window ───────────────────────────────────────────────
class SettingsApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("RaynOS Settings")
        self.resize(900, 620)
        self.setStyleSheet(STYLE)
        self.cfg = load_config()
        self._setup_ui()

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setSpacing(0)
        root.setContentsMargins(0, 0, 0, 0)

        # Sidebar
        sidebar = QListWidget()
        sidebar.setFixedWidth(210)
        nav_items = [
            ("Personalise",   self._page_personalise),
            ("Sound",         self._page_sound),
            ("Security",      self._page_security),
            ("Bluetooth",     self._page_bluetooth),
            ("About RaynOS",  self._page_about),
        ]
        for label, _ in nav_items:
            item = QListWidgetItem(label)
            sidebar.addItem(item)
        sidebar.setCurrentRow(0)
        sidebar.currentRowChanged.connect(self._on_nav)
        root.addWidget(sidebar)

        # Content
        self.stack = QStackedWidget()
        self.panels = [
            PersonalisePage(self.cfg),
            SoundPage(self.cfg),
            SecurityPage(self.cfg),
            BluetoothPage(self.cfg),
            AboutPage(),
        ]
        for p in self.panels:
            self.stack.addWidget(p)
        root.addWidget(self.stack, 1)

    def _on_nav(self, idx):
        self.stack.setCurrentIndex(idx)

    def _page_personalise(self): pass
    def _page_sound(self): pass
    def _page_security(self): pass
    def _page_bluetooth(self): pass
    def _page_about(self): pass


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    w = SettingsApp()
    w.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
