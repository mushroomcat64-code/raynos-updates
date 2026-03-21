#!/usr/bin/env python3
"""
RaynOS First-Boot Wizard
Walks: Welcome → WiFi → Password → Optional Apps → Startup Sound → Finish
"""

import sys
import os
import json
import subprocess
import threading
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QLineEdit, QCheckBox, QProgressBar,
    QStackedWidget, QScrollArea, QFrame, QFileDialog, QSpacerItem,
    QSizePolicy
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt6.QtGui import QFont, QPixmap, QIcon, QPalette, QColor

# ── Theme ────────────────────────────────────────────────────
MAGENTA     = "#C026D3"
MAGENTA_DIM = "#86198F"
MAGENTA_GLO = "#E879F9"
BLACK       = "#0A0A0A"
DARK        = "#111111"
CARD        = "#1A1A1A"
WHITE       = "#FFFFFF"
GREY        = "#888888"
GREY_DIM    = "#333333"
SUCCESS     = "#22C55E"
ERROR       = "#EF4444"

CONFIG_DIR  = os.path.expanduser("~/.config/raynos")
CONFIG_FILE = os.path.join(CONFIG_DIR, "settings.json")
FLAG_FILE   = os.path.join(CONFIG_DIR, ".first_boot_done")

WIZARD_STYLE = f"""
QWidget {{ background: {BLACK}; color: {WHITE}; font-family: 'Segoe UI', 'Ubuntu', sans-serif; }}
QLabel {{ color: {WHITE}; background: transparent; }}
QLineEdit {{
    background: {CARD}; color: {WHITE};
    border: 1px solid {GREY_DIM}; border-radius: 10px;
    padding: 12px 16px; font-size: 14px;
}}
QLineEdit:focus {{ border-color: {MAGENTA}; }}
QCheckBox {{ color: {WHITE}; font-size: 14px; spacing: 10px; }}
QCheckBox::indicator {{
    width: 22px; height: 22px;
    border: 2px solid {GREY_DIM}; border-radius: 6px;
    background: {CARD};
}}
QCheckBox::indicator:checked {{
    background: {MAGENTA}; border-color: {MAGENTA};
    image: url(/usr/share/raynos/icons/check.png);
}}
QScrollArea {{ border: none; background: transparent; }}
QProgressBar {{
    background: {CARD}; border-radius: 6px; height: 12px; text-align: center;
    border: 1px solid {GREY_DIM};
}}
QProgressBar::chunk {{ background: {MAGENTA}; border-radius: 6px; }}
"""

# ── Optional App Definitions ─────────────────────────────────
OPTIONAL_APPS = [
    {
        "id":    "steam",
        "name":  "Steam",
        "desc":  "Gaming platform. PC only — skipped on Pi.",
        "icon":  "steam",
        "pc":    True,
        "pi":    False,
        "install": "flatpak install -y flathub com.valvesoftware.Steam"
    },
    {
        "id":    "obs",
        "name":  "OBS Studio",
        "desc":  "Screen recording and live streaming.",
        "icon":  "obs",
        "pc":    True,
        "pi":    True,
        "install": "flatpak install -y flathub com.obsproject.Studio"
    },
    {
        "id":    "epic",
        "name":  "Epic Games (Heroic)",
        "desc":  "Epic Games Library via Heroic Launcher. PC only.",
        "icon":  "epic",
        "pc":    True,
        "pi":    False,
        "install": "flatpak install -y flathub com.heroicgameslauncher.hgl"
    },
    {
        "id":    "unityhub",
        "name":  "Unity Hub",
        "desc":  "Unity game engine manager and project launcher.",
        "icon":  "unity",
        "pc":    True,
        "pi":    False,
        "install": (
            "wget -qO /tmp/unityhub.deb "
            "https://public-cdn.cloud.unity3d.com/hub/prod/UnityHub.AppImage && "
            "chmod +x /tmp/unityhub.deb && mv /tmp/unityhub.deb /usr/local/bin/unityhub"
        )
    },
    {
        "id":    "discord",
        "name":  "Discord",
        "desc":  "Voice, video and text chat platform.",
        "icon":  "discord",
        "pc":    True,
        "pi":    True,
        "install": "flatpak install -y flathub com.discordapp.Discord"
    },
]

def is_pi() -> bool:
    try:
        with open("/proc/cpuinfo") as f:
            return "Raspberry Pi" in f.read()
    except Exception:
        return False


# ── Background Install Worker ─────────────────────────────────
class InstallWorker(QThread):
    progress = pyqtSignal(int, str)   # percent, message
    finished = pyqtSignal(bool)       # success

    def __init__(self, app_ids: list):
        super().__init__()
        self.app_ids = app_ids
        self._pi = is_pi()

    def run(self):
        apps_to_install = [
            a for a in OPTIONAL_APPS
            if a["id"] in self.app_ids
            and (a["pi"] if self._pi else a["pc"])
        ]
        total = len(apps_to_install)
        if total == 0:
            self.finished.emit(True)
            return
        for i, app in enumerate(apps_to_install):
            pct = int((i / total) * 100)
            self.progress.emit(pct, f"Installing {app['name']}...")
            try:
                subprocess.run(
                    app["install"],
                    shell=True,
                    check=True,
                    capture_output=True
                )
            except subprocess.CalledProcessError:
                pass  # Log but continue
        self.progress.emit(100, "All done!")
        self.finished.emit(True)


# ── Page Base ─────────────────────────────────────────────────
class WizardPage(QWidget):
    def __init__(self, title: str, subtitle: str):
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(60, 40, 60, 40)
        root.setSpacing(0)

        # Title
        t = QLabel(title)
        t.setStyleSheet(f"color: {MAGENTA_GLO}; font-size: 32px; font-weight: bold;")
        root.addWidget(t)

        # Subtitle
        s = QLabel(subtitle)
        s.setStyleSheet(f"color: {GREY}; font-size: 15px; margin-top: 6px;")
        s.setWordWrap(True)
        root.addWidget(s)

        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background: {GREY_DIM}; margin: 20px 0;")
        root.addWidget(sep)

        # Content area
        self.content = QVBoxLayout()
        self.content.setSpacing(14)
        root.addLayout(self.content)
        root.addStretch()

    def is_valid(self) -> bool:
        return True

    def get_data(self) -> dict:
        return {}


# ── Page 0: Welcome ───────────────────────────────────────────
class WelcomePage(WizardPage):
    def __init__(self):
        super().__init__("Welcome to RaynOS", "Let's get your system set up. This will only take a few minutes.")
        logo = QLabel("⬡")
        logo.setStyleSheet(f"color: {MAGENTA}; font-size: 72px;")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.content.addWidget(logo)
        msg = QLabel(
            "RaynOS Pro will now guide you through:\n"
            "  •  Connecting to WiFi\n"
            "  •  Setting a login password\n"
            "  •  Choosing optional apps to install\n"
            "  •  Selecting a startup sound\n\n"
            "All installs happen automatically in the background."
        )
        msg.setStyleSheet(f"color: {WHITE}; font-size: 15px; line-height: 1.8;")
        self.content.addWidget(msg)


# ── Page 1: WiFi ─────────────────────────────────────────────
class WiFiPage(WizardPage):
    def __init__(self):
        super().__init__("Connect to WiFi", "Select your network and enter the password.")
        self.networks = []

        # Scan button
        scan_btn = QPushButton("  Scan for networks")
        scan_btn.setStyleSheet(f"""
            QPushButton {{
                background: {CARD}; color: {WHITE};
                border: 1px solid {GREY_DIM}; border-radius: 8px;
                padding: 10px 20px; font-size: 14px;
            }}
            QPushButton:hover {{ border-color: {MAGENTA}; }}
        """)
        scan_btn.clicked.connect(self._scan)
        self.content.addWidget(scan_btn)

        # Network list
        self.net_list = QVBoxLayout()
        self.net_list.setSpacing(6)
        self.content.addLayout(self.net_list)

        # SSID / Password manual entry
        self.ssid_input = QLineEdit()
        self.ssid_input.setPlaceholderText("Network name (SSID)")
        self.content.addWidget(self.ssid_input)

        self.pw_input = QLineEdit()
        self.pw_input.setPlaceholderText("WiFi password")
        self.pw_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.content.addWidget(self.pw_input)

        self.status = QLabel("")
        self.status.setStyleSheet(f"color: {GREY}; font-size: 13px;")
        self.content.addWidget(self.status)

        connect_btn = QPushButton("Connect")
        connect_btn.setStyleSheet(f"""
            QPushButton {{
                background: {MAGENTA}; color: white;
                border: none; border-radius: 8px;
                padding: 12px; font-size: 14px; font-weight: bold;
            }}
            QPushButton:hover {{ background: {MAGENTA_GLO}; color: {BLACK}; }}
        """)
        connect_btn.clicked.connect(self._connect)
        self.content.addWidget(connect_btn)

        skip_btn = QPushButton("Skip — connect later")
        skip_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {GREY};
                border: none; font-size: 13px;
            }}
            QPushButton:hover {{ color: {WHITE}; }}
        """)
        self.content.addWidget(skip_btn)

    def _scan(self):
        try:
            result = subprocess.run(
                ["nmcli", "-t", "-f", "SSID,SIGNAL", "dev", "wifi"],
                capture_output=True, text=True, timeout=10
            )
            networks = []
            for line in result.stdout.splitlines():
                parts = line.split(":")
                if len(parts) >= 2 and parts[0].strip():
                    networks.append((parts[0].strip(), parts[1].strip()))
            # Clear old
            for i in reversed(range(self.net_list.count())):
                w = self.net_list.itemAt(i).widget()
                if w:
                    w.deleteLater()
            for ssid, signal in networks[:8]:
                btn = QPushButton(f"  {ssid}   ({signal}%)")
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background: {CARD}; color: {WHITE};
                        border: 1px solid {GREY_DIM}; border-radius: 8px;
                        padding: 8px 14px; text-align: left; font-size: 13px;
                    }}
                    QPushButton:hover {{ border-color: {MAGENTA}; color: {MAGENTA_GLO}; }}
                """)
                btn.clicked.connect(lambda _, s=ssid: self.ssid_input.setText(s))
                self.net_list.addWidget(btn)
        except Exception as e:
            self.status.setText(f"Scan failed: {e}")

    def _connect(self):
        ssid = self.ssid_input.text().strip()
        pw   = self.pw_input.text().strip()
        if not ssid:
            self.status.setText("Please enter a network name.")
            return
        self.status.setText("Connecting...")
        try:
            subprocess.run(
                ["nmcli", "dev", "wifi", "connect", ssid, "password", pw],
                capture_output=True, text=True, timeout=20
            )
            self.status.setStyleSheet(f"color: {SUCCESS}; font-size: 13px;")
            self.status.setText(f"Connected to {ssid}")
        except Exception as e:
            self.status.setStyleSheet(f"color: {ERROR}; font-size: 13px;")
            self.status.setText(f"Connection failed: {e}")

    def get_data(self):
        return {"ssid": self.ssid_input.text()}


# ── Page 2: Password ──────────────────────────────────────────
class PasswordPage(WizardPage):
    def __init__(self):
        super().__init__("Set Login Password", "This password protects your account and lock screen.")
        self.pw1 = QLineEdit()
        self.pw1.setPlaceholderText("New password")
        self.pw1.setEchoMode(QLineEdit.EchoMode.Password)

        self.pw2 = QLineEdit()
        self.pw2.setPlaceholderText("Confirm password")
        self.pw2.setEchoMode(QLineEdit.EchoMode.Password)

        self.hint_label = QLabel("")
        self.hint_label.setStyleSheet(f"color: {GREY}; font-size: 13px;")

        skip_note = QLabel("Tip: You can skip this and set a password later in Settings.")
        skip_note.setStyleSheet(f"color: {GREY}; font-size: 12px;")
        skip_note.setWordWrap(True)

        self.content.addWidget(self.pw1)
        self.content.addWidget(self.pw2)
        self.content.addWidget(self.hint_label)
        self.content.addSpacing(10)
        self.content.addWidget(skip_note)

    def is_valid(self) -> bool:
        p1 = self.pw1.text()
        p2 = self.pw2.text()
        if not p1:
            return True  # Allow skip
        if p1 != p2:
            self.hint_label.setStyleSheet(f"color: {ERROR}; font-size: 13px;")
            self.hint_label.setText("Passwords do not match.")
            return False
        if len(p1) < 6:
            self.hint_label.setStyleSheet(f"color: {ERROR}; font-size: 13px;")
            self.hint_label.setText("Password must be at least 6 characters.")
            return False
        return True

    def get_data(self):
        return {"password": self.pw1.text()}

    def apply(self):
        pw = self.pw1.text()
        if pw:
            try:
                user = os.environ.get("USER", "raynos")
                proc = subprocess.run(
                    ["chpasswd"],
                    input=f"{user}:{pw}".encode(),
                    capture_output=True
                )
            except Exception:
                pass


# ── Page 3: Optional Apps ─────────────────────────────────────
class AppsPage(WizardPage):
    def __init__(self):
        super().__init__("Optional Apps", "Choose what to install. Downloads happen after setup, in the background.")
        self._pi = is_pi()
        self.checkboxes = {}
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFixedHeight(320)
        inner = QWidget()
        inner_layout = QVBoxLayout(inner)
        inner_layout.setSpacing(10)
        inner_layout.setContentsMargins(0, 0, 0, 0)

        for app in OPTIONAL_APPS:
            # Hide Pi-incompatible apps on Pi
            if self._pi and not app["pi"]:
                continue
            row = QWidget()
            row.setStyleSheet(f"""
                QWidget {{
                    background: {CARD};
                    border: 1px solid {GREY_DIM};
                    border-radius: 12px;
                    padding: 4px;
                }}
            """)
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(14, 10, 14, 10)
            row_layout.setSpacing(14)

            cb = QCheckBox()
            self.checkboxes[app["id"]] = cb

            text_col = QVBoxLayout()
            name = QLabel(app["name"])
            name.setStyleSheet(f"color: {WHITE}; font-size: 14px; font-weight: bold;")
            desc = QLabel(app["desc"])
            desc.setStyleSheet(f"color: {GREY}; font-size: 12px;")
            text_col.addWidget(name)
            text_col.addWidget(desc)

            row_layout.addWidget(cb)
            row_layout.addLayout(text_col)
            row_layout.addStretch()
            inner_layout.addWidget(row)

        scroll.setWidget(inner)
        self.content.addWidget(scroll)

        all_btn = QPushButton("Select All")
        all_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {MAGENTA_GLO};
                border: 1px solid {MAGENTA_DIM}; border-radius: 8px;
                padding: 8px 16px; font-size: 13px;
            }}
            QPushButton:hover {{ background: {MAGENTA_DIM}; color: white; }}
        """)
        all_btn.clicked.connect(self._select_all)
        self.content.addWidget(all_btn)

    def _select_all(self):
        for cb in self.checkboxes.values():
            cb.setChecked(True)

    def get_data(self):
        return {"apps": [aid for aid, cb in self.checkboxes.items() if cb.isChecked()]}


# ── Page 4: Startup Sound ─────────────────────────────────────
class SoundPage(WizardPage):
    def __init__(self):
        super().__init__("Startup Sound", "Choose a sound that plays every time RaynOS boots.")
        self.sound_path = ""

        choose_btn = QPushButton("  Browse for audio file...")
        choose_btn.setStyleSheet(f"""
            QPushButton {{
                background: {CARD}; color: {WHITE};
                border: 1px solid {GREY_DIM}; border-radius: 10px;
                padding: 14px 20px; font-size: 14px;
            }}
            QPushButton:hover {{ border-color: {MAGENTA}; }}
        """)
        choose_btn.clicked.connect(self._browse)

        self.path_label = QLabel("No file selected")
        self.path_label.setStyleSheet(f"color: {GREY}; font-size: 13px;")

        preview_btn = QPushButton("Preview")
        preview_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {MAGENTA_GLO};
                border: 1px solid {MAGENTA_DIM}; border-radius: 8px;
                padding: 8px 16px; font-size: 13px;
            }}
            QPushButton:hover {{ background: {MAGENTA_DIM}; color: white; }}
        """)
        preview_btn.clicked.connect(self._preview)

        skip_note = QLabel(
            "Supported: .mp3, .wav, .ogg, .flac\n"
            "You can also place a file at ~/Music/raynos-startup.mp3 at any time."
        )
        skip_note.setStyleSheet(f"color: {GREY}; font-size: 12px; line-height: 1.6;")

        self.content.addWidget(choose_btn)
        self.content.addWidget(self.path_label)
        self.content.addWidget(preview_btn)
        self.content.addSpacing(10)
        self.content.addWidget(skip_note)

    def _browse(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Startup Sound", os.path.expanduser("~/Music"),
            "Audio Files (*.mp3 *.wav *.ogg *.flac)"
        )
        if path:
            self.sound_path = path
            self.path_label.setText(os.path.basename(path))
            self.path_label.setStyleSheet(f"color: {SUCCESS}; font-size: 13px;")

    def _preview(self):
        if self.sound_path:
            subprocess.Popen(["paplay", self.sound_path], start_new_session=True)

    def get_data(self):
        return {"startup_sound": self.sound_path}


# ── Page 5: Installing ────────────────────────────────────────
class InstallingPage(WizardPage):
    def __init__(self):
        super().__init__("Installing Apps", "Sit back — this happens automatically.")
        self.progress = QProgressBar()
        self.progress.setFixedHeight(14)

        self.status_label = QLabel("Preparing...")
        self.status_label.setStyleSheet(f"color: {GREY}; font-size: 13px;")

        self.log_label = QLabel("")
        self.log_label.setStyleSheet(f"color: {GREY_DIM}; font-size: 12px;")

        self.content.addWidget(self.progress)
        self.content.addWidget(self.status_label)
        self.content.addWidget(self.log_label)

    def set_progress(self, pct: int, msg: str):
        self.progress.setValue(pct)
        self.status_label.setText(msg)


# ── Page 6: Done ──────────────────────────────────────────────
class DonePage(WizardPage):
    def __init__(self):
        super().__init__("You're all set!", "RaynOS is ready to use.")
        check = QLabel("✓")
        check.setStyleSheet(f"color: {SUCCESS}; font-size: 72px;")
        check.setAlignment(Qt.AlignmentFlag.AlignCenter)

        msg = QLabel(
            "Your optional apps are being installed in the background.\n"
            "You can track progress in the App Store.\n\n"
            "RaynOS launcher will open now."
        )
        msg.setStyleSheet(f"color: {WHITE}; font-size: 15px; line-height: 1.8;")
        msg.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.content.addWidget(check)
        self.content.addWidget(msg)


# ── Main Wizard Window ─────────────────────────────────────────
class FirstBootWizard(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("RaynOS Setup")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.showFullScreen()
        self.setStyleSheet(WIZARD_STYLE)
        self._collected = {}
        self._setup_ui()

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Progress dots
        self.dot_bar = self._make_dot_bar(7)
        root.addWidget(self.dot_bar)

        # Pages
        self.stack = QStackedWidget()
        self.pages = [
            WelcomePage(),
            WiFiPage(),
            PasswordPage(),
            AppsPage(),
            SoundPage(),
            InstallingPage(),
            DonePage(),
        ]
        for p in self.pages:
            self.stack.addWidget(p)
        root.addWidget(self.stack, 1)

        # Nav buttons
        nav = QWidget()
        nav.setStyleSheet(f"background: {DARK}; border-top: 1px solid {GREY_DIM};")
        nav.setFixedHeight(70)
        nav_layout = QHBoxLayout(nav)
        nav_layout.setContentsMargins(40, 0, 40, 0)

        self.back_btn = QPushButton("← Back")
        self.back_btn.setFixedWidth(120)
        self.back_btn.setEnabled(False)
        self.back_btn.clicked.connect(self._back)

        self.next_btn = QPushButton("Next →")
        self.next_btn.setFixedWidth(160)
        self.next_btn.setStyleSheet(f"""
            QPushButton {{
                background: {MAGENTA}; color: white;
                border: none; border-radius: 10px;
                padding: 10px; font-size: 15px; font-weight: bold;
            }}
            QPushButton:hover {{ background: {MAGENTA_GLO}; color: {BLACK}; }}
            QPushButton:disabled {{ background: {GREY_DIM}; color: {GREY}; }}
        """)
        self.next_btn.clicked.connect(self._next)

        nav_layout.addWidget(self.back_btn)
        nav_layout.addStretch()
        nav_layout.addWidget(self.next_btn)
        root.addWidget(nav)

        self._current = 0
        self._update_nav()

    def _make_dot_bar(self, count):
        w = QWidget()
        w.setFixedHeight(36)
        w.setStyleSheet(f"background: {DARK};")
        layout = QHBoxLayout(w)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(8)
        self.dots = []
        labels = ["Welcome", "WiFi", "Password", "Apps", "Sound", "Installing", "Done"]
        for i in range(count):
            d = QLabel(labels[i] if i < len(labels) else "")
            d.setStyleSheet(f"color: {GREY}; font-size: 11px;")
            d.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(d)
            self.dots.append(d)
        return w

    def _update_nav(self):
        idx = self._current
        self.stack.setCurrentIndex(idx)
        self.back_btn.setEnabled(idx > 0 and idx < 5)
        if idx == len(self.pages) - 1:
            self.next_btn.setText("Launch RaynOS")
        elif idx == 5:
            self.next_btn.setEnabled(False)
        else:
            self.next_btn.setText("Next →")
            self.next_btn.setEnabled(True)
        # Update dots
        for i, d in enumerate(self.dots):
            if i == idx:
                d.setStyleSheet(f"color: {MAGENTA_GLO}; font-size: 11px; font-weight: bold;")
            elif i < idx:
                d.setStyleSheet(f"color: {GREY}; font-size: 11px; text-decoration: line-through;")
            else:
                d.setStyleSheet(f"color: {GREY_DIM}; font-size: 11px;")

    def _next(self):
        page = self.pages[self._current]
        if not page.is_valid():
            return
        self._collected.update(page.get_data())

        if self._current == 2:  # Password page
            page.apply()

        if self._current == 4:  # Sound page — begin install
            self._save_config()
            self._current = 5
            self._update_nav()
            self._start_install()
            return

        if self._current == len(self.pages) - 1:
            self._finish()
            return

        self._current += 1
        self._update_nav()

    def _back(self):
        if self._current > 0:
            self._current -= 1
            self._update_nav()

    def _save_config(self):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        cfg = {
            "startup_sound": self._collected.get("startup_sound", ""),
            "wallpaper":     "/usr/share/raynos/wallpapers/default.jpg",
            "taskbar_color": MAGENTA,
            "theme":         "dark",
        }
        with open(CONFIG_FILE, "w") as f:
            json.dump(cfg, f, indent=2)

        # Copy startup sound
        sound = self._collected.get("startup_sound", "")
        if sound and os.path.exists(sound):
            dest_dir = os.path.expanduser("~/Music")
            os.makedirs(dest_dir, exist_ok=True)
            ext = os.path.splitext(sound)[1]
            dest = os.path.join(dest_dir, f"raynos-startup{ext}")
            import shutil
            shutil.copy2(sound, dest)

    def _start_install(self):
        apps = self._collected.get("apps", [])
        install_page = self.pages[5]
        self.worker = InstallWorker(apps)
        self.worker.progress.connect(install_page.set_progress)
        self.worker.finished.connect(self._install_done)
        self.worker.start()

    def _install_done(self, success):
        self._current = 6
        self._update_nav()
        QTimer.singleShot(3000, self._finish)

    def _finish(self):
        # Mark first boot complete
        with open(FLAG_FILE, "w") as f:
            f.write("done")
        # Launch main launcher
        subprocess.Popen(["raynos-launcher"], start_new_session=True)
        self.close()


# ── Entry Point ───────────────────────────────────────────────
def main():
    # Only run wizard if first boot flag is absent
    flag = os.path.join(CONFIG_DIR, ".first_boot_done")
    if os.path.exists(flag):
        # Not first boot — launch launcher directly
        os.execvp("raynos-launcher", ["raynos-launcher"])
        return
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = FirstBootWizard()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
