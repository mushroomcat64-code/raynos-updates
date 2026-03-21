#!/usr/bin/env python3
"""
RaynOS App Watcher Daemon
Monitors all .desktop file locations and signals the launcher
to refresh its grid the instant a new app is installed.

Watched locations:
  ~/.local/share/applications/   ← Steam, Flatpak, user installs
  /usr/share/applications/       ← apt/dpkg installs
  /var/lib/flatpak/exports/share/applications/  ← system Flatpak
  ~/.local/share/flatpak/exports/share/applications/ ← user Flatpak
  ~/Applications/                ← AppImages dropped by user
"""
import sys, os, signal, time, subprocess, logging
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="[appwatcher] %(message)s")
log = logging.getLogger(__name__)

WATCH_DIRS = [
    Path.home() / ".local/share/applications",
    Path("/usr/share/applications"),
    Path("/var/lib/flatpak/exports/share/applications"),
    Path.home() / ".local/share/flatpak/exports/share/applications",
    Path.home() / "Applications",
]

DEBOUNCE = 1.5   # seconds — wait this long after last change before signalling
LAUNCHER_PROC = "raynos-launcher"

def signal_launcher():
    """Send SIGUSR1 to the running launcher process to trigger a grid refresh."""
    try:
        result = subprocess.run(
            ["pkill", "-USR1", "-f", LAUNCHER_PROC],
            capture_output=True
        )
        if result.returncode == 0:
            log.info("Launcher refresh signal sent.")
        else:
            log.debug("Launcher not running (nothing to signal).")
    except Exception as e:
        log.warning(f"Could not signal launcher: {e}")

def run_with_inotify():
    """Use inotifywait for efficient kernel-level file watching."""
    dirs = [str(d) for d in WATCH_DIRS if d.exists()]
    if not dirs:
        log.warning("No watch directories exist yet, falling back to poll.")
        return False

    cmd = ["inotifywait", "-m", "-r", "-e",
           "create,delete,moved_to,moved_from,modify",
           "--format", "%w%f",
           "--include", r"\.desktop$"] + dirs

    log.info(f"Watching {len(dirs)} directories with inotifywait...")
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, text=True)
        last_signal = 0
        pending = False
        timer_start = 0

        while True:
            line = proc.stdout.readline()
            if not line:
                break
            path = line.strip()
            log.info(f"Change detected: {path}")
            pending = True
            timer_start = time.time()

            # Debounce — only signal after changes settle
            while pending:
                time.sleep(0.2)
                if time.time() - timer_start >= DEBOUNCE:
                    signal_launcher()
                    pending = False

    except FileNotFoundError:
        log.info("inotifywait not found, falling back to polling.")
        return False
    except Exception as e:
        log.error(f"inotifywait error: {e}")
        return False
    return True

def run_with_polling():
    """Fallback: poll directory mtimes every 2 seconds."""
    log.info("Using polling fallback (install inotify-tools for better performance).")

    def snapshot():
        state = {}
        for d in WATCH_DIRS:
            if not d.exists():
                continue
            for f in d.rglob("*.desktop"):
                try:
                    state[str(f)] = f.stat().st_mtime
                except Exception:
                    pass
        return state

    prev = snapshot()
    while True:
        time.sleep(2)
        curr = snapshot()
        if curr != prev:
            added   = set(curr) - set(prev)
            removed = set(prev) - set(curr)
            changed = {k for k in curr if k in prev and curr[k] != prev[k]}
            if added or removed or changed:
                for p in added:   log.info(f"New app: {p}")
                for p in removed: log.info(f"Removed: {p}")
                for p in changed: log.info(f"Updated: {p}")
                # Debounce
                time.sleep(DEBOUNCE)
                signal_launcher()
            prev = curr

def watch_with_pyinotify():
    """Try pyinotify (Python inotify bindings) as middle option."""
    try:
        import pyinotify
        dirs = [str(d) for d in WATCH_DIRS if d.exists()]
        if not dirs:
            return False

        wm = pyinotify.WatchManager()
        mask = (pyinotify.IN_CREATE | pyinotify.IN_DELETE |
                pyinotify.IN_MOVED_TO | pyinotify.IN_MOVED_FROM |
                pyinotify.IN_MODIFY)

        pending = {"flag": False, "t": 0}

        class Handler(pyinotify.ProcessEvent):
            def process_default(self, event):
                if not event.pathname.endswith(".desktop"):
                    return
                log.info(f"Change: {event.pathname}")
                pending["flag"] = True
                pending["t"] = time.time()

        handler = Handler()
        notifier = pyinotify.Notifier(wm, handler, timeout=200)

        for d in dirs:
            wm.add_watch(d, mask, rec=True, auto_add=True)

        log.info(f"Watching {len(dirs)} dirs with pyinotify...")
        while True:
            notifier.process_events()
            if notifier.check_events():
                notifier.read_events()
            if pending["flag"] and time.time() - pending["t"] >= DEBOUNCE:
                signal_launcher()
                pending["flag"] = False

    except ImportError:
        return False
    except Exception as e:
        log.error(f"pyinotify error: {e}")
        return False
    return True

def main():
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    signal.signal(signal.SIGINT,  lambda *_: sys.exit(0))

    # Create watch dirs if they don't exist
    for d in [Path.home() / ".local/share/applications",
              Path.home() / "Applications"]:
        d.mkdir(parents=True, exist_ok=True)

    log.info("RaynOS App Watcher started.")

    # Try best available method in order
    if not run_with_inotify():
        if not watch_with_pyinotify():
            run_with_polling()

if __name__ == "__main__":
    main()
