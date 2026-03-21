#!/usr/bin/env python3
"""
RaynOS USB Daemon
Watches for USB mounts, scans for install packages,
and prompts the user via a GUI dialog.
"""

import os
import sys
import json
import subprocess
import time
import threading
from pathlib import Path
from PyQt6.QtWidgets import (
    QApplication, QDialog, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QCheckBox, QScrollArea, QWidget, QFrame
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QObject
import pyinotify

MAGENTA     = "#C026D3"
MAGENTA_DIM = "#86198F"
BLACK       = "#0A0A0A"
DARK        = "#111111"
CARD        = "#1A1A1A"
WHITE       = "#FFFFFF"
GREY        = "#888888"
GREY_DIM    = "#333333"
SUCCESS     = "#22C55E"
WARN        = "#F59E0B"

INSTALL_PATTERNS = {
    "*.deb":        "Debian package",
    "*.AppImage":   "AppImage application",
    "*.sh":         "Shell installer",
    "*.run":        "Runnable installer",
    "setup.py":     "Python setup",
    "install.sh":   "Shell installer",
    "*.flatpak":    "Flatpak package",
    "*.snap":       "Snap package",
}

MEDIA_EXTENSIONS = {".jpg",".jpeg",".png",".gif",".mp4",".mkv",".avi",".mp3",".wav",".flac"}
DOC_EXTENSIONS   = {".pdf",".docx",".xlsx",".txt",".md"}


DIALOG_STYLE = f"""
QDialog, QWidget {{ background: {BLACK}; color: {WHITE}; font-family: 'Segoe UI','Ubuntu',sans-serif; }}
QLabel {{ color: {WHITE}; background: transparent; }}
QCheckBox {{ color: {WHITE}; font-size: 14px; spacing: 10px; }}
QCheckBox::indicator {{
    width: 20px; height: 20px;
    border: 2px solid {GREY_DIM}; border-radius: 5px; background: {CARD};
}}
QCheckBox::indicator:checked {{ background: {MAGENTA}; border-color: {MAGENTA}; }}
QScrollArea {{ border: none; background: transparent; }}
"""


class InstallPromptDialog(QDialog):
    """Shows a dialog listing discovered install packages from USB."""

    def __init__(self, mount_point: str, packages: list):
        super().__init__()
        self.setWindowTitle("USB Drive Detected — RaynOS")
        self.setMinimumWidth(520)
        self.setStyleSheet(DIALOG_STYLE)
        self.packages = packages
        self.checkboxes = {}
        self._setup_ui(mount_point, packages)

    def _setup_ui(self, mount_point: str, packages: list):
        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        layout.setContentsMargins(24, 24, 24, 24)

        # Header
        title = QLabel("USB Drive Detected")
        title.setStyleSheet(f"color: {MAGENTA}; font-size: 20px; font-weight: bold;")

        drive_label = QLabel(f"Drive: {mount_point}")
        drive_label.setStyleSheet(f"color: {GREY}; font-size: 13px;")

        sub = QLabel("The following install packages were found. Select which to install:")
        sub.setStyleSheet(f"color: {WHITE}; font-size: 14px;")
        sub.setWordWrap(True)

        layout.addWidget(title)
        layout.addWidget(drive_label)
        layout.addWidget(sub)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {GREY_DIM};")
        layout.addWidget(sep)

        # Scrollable package list
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setMaximumHeight(280)
        inner = QWidget()
        inner_layout = QVBoxLayout(inner)
        inner_layout.setSpacing(8)
        inner_layout.setContentsMargins(0, 0, 0, 0)

        for pkg in packages:
            row = QWidget()
            row.setStyleSheet(f"""
                QWidget {{
                    background: {CARD}; border: 1px solid {GREY_DIM};
                    border-radius: 10px; padding: 2px;
                }}
            """)
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(12, 8, 12, 8)

            cb = QCheckBox()
            cb.setChecked(False)
            self.checkboxes[pkg["path"]] = cb

            text_col = QVBoxLayout()
            name_lbl = QLabel(pkg["name"])
            name_lbl.setStyleSheet(f"color: {WHITE}; font-size: 14px; font-weight: bold;")
            type_lbl = QLabel(f"{pkg['type']}  ·  {pkg['size']}")
            type_lbl.setStyleSheet(f"color: {GREY}; font-size: 12px;")
            text_col.addWidget(name_lbl)
            text_col.addWidget(type_lbl)

            warn = QLabel("")
            if pkg.get("risky"):
                warn.setText("⚠ Review before installing")
                warn.setStyleSheet(f"color: {WARN}; font-size: 12px;")

            row_layout.addWidget(cb)
            row_layout.addLayout(text_col)
            row_layout.addStretch()
            if pkg.get("risky"):
                row_layout.addWidget(warn)

            inner_layout.addWidget(row)

        scroll.setWidget(inner)
        layout.addWidget(scroll)

        # Select all
        sel_all = QPushButton("Select All")
        sel_all.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {MAGENTA};
                border: 1px solid {MAGENTA_DIM}; border-radius: 8px;
                padding: 6px 14px; font-size: 13px;
            }}
            QPushButton:hover {{ background: {MAGENTA_DIM}; color: white; }}
        """)
        sel_all.clicked.connect(lambda: [cb.setChecked(True) for cb in self.checkboxes.values()])
        layout.addWidget(sel_all)

        sep2 = QFrame()
        sep2.setFrameShape(QFrame.Shape.HLine)
        sep2.setStyleSheet(f"color: {GREY_DIM};")
        layout.addWidget(sep2)

        # Buttons
        btn_row = QHBoxLayout()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setStyleSheet(f"""
            QPushButton {{
                background: {CARD}; color: {GREY};
                border: 1px solid {GREY_DIM}; border-radius: 8px;
                padding: 10px 24px; font-size: 14px;
            }}
            QPushButton:hover {{ color: {WHITE}; }}
        """)
        cancel_btn.clicked.connect(self.reject)

        install_btn = QPushButton("Install Selected")
        install_btn.setStyleSheet(f"""
            QPushButton {{
                background: {MAGENTA}; color: white; border: none;
                border-radius: 8px; padding: 10px 24px;
                font-size: 14px; font-weight: bold;
            }}
            QPushButton:hover {{ background: {MAGENTA_DIM}; }}
        """)
        install_btn.clicked.connect(self.accept)

        btn_row.addWidget(cancel_btn)
        btn_row.addStretch()
        btn_row.addWidget(install_btn)
        layout.addLayout(btn_row)

    def selected_packages(self):
        return [path for path, cb in self.checkboxes.items() if cb.isChecked()]


def human_size(path: str) -> str:
    try:
        b = os.path.getsize(path)
        for unit in ["B","KB","MB","GB"]:
            if b < 1024:
                return f"{b:.1f} {unit}"
            b /= 1024
        return f"{b:.1f} TB"
    except Exception:
        return "?"


def scan_usb(mount_point: str) -> list:
    """Scan a mount point for installable packages."""
    found = []
    root = Path(mount_point)
    for pattern, pkg_type in INSTALL_PATTERNS.items():
        for p in root.rglob(pattern):
            risky = p.suffix in {".sh", ".run"} or p.name in {"install.sh"}
            found.append({
                "name":  p.name,
                "path":  str(p),
                "type":  pkg_type,
                "size":  human_size(str(p)),
                "risky": risky,
            })
    return found


def install_package(pkg_path: str):
    """Install a package based on its type."""
    p = Path(pkg_path)
    ext = p.suffix.lower()
    try:
        if ext == ".deb":
            subprocess.run(["pkexec", "dpkg", "-i", pkg_path], check=True)
        elif ext == ".flatpak":
            subprocess.run(["flatpak", "install", "--user", "-y", pkg_path], check=True)
        elif ext == ".snap":
            subprocess.run(["pkexec", "snap", "install", "--dangerous", pkg_path], check=True)
        elif ext == ".appimage":
            dest = os.path.expanduser(f"~/Applications/{p.name}")
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            import shutil
            shutil.copy2(pkg_path, dest)
            os.chmod(dest, 0o755)
        elif ext in {".sh", ".run"}:
            subprocess.run(["bash", pkg_path], check=True)
        elif p.name == "setup.py":
            subprocess.run(["pip3", "install", "--break-system-packages",
                            os.path.dirname(pkg_path)], check=True)
    except Exception as e:
        print(f"Install failed for {pkg_path}: {e}")


class MountWatcher(QObject):
    usb_inserted = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self._known = set(self._current_mounts())
        self._timer = QTimer()
        self._timer.timeout.connect(self._poll)
        self._timer.start(2000)

    def _current_mounts(self):
        mounts = set()
        try:
            result = subprocess.run(
                ["lsblk", "-o", "MOUNTPOINT", "-nr"],
                capture_output=True, text=True
            )
            for line in result.stdout.splitlines():
                mp = line.strip()
                if mp and mp.startswith("/media"):
                    mounts.add(mp)
        except Exception:
            pass
        return mounts

    def _poll(self):
        current = set(self._current_mounts())
        new = current - self._known
        for mp in new:
            self.usb_inserted.emit(mp)
        self._known = current


class USBDaemon:
    def __init__(self):
        self.app = QApplication.instance() or QApplication(sys.argv)
        self.watcher = MountWatcher()
        self.watcher.usb_inserted.connect(self._on_usb)

    def _on_usb(self, mount_point: str):
        print(f"USB mounted: {mount_point}")
        packages = scan_usb(mount_point)
        if not packages:
            # No install packages — show media notification instead
            subprocess.Popen([
                "notify-send",
                "USB Drive Mounted",
                f"No install packages found on {os.path.basename(mount_point)}.",
                "--icon=drive-removable-media"
            ])
            return
        # Show dialog on main thread
        QTimer.singleShot(500, lambda: self._show_dialog(mount_point, packages))

    def _show_dialog(self, mount_point, packages):
        dialog = InstallPromptDialog(mount_point, packages)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            selected = dialog.selected_packages()
            for pkg in selected:
                t = threading.Thread(target=install_package, args=(pkg,), daemon=True)
                t.start()
            if selected:
                subprocess.Popen([
                    "notify-send", "RaynOS",
                    f"Installing {len(selected)} package(s) from USB...",
                    "--icon=system-software-install"
                ])

    def run(self):
        self.app.exec()


if __name__ == "__main__":
    daemon = USBDaemon()
    daemon.run()
