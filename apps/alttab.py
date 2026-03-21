#!/usr/bin/env python3
"""
RaynOS Alt+Tab Switcher
Visual thumbnail window switcher triggered by Alt+Tab.
Shows open windows with live previews, navigated by keyboard or click.
"""
import sys, os, subprocess
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *

MG="#C026D3"; MG_DIM="#86198F"; MG_GLO="#E879F9"
BLACK="#080808"; DARK="#111111"; CARD="#1A1A1A"
BORDER="#2A2A2A"; WHITE="#F8F8F8"; GREY="#666"

class WindowThumb(QFrame):
    selected = pyqtSignal(str)  # window id

    def __init__(self, wid, title, icon, parent=None):
        super().__init__(parent)
        self.wid = wid
        self._active = False
        self.setFixedSize(160, 120)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setStyleSheet(f"QFrame{{background:{CARD};border:1px solid {BORDER};border-radius:10px;}}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(6)
        # Screenshot / thumbnail
        self.thumb = QLabel()
        self.thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumb.setFixedHeight(72)
        self.thumb.setStyleSheet(f"background:{DARK};border-radius:6px;color:{GREY};font-size:26px;")
        self.thumb.setText(icon or "🪟")
        # Take actual screenshot of window
        self._capture(wid)
        # Title
        lbl = QLabel(title[:22] + ("…" if len(title) > 22 else ""))
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setStyleSheet(f"color:{WHITE};font-size:11px;background:transparent;")
        lay.addWidget(self.thumb)
        lay.addWidget(lbl)

    def _capture(self, wid):
        """Try to take a screenshot of the window."""
        try:
            result = subprocess.run(
                ["import", "-window", wid, "-resize", "144x68", "png:-"],
                capture_output=True, timeout=2
            )
            if result.returncode == 0 and result.stdout:
                pix = QPixmap()
                pix.loadFromData(result.stdout)
                if not pix.isNull():
                    self.thumb.setPixmap(
                        pix.scaled(144, 68,
                                   Qt.AspectRatioMode.KeepAspectRatio,
                                   Qt.TransformationMode.SmoothTransformation)
                    )
                    return
        except Exception:
            pass

    def set_active(self, active: bool):
        self._active = active
        if active:
            self.setStyleSheet(
                f"QFrame{{background:{CARD};border:2px solid {MG};"
                f"border-radius:10px;box-shadow:0 0 20px {MG_DIM};}}"
            )
        else:
            self.setStyleSheet(
                f"QFrame{{background:{CARD};border:1px solid {BORDER};border-radius:10px;}}"
            )

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.selected.emit(self.wid)


class AltTabSwitcher(QWidget):
    def __init__(self, windows: list):
        super().__init__()
        self.windows = windows
        self._idx = 0
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._build_ui()
        self._center()
        self.grabKeyboard()

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        # Background panel
        panel = QWidget()
        panel.setStyleSheet(
            f"background:rgba(10,10,10,.92);border:1px solid {BORDER};"
            f"border-radius:14px;"
        )
        lay = QVBoxLayout(panel)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)
        # Label
        lbl = QLabel("Switch Window")
        lbl.setStyleSheet(f"color:{GREY};font-size:12px;letter-spacing:1px;background:transparent;")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)
        # Thumbnails row
        row = QHBoxLayout()
        row.setSpacing(10)
        self._thumbs = []
        for wid, title, icon in self.windows:
            t = WindowThumb(wid, title, icon)
            t.selected.connect(self._activate_by_id)
            row.addWidget(t)
            self._thumbs.append(t)
        lay.addLayout(row)
        # Selected title
        self._title_lbl = QLabel()
        self._title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._title_lbl.setStyleSheet(f"color:{MG_GLO};font-size:13px;font-weight:600;background:transparent;")
        lay.addWidget(self._title_lbl)
        outer.addWidget(panel)
        self._update_selection()

    def _center(self):
        screen = QApplication.primaryScreen().geometry()
        self.adjustSize()
        self.move(
            screen.center().x() - self.width() // 2,
            screen.center().y() - self.height() // 2,
        )

    def _update_selection(self):
        for i, t in enumerate(self._thumbs):
            t.set_active(i == self._idx)
        if self.windows:
            self._title_lbl.setText(self.windows[self._idx][1])

    def keyReleaseEvent(self, e):
        if e.key() == Qt.Key.Key_Alt:
            self._confirm()

    def keyPressEvent(self, e):
        key = e.key()
        if key == Qt.Key.Key_Tab:
            if e.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                self._idx = (self._idx - 1) % len(self.windows)
            else:
                self._idx = (self._idx + 1) % len(self.windows)
            self._update_selection()
        elif key == Qt.Key.Key_Escape:
            self.close()
        elif key == Qt.Key.Key_Return:
            self._confirm()
        elif key == Qt.Key.Key_Left:
            self._idx = (self._idx - 1) % len(self.windows)
            self._update_selection()
        elif key == Qt.Key.Key_Right:
            self._idx = (self._idx + 1) % len(self.windows)
            self._update_selection()

    def _confirm(self):
        if self.windows:
            wid = self.windows[self._idx][0]
            self._activate(wid)
        self.close()

    def _activate_by_id(self, wid):
        self._activate(wid)
        self.close()

    def _activate(self, wid):
        try:
            subprocess.run(["wmctrl", "-ia", wid])
        except Exception:
            pass


def get_open_windows():
    """Get list of open windows via wmctrl."""
    windows = []
    try:
        result = subprocess.run(
            ["wmctrl", "-l", "-x"],
            capture_output=True, text=True
        )
        for line in result.stdout.splitlines():
            parts = line.split(None, 4)
            if len(parts) < 5:
                continue
            wid = parts[0]
            desktop = int(parts[1])
            if desktop == -1:  # skip sticky windows
                continue
            title = parts[4].strip()
            if not title or title in ("raynos-launcher", "Desktop"):
                continue
            # Pick icon based on class name
            cls = parts[2].lower()
            icon = "🪟"
            ico_map = {
                "alacritty": "🖥️", "code": "💻", "brave": "🦁",
                "discord": "💬", "obs": "🎬", "steam": "🎮",
                "raynos": "⬡", "thunar": "📁", "vlc": "🎵",
            }
            for k, v in ico_map.items():
                if k in cls: icon = v; break
            windows.append((wid, title, icon))
    except Exception:
        pass
    return windows


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    windows = get_open_windows()
    if not windows:
        sys.exit(0)
    switcher = AltTabSwitcher(windows)
    switcher.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
