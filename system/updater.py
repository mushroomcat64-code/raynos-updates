#!/usr/bin/env python3
"""
RaynOS Auto-Updater
Checks https://github.com/mushroomcat64-code/raynos-updates for new versions.
Downloads and applies updates silently in the background.
Shows a notification when an update is available or complete.
"""
import sys, os, json, subprocess, threading, time, logging
from pathlib import Path
from urllib.request import urlopen, urlretrieve
from urllib.error import URLError

logging.basicConfig(level=logging.INFO, format="[updater] %(message)s")
log = logging.getLogger(__name__)

# ── GitHub source ─────────────────────────────────────────────
GITHUB_USER   = "mushroomcat64-code"
GITHUB_REPO   = "raynos-updates"
RAW_BASE      = f"https://raw.githubusercontent.com/{GITHUB_USER}/{GITHUB_REPO}/main"
VERSION_URL   = f"{RAW_BASE}/VERSION"
CHANGELOG_URL = f"{RAW_BASE}/CHANGELOG.md"

# ── Local paths ───────────────────────────────────────────────
INSTALL_BASE  = Path("/usr/share/raynos")
CFG_DIR       = Path.home() / ".config" / "raynos"
LOCAL_VERSION = CFG_DIR / "installed_version"
UPDATE_LOG    = CFG_DIR / "update_log.json"
CHECK_STAMP   = CFG_DIR / "last_update_check"

# Files to update and where they go
UPDATE_MAP = {
    # GitHub path          : local install path
    "apps/launcher.py":         INSTALL_BASE / "apps/launcher/launcher.py",
    "apps/settings.py":         INSTALL_BASE / "apps/settings/settings.py",
    "apps/display_settings.py": INSTALL_BASE / "apps/settings/display_settings.py",
    "apps/file_transfer.py":    INSTALL_BASE / "apps/settings/file_transfer.py",
    "apps/ai_assistant.py":     INSTALL_BASE / "apps/ai/ai_assistant.py",
    "apps/music.py":            INSTALL_BASE / "apps/music/music.py",
    "apps/filemanager.py":      INSTALL_BASE / "apps/filemanager/filemanager.py",
    "apps/store.py":            INSTALL_BASE / "apps/store/store.py",
    "apps/wizard.py":           INSTALL_BASE / "apps/wizard/wizard.py",
    "apps/terminal.py":         INSTALL_BASE / "apps/terminal/terminal.py",
    "apps/appinstaller.py":     INSTALL_BASE / "apps/appinstaller/appinstaller.py",
    "apps/alttab.py":           INSTALL_BASE / "apps/alttab/alttab.py",
    "config/defaults.json":     Path("/etc/raynos/defaults.json"),
    "config/picom.conf":        Path("/etc/raynos/picom.conf"),
    "config/rofi-theme.rasi":   Path("/etc/raynos/rofi-theme.rasi"),
    "system/usb_daemon.py":     INSTALL_BASE / "system/usb/usb_daemon.py",
    "system/ctrl_daemon.py":    INSTALL_BASE / "system/controller/ctrl_daemon.py",
    "system/app_watcher.py":    INSTALL_BASE / "system/app_watcher.py",
    "system/snap_daemon.py":    INSTALL_BASE / "system/snap_daemon.py",
    "system/play-startup-sound.sh": INSTALL_BASE / "system/audio/play-startup-sound.sh",
}

# Executables that need +x after update
EXECUTABLES = {
    INSTALL_BASE / "system/audio/play-startup-sound.sh",
    INSTALL_BASE / "system/app_watcher.py",
    INSTALL_BASE / "system/snap_daemon.py",
    INSTALL_BASE / "system/usb/usb_daemon.py",
    INSTALL_BASE / "system/controller/ctrl_daemon.py",
}


def get_installed_version() -> str:
    try:
        if LOCAL_VERSION.exists():
            return LOCAL_VERSION.read_text().strip()
    except Exception:
        pass
    return "1.0.0"


def set_installed_version(ver: str):
    CFG_DIR.mkdir(parents=True, exist_ok=True)
    LOCAL_VERSION.write_text(ver.strip())


def fetch_text(url: str, timeout=10) -> str:
    try:
        with urlopen(url, timeout=timeout) as r:
            return r.read().decode("utf-8").strip()
    except Exception as e:
        log.warning(f"Fetch failed {url}: {e}")
        return ""


def should_check() -> bool:
    """Only check once per day."""
    try:
        if CHECK_STAMP.exists():
            last = float(CHECK_STAMP.read_text().strip())
            if time.time() - last < 86400:  # 24 hours
                return False
    except Exception:
        pass
    return True


def mark_checked():
    CFG_DIR.mkdir(parents=True, exist_ok=True)
    CHECK_STAMP.write_text(str(time.time()))


def notify(title: str, body: str):
    """Send a desktop notification."""
    try:
        subprocess.Popen(
            ["notify-send", f"⬡ {title}", body,
             "--icon=system-software-update",
             "--urgency=normal"],
            start_new_session=True
        )
    except Exception:
        log.info(f"NOTIFY: {title} — {body}")


def log_update(version: str, files: list, success: bool):
    try:
        entries = []
        if UPDATE_LOG.exists():
            entries = json.loads(UPDATE_LOG.read_text())
        entries.insert(0, {
            "version": version,
            "time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "files": files,
            "success": success,
        })
        entries = entries[:20]  # keep last 20
        UPDATE_LOG.write_text(json.dumps(entries, indent=2))
    except Exception as e:
        log.warning(f"Could not write update log: {e}")


def download_file(github_path: str, local_path: Path) -> bool:
    """Download one file from GitHub and write to local path."""
    url = f"{RAW_BASE}/{github_path}"
    try:
        content = fetch_text(url, timeout=30)
        if not content:
            return False
        local_path.parent.mkdir(parents=True, exist_ok=True)
        # Backup original
        if local_path.exists():
            backup = local_path.with_suffix(local_path.suffix + ".bak")
            local_path.rename(backup)
        local_path.write_text(content, encoding="utf-8")
        # Fix permissions
        if local_path in EXECUTABLES:
            local_path.chmod(0o755)
        log.info(f"Updated: {local_path.name}")
        return True
    except Exception as e:
        log.error(f"Failed to update {github_path}: {e}")
        return False


def apply_update(new_version: str, progress_cb=None) -> bool:
    """Download all files for the new version."""
    updated = []
    failed  = []
    total   = len(UPDATE_MAP)

    for i, (gh_path, local_path) in enumerate(UPDATE_MAP.items()):
        if progress_cb:
            progress_cb(i, total, gh_path)
        if download_file(gh_path, local_path):
            updated.append(gh_path)
        else:
            failed.append(gh_path)

    success = len(failed) == 0
    if updated:
        set_installed_version(new_version)
        # Also update the /usr/bin symlinks
        _update_bin_links()
        log_update(new_version, updated, success)

    return success


def _update_bin_links():
    """Refresh /usr/bin/raynos-* symlinks after update."""
    bin_map = {
        "raynos-launcher":    INSTALL_BASE / "apps/launcher/launcher.py",
        "raynos-settings":    INSTALL_BASE / "apps/settings/settings.py",
        "raynos-ai":          INSTALL_BASE / "apps/ai/ai_assistant.py",
        "raynos-music":       INSTALL_BASE / "apps/music/music.py",
        "raynos-filemanager": INSTALL_BASE / "apps/filemanager/filemanager.py",
        "raynos-store":       INSTALL_BASE / "apps/store/store.py",
        "raynos-wizard":      INSTALL_BASE / "apps/wizard/wizard.py",
        "raynos-usb-daemon":  INSTALL_BASE / "system/usb/usb_daemon.py",
        "raynos-ctrl-daemon": INSTALL_BASE / "system/controller/ctrl_daemon.py",
        "raynos-app-watcher": INSTALL_BASE / "system/app_watcher.py",
        "raynos-snap-daemon": INSTALL_BASE / "system/snap_daemon.py",
    }
    for name, src in bin_map.items():
        dst = Path(f"/usr/bin/{name}")
        try:
            if src.exists():
                content = src.read_text()
                if not content.startswith("#!/"):
                    content = "#!/usr/bin/env python3\n" + content
                    src.write_text(content)
                src.chmod(0o755)
                # Copy to /usr/bin
                import shutil
                shutil.copy2(str(src), str(dst))
                dst.chmod(0o755)
        except Exception as e:
            log.debug(f"Could not update bin link {name}: {e}")


def restart_affected_daemons():
    """Restart daemons that were updated."""
    for svc in ["raynos-app-watcher", "raynos-usb-daemon",
                "raynos-ctrl-daemon", "raynos-snap-daemon"]:
        try:
            subprocess.run(["systemctl", "restart", svc], capture_output=True)
        except Exception:
            pass
    # Signal launcher to refresh
    subprocess.run(["pkill", "-USR1", "-f", "raynos-launcher"],
                   capture_output=True)


def check_and_update(force=False, silent=False):
    """Main update check. Called on boot and daily."""
    if not force and not should_check():
        log.info("Update check skipped — checked recently.")
        return

    mark_checked()
    log.info("Checking for updates...")

    remote_version = fetch_text(VERSION_URL)
    if not remote_version:
        log.warning("Could not reach update server.")
        return

    installed = get_installed_version()
    log.info(f"Installed: {installed}  Remote: {remote_version}")

    if remote_version == installed:
        log.info("RaynOS is up to date.")
        return

    # New version available
    changelog = fetch_text(CHANGELOG_URL)
    log.info(f"Update available: {installed} → {remote_version}")

    if not silent:
        notify(
            "RaynOS Update Available",
            f"Version {remote_version} is ready.\n"
            f"Open Settings → About → Updates to install."
        )

    # If auto-update is enabled in config, install silently
    try:
        cfg_file = CFG_DIR / "settings.json"
        if cfg_file.exists():
            cfg = json.loads(cfg_file.read_text())
            if cfg.get("auto_update", True):
                log.info("Auto-update enabled — installing...")
                success = apply_update(remote_version)
                if success:
                    notify(
                        "RaynOS Updated",
                        f"Successfully updated to v{remote_version}. "
                        f"Some changes take effect after restarting apps."
                    )
                    restart_affected_daemons()
                else:
                    notify(
                        "Update Failed",
                        "Some files could not be updated. "
                        "Check Settings → About → Updates."
                    )
    except Exception as e:
        log.error(f"Auto-update error: {e}")


def get_update_status() -> dict:
    """Return current update status for the Settings panel."""
    installed = get_installed_version()
    remote    = fetch_text(VERSION_URL) or installed
    changelog = fetch_text(CHANGELOG_URL) or ""
    log_entries = []
    try:
        if UPDATE_LOG.exists():
            log_entries = json.loads(UPDATE_LOG.read_text())
    except Exception:
        pass
    return {
        "installed":  installed,
        "remote":     remote,
        "up_to_date": installed == remote,
        "changelog":  changelog,
        "log":        log_entries,
    }


# ── Settings panel widget ─────────────────────────────────────
def build_panel(parent=None):
    """Embed into Settings → About → Updates."""
    try:
        from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout,
                                      QLabel, QPushButton, QTextEdit,
                                      QFrame, QProgressBar)
        from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer

        MG="#C026D3"; MG_GLO="#E879F9"; MG_PALE="#3B0748"; MG_DIM="#86198F"
        DARK="#0F0F0F"; CARD="#161616"; CARD2="#1E1E1E"
        BORDER="#2A2A2A"; WHITE="#F8F8F8"; GREY="#777"
        GREEN="#22C55E"; RED="#EF4444"; AM="#F59E0B"

        class UpdateWorker(QThread):
            progress = pyqtSignal(int, int, str)
            done     = pyqtSignal(bool, str)
            def __init__(self, version):
                super().__init__()
                self.version = version
            def run(self):
                def cb(i, total, name):
                    self.progress.emit(i, total, name)
                success = apply_update(self.version, progress_cb=cb)
                self.done.emit(success, self.version)

        w = QWidget(); w.setStyleSheet(f"background:{DARK};color:{WHITE};")
        root = QVBoxLayout(w); root.setContentsMargins(20,16,20,16); root.setSpacing(12)

        # Status card
        status_frame = QFrame()
        status_frame.setStyleSheet(f"QFrame{{background:{CARD};border:1px solid {BORDER};border-radius:10px;}}")
        sf = QVBoxLayout(status_frame); sf.setContentsMargins(16,14,16,14); sf.setSpacing(6)

        ver_row = QHBoxLayout()
        inst_lbl = QLabel(f"Installed: v{get_installed_version()}")
        inst_lbl.setStyleSheet(f"color:{WHITE};font-size:14px;font-weight:600;background:transparent;")
        status_badge = QLabel("Checking...")
        status_badge.setStyleSheet(f"color:{AM};font-size:12px;background:transparent;")
        ver_row.addWidget(inst_lbl); ver_row.addStretch(); ver_row.addWidget(status_badge)
        sf.addLayout(ver_row)

        source_lbl = QLabel(f"Source: github.com/{GITHUB_USER}/{GITHUB_REPO}")
        source_lbl.setStyleSheet(f"color:{GREY};font-size:12px;background:transparent;")
        sf.addWidget(source_lbl)
        root.addWidget(status_frame)

        # Progress bar (hidden by default)
        prog = QProgressBar()
        prog.setRange(0, len(UPDATE_MAP))
        prog.setFixedHeight(8)
        prog.setStyleSheet(f"QProgressBar{{background:{CARD2};border-radius:4px;border:none;}}QProgressBar::chunk{{background:{MG};border-radius:4px;}}")
        prog.hide()
        prog_lbl = QLabel("")
        prog_lbl.setStyleSheet(f"color:{GREY};font-size:12px;background:transparent;")
        prog_lbl.hide()
        root.addWidget(prog); root.addWidget(prog_lbl)

        # Buttons
        btn_row = QHBoxLayout()
        check_btn = QPushButton("Check for Updates")
        check_btn.setStyleSheet(f"QPushButton{{background:{CARD};color:{WHITE};border:1px solid {BORDER};border-radius:8px;padding:8px 18px;font-size:13px;}}QPushButton:hover{{border-color:{MG_DIM};}}")
        install_btn = QPushButton("Install Update")
        install_btn.setStyleSheet(f"QPushButton{{background:{MG};color:white;border:none;border-radius:8px;padding:8px 18px;font-size:13px;font-weight:bold;}}QPushButton:hover{{background:{MG_GLO};color:#000;}}")
        install_btn.hide()
        btn_row.addWidget(check_btn); btn_row.addWidget(install_btn); btn_row.addStretch()
        root.addLayout(btn_row)

        # Changelog
        cl_lbl = QLabel("Changelog")
        cl_lbl.setStyleSheet(f"color:{MG_GLO};font-size:13px;font-weight:600;background:transparent;")
        changelog_box = QTextEdit()
        changelog_box.setReadOnly(True)
        changelog_box.setFixedHeight(140)
        changelog_box.setStyleSheet(f"background:{CARD};color:{GREY};border:1px solid {BORDER};border-radius:8px;font-size:12px;padding:8px;font-family:'JetBrains Mono',monospace;")
        changelog_box.setPlainText("Click 'Check for Updates' to load changelog.")
        root.addWidget(cl_lbl); root.addWidget(changelog_box)

        # Update history
        hist_lbl = QLabel("Update History")
        hist_lbl.setStyleSheet(f"color:{MG_GLO};font-size:13px;font-weight:600;background:transparent;")
        hist_box = QTextEdit()
        hist_box.setReadOnly(True)
        hist_box.setFixedHeight(100)
        hist_box.setStyleSheet(changelog_box.styleSheet())
        root.addWidget(hist_lbl); root.addWidget(hist_box)
        root.addStretch()

        remote_ver = [None]
        worker = [None]

        def refresh_history():
            try:
                if UPDATE_LOG.exists():
                    entries = json.loads(UPDATE_LOG.read_text())
                    lines = []
                    for e in entries[:5]:
                        lines.append(f"{e['time']}  v{e['version']}  {'OK' if e['success'] else 'FAILED'}")
                    hist_box.setPlainText("\n".join(lines) if lines else "No updates installed yet.")
                else:
                    hist_box.setPlainText("No updates installed yet.")
            except Exception:
                pass

        def do_check():
            check_btn.setEnabled(False)
            status_badge.setText("Checking...")
            status_badge.setStyleSheet(f"color:{AM};font-size:12px;background:transparent;")
            changelog_box.setPlainText("Loading changelog...")

            def run():
                rv = fetch_text(VERSION_URL)
                cl = fetch_text(CHANGELOG_URL)
                return rv, cl

            import threading
            def bg():
                rv, cl = run()
                # Schedule UI update on main thread
                QTimer.singleShot(0, lambda: update_ui(rv, cl))
            threading.Thread(target=bg, daemon=True).start()

        def update_ui(rv, cl):
            check_btn.setEnabled(True)
            inst = get_installed_version()
            inst_lbl.setText(f"Installed: v{inst}")
            remote_ver[0] = rv
            if rv and rv != inst:
                status_badge.setText(f"Update available: v{rv}")
                status_badge.setStyleSheet(f"color:{AM};font-size:12px;background:transparent;")
                install_btn.show()
            elif rv == inst:
                status_badge.setText("Up to date ✓")
                status_badge.setStyleSheet(f"color:{GREEN};font-size:12px;background:transparent;")
                install_btn.hide()
            else:
                status_badge.setText("Could not reach server")
                status_badge.setStyleSheet(f"color:{RED};font-size:12px;background:transparent;")
                install_btn.hide()
            if cl:
                changelog_box.setPlainText(cl)
            refresh_history()

        def do_install():
            rv = remote_ver[0]
            if not rv: return
            install_btn.setEnabled(False)
            check_btn.setEnabled(False)
            prog.show(); prog_lbl.show(); prog.setValue(0)
            w2 = UpdateWorker(rv)
            worker[0] = w2
            def on_progress(i, total, name):
                prog.setValue(i)
                prog_lbl.setText(f"Updating: {name}")
            def on_done(success, version):
                prog.hide(); prog_lbl.hide()
                check_btn.setEnabled(True)
                install_btn.hide()
                if success:
                    status_badge.setText(f"Updated to v{version} ✓")
                    status_badge.setStyleSheet(f"color:{GREEN};font-size:12px;background:transparent;")
                    inst_lbl.setText(f"Installed: v{version}")
                    notify("RaynOS Updated", f"Successfully updated to v{version}.")
                    restart_affected_daemons()
                else:
                    status_badge.setText("Update failed — check logs")
                    status_badge.setStyleSheet(f"color:{RED};font-size:12px;background:transparent;")
                refresh_history()
            w2.progress.connect(on_progress)
            w2.done.connect(on_done)
            w2.start()

        check_btn.clicked.connect(do_check)
        install_btn.clicked.connect(do_install)
        refresh_history()

        # Auto-check on open
        QTimer.singleShot(500, do_check)
        return w

    except ImportError as e:
        from PyQt6.QtWidgets import QLabel
        return QLabel(f"PyQt6 not available: {e}")


if __name__ == "__main__":
    import sys
    force  = "--force"  in sys.argv
    silent = "--silent" in sys.argv
    check_and_update(force=force, silent=silent)
