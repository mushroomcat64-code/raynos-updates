#!/usr/bin/env python3
"""
RaynOS Music Dashboard
Spotify via Librespot (Premium) + kiosk browser fallback.
"""

import sys, os, subprocess, json
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QStackedWidget, QFrame, QLineEdit
)
from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal
from PyQt6.QtGui import QFont
import urllib.request

MAGENTA     = "#C026D3"
MAGENTA_DIM = "#86198F"
MAGENTA_GLO = "#E879F9"
BLACK       = "#0A0A0A"
DARK        = "#111111"
CARD        = "#1A1A1A"
WHITE       = "#FFFFFF"
GREY        = "#888888"
GREY_DIM    = "#333333"
GREEN       = "#1DB954"  # Spotify green

STYLE = f"""
QMainWindow, QWidget {{ background: {BLACK}; color: {WHITE}; font-family: 'Segoe UI','Ubuntu',sans-serif; }}
QLabel {{ color: {WHITE}; background: transparent; }}
QLineEdit {{
    background: {CARD}; color: {WHITE}; border: 1px solid {GREY_DIM};
    border-radius: 22px; padding: 10px 18px; font-size: 14px;
}}
QLineEdit:focus {{ border-color: {MAGENTA}; }}
"""

CONFIG_FILE = os.path.expanduser("~/.config/raynos/settings.json")
SPOTIFY_CFG = os.path.expanduser("~/.config/raynos/spotify.json")


def load_spotify_config():
    if os.path.exists(SPOTIFY_CFG):
        try:
            with open(SPOTIFY_CFG) as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_spotify_config(cfg):
    os.makedirs(os.path.dirname(SPOTIFY_CFG), exist_ok=True)
    with open(SPOTIFY_CFG, "w") as f:
        json.dump(cfg, f)


def librespot_running() -> bool:
    try:
        result = subprocess.run(["pgrep", "-x", "librespot"], capture_output=True)
        return result.returncode == 0
    except Exception:
        return False


# ── Login / Mode Select Page ──────────────────────────────────
class ModeSelectPage(QWidget):
    mode_selected = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(20)
        layout.setContentsMargins(60, 40, 60, 40)

        title = QLabel("RaynOS Music")
        title.setStyleSheet(f"color: {MAGENTA_GLO}; font-size: 32px; font-weight: bold;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        sub = QLabel("Choose how you want to listen")
        sub.setStyleSheet(f"color: {GREY}; font-size: 16px;")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(title)
        layout.addWidget(sub)
        layout.addSpacing(20)

        # Spotify Premium (native)
        spotify_btn = self._big_btn(
            "Spotify",
            "Native playback  ·  Premium required",
            GREEN
        )
        spotify_btn.clicked.connect(lambda: self.mode_selected.emit("spotify_native"))

        # Spotify Web (kiosk)
        spotify_web_btn = self._big_btn(
            "Spotify Web",
            "Opens in kiosk browser  ·  Free & Premium",
            "#1A8B3C"
        )
        spotify_web_btn.clicked.connect(lambda: self.mode_selected.emit("spotify_web"))

        # YouTube Music (kiosk)
        ytm_btn = self._big_btn(
            "YouTube Music",
            "Opens in kiosk browser",
            "#FF0000"
        )
        ytm_btn.clicked.connect(lambda: self.mode_selected.emit("ytmusic"))

        for btn in [spotify_btn, spotify_web_btn, ytm_btn]:
            layout.addWidget(btn)

    def _big_btn(self, name: str, desc: str, color: str) -> QPushButton:
        btn = QPushButton()
        btn.setFixedHeight(80)
        btn.setStyleSheet(f"""
            QPushButton {{
                background: {CARD}; color: {WHITE};
                border: 1px solid {GREY_DIM}; border-radius: 16px;
                text-align: left; padding: 0 20px;
                font-size: 16px; font-weight: bold;
            }}
            QPushButton:hover {{ border-color: {color}; }}
        """)
        inner = QWidget(btn)
        inner.setGeometry(0, 0, 600, 80)
        inner.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        il = QHBoxLayout(inner)
        il.setContentsMargins(20, 0, 20, 0)

        dot = QLabel("●")
        dot.setStyleSheet(f"color: {color}; font-size: 20px;")
        dot.setFixedWidth(30)

        text_col = QVBoxLayout()
        n = QLabel(name)
        n.setStyleSheet(f"color: {WHITE}; font-size: 17px; font-weight: bold;")
        d = QLabel(desc)
        d.setStyleSheet(f"color: {GREY}; font-size: 12px;")
        text_col.addWidget(n)
        text_col.addWidget(d)

        il.addWidget(dot)
        il.addLayout(text_col)
        il.addStretch()
        return btn


# ── Spotify Native Login ──────────────────────────────────────
class SpotifyLoginPage(QWidget):
    login_done = pyqtSignal()

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(16)
        layout.setContentsMargins(60, 40, 60, 40)

        title = QLabel("Spotify — Native Login")
        title.setStyleSheet(f"color: {GREEN}; font-size: 24px; font-weight: bold;")

        info = QLabel(
            "RaynOS uses Librespot for native Spotify playback.\n"
            "A Spotify Premium account is required."
        )
        info.setStyleSheet(f"color: {GREY}; font-size: 14px; line-height: 1.6;")
        info.setWordWrap(True)

        self.user_input = QLineEdit()
        self.user_input.setPlaceholderText("Spotify username or email")

        self.pw_input = QLineEdit()
        self.pw_input.setPlaceholderText("Spotify password")
        self.pw_input.setEchoMode(QLineEdit.EchoMode.Password)

        self.status = QLabel("")
        self.status.setStyleSheet(f"color: {GREY}; font-size: 13px;")

        login_btn = QPushButton("Connect to Spotify")
        login_btn.setStyleSheet(f"""
            QPushButton {{
                background: {GREEN}; color: white; border: none;
                border-radius: 24px; padding: 14px; font-size: 15px; font-weight: bold;
            }}
            QPushButton:hover {{ opacity: 0.9; }}
        """)
        login_btn.clicked.connect(self._login)

        back_btn = QPushButton("← Back")
        back_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {GREY};
                border: none; font-size: 13px;
            }}
            QPushButton:hover {{ color: {WHITE}; }}
        """)

        for w in [title, info, self.user_input, self.pw_input, self.status, login_btn, back_btn]:
            layout.addWidget(w)

    def _login(self):
        user = self.user_input.text().strip()
        pw   = self.pw_input.text().strip()
        if not user or not pw:
            self.status.setText("Please enter username and password.")
            return
        save_spotify_config({"username": user, "password": pw})
        self._start_librespot(user, pw)

    def _start_librespot(self, user, pw):
        self.status.setText("Connecting to Spotify...")
        try:
            # Kill existing
            subprocess.run(["pkill", "-x", "librespot"], capture_output=True)
            # Start Librespot
            subprocess.Popen([
                "librespot",
                "--name", "RaynOS",
                "--username", user,
                "--password", pw,
                "--backend", "pulseaudio",
                "--bitrate", "320",
                "--enable-volume-normalisation",
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            QTimer.singleShot(2000, self._check_connected)
        except FileNotFoundError:
            self.status.setText(
                "Librespot not found. Installing...\n"
                "Run: sudo apt install librespot"
            )

    def _check_connected(self):
        if librespot_running():
            self.status.setStyleSheet(f"color: #22C55E; font-size: 13px;")
            self.status.setText("Connected! RaynOS appears as a Spotify device.")
            QTimer.singleShot(1500, self.login_done.emit)
        else:
            self.status.setStyleSheet(f"color: #EF4444; font-size: 13px;")
            self.status.setText("Connection failed. Check credentials.")


# ── Spotify Player Page ───────────────────────────────────────
class SpotifyPlayerPage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(20)
        layout.setContentsMargins(40, 40, 40, 40)

        title = QLabel("Spotify Connected")
        title.setStyleSheet(f"color: {GREEN}; font-size: 24px; font-weight: bold;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        info = QLabel(
            "RaynOS is now visible as a Spotify Connect device.\n\n"
            "Open Spotify on your phone, tablet, or PC\n"
            "and select 'RaynOS' from the device list to\n"
            "play music through this computer."
        )
        info.setStyleSheet(f"color: {WHITE}; font-size: 15px; line-height: 1.8;")
        info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        info.setWordWrap(True)

        icon = QLabel("♫")
        icon.setStyleSheet(f"color: {GREEN}; font-size: 80px;")
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Now playing (polled from playerctl)
        self.now_playing = QLabel("Waiting for playback...")
        self.now_playing.setStyleSheet(f"color: {GREY}; font-size: 14px;")
        self.now_playing.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Controls
        ctrl_row = QHBoxLayout()
        for sym, cmd in [("⏮", "previous"), ("⏯", "play-pause"), ("⏭", "next")]:
            btn = QPushButton(sym)
            btn.setFixedSize(52, 52)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: {CARD}; color: {WHITE};
                    border: 1px solid {GREY_DIM}; border-radius: 26px; font-size: 20px;
                }}
                QPushButton:hover {{ border-color: {GREEN}; color: {GREEN}; }}
            """)
            c = cmd
            btn.clicked.connect(lambda _, c=c: subprocess.Popen(["playerctl", c]))
            ctrl_row.addWidget(btn)

        for w in [icon, title, info, self.now_playing]:
            layout.addWidget(w)
        layout.addLayout(ctrl_row)

        # Poll now-playing
        self._poll_timer = QTimer()
        self._poll_timer.timeout.connect(self._poll_now_playing)
        self._poll_timer.start(3000)

    def _poll_now_playing(self):
        try:
            r = subprocess.run(
                ["playerctl", "metadata", "--format",
                 "{{artist}} — {{title}}"],
                capture_output=True, text=True, timeout=2
            )
            text = r.stdout.strip()
            if text:
                self.now_playing.setText(f"♫  {text}")
        except Exception:
            pass


# ── Kiosk Page ────────────────────────────────────────────────
class KioskPage(QWidget):
    def __init__(self, url: str, name: str):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(16)
        layout.setContentsMargins(40, 40, 40, 40)

        title = QLabel(f"Opening {name}...")
        title.setStyleSheet(f"color: {WHITE}; font-size: 24px; font-weight: bold;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        info = QLabel(
            f"{name} will open in a full-screen browser window.\n"
            "Close it to return to RaynOS."
        )
        info.setStyleSheet(f"color: {GREY}; font-size: 14px; line-height: 1.6;")
        info.setAlignment(Qt.AlignmentFlag.AlignCenter)

        open_btn = QPushButton(f"Open {name}")
        open_btn.setStyleSheet(f"""
            QPushButton {{
                background: {MAGENTA}; color: white; border: none;
                border-radius: 12px; padding: 14px 32px;
                font-size: 16px; font-weight: bold;
            }}
            QPushButton:hover {{ background: {MAGENTA_GLO}; color: {BLACK}; }}
        """)
        open_btn.clicked.connect(lambda: subprocess.Popen([
            "brave-browser",
            f"--app={url}",
            "--start-fullscreen",
            "--disable-infobars",
        ]))

        for w in [title, info, open_btn]:
            layout.addWidget(w)


# ── Main Window ───────────────────────────────────────────────
class MusicDashboard(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("RaynOS Music")
        self.resize(700, 540)
        self.setStyleSheet(STYLE)
        self._setup_ui()

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)

        # Header
        header = QWidget()
        header.setFixedHeight(50)
        header.setStyleSheet(f"background: {DARK}; border-bottom: 1px solid {GREY_DIM};")
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(20, 0, 20, 0)
        h_title = QLabel("♫  RaynOS Music")
        h_title.setStyleSheet(f"color: {MAGENTA_GLO}; font-size: 18px; font-weight: bold;")
        h_layout.addWidget(h_title)
        h_layout.addStretch()
        root.addWidget(header)

        # Page stack
        self.stack = QStackedWidget()

        self.mode_page         = ModeSelectPage()
        self.spotify_login     = SpotifyLoginPage()
        self.spotify_player    = SpotifyPlayerPage()
        self.spotify_web_page  = KioskPage("https://open.spotify.com", "Spotify Web")
        self.ytm_page          = KioskPage("https://music.youtube.com", "YouTube Music")

        for p in [self.mode_page, self.spotify_login,
                  self.spotify_player, self.spotify_web_page, self.ytm_page]:
            self.stack.addWidget(p)

        self.mode_page.mode_selected.connect(self._on_mode)
        self.spotify_login.login_done.connect(lambda: self.stack.setCurrentWidget(self.spotify_player))

        root.addWidget(self.stack)

        # Auto-check for existing Librespot session
        if librespot_running():
            cfg = load_spotify_config()
            if cfg:
                self.stack.setCurrentWidget(self.spotify_player)

    def _on_mode(self, mode: str):
        if mode == "spotify_native":
            self.stack.setCurrentWidget(self.spotify_login)
        elif mode == "spotify_web":
            self.stack.setCurrentWidget(self.spotify_web_page)
        elif mode == "ytmusic":
            self.stack.setCurrentWidget(self.ytm_page)


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    w = MusicDashboard()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
