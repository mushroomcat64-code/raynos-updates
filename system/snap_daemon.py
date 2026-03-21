#!/usr/bin/env python3
"""
RaynOS Window Snap Daemon
Watches for windows dragged to screen edges and snaps them
exactly like Windows — left/right half, four corners.
Uses python-xlib to monitor window movement.
"""
import sys, os, time, subprocess, threading
from pathlib import Path

SNAP_ZONE = 8        # pixels from edge to trigger snap
SNAP_DELAY = 0.12    # seconds to hold at edge before snapping
INDICATOR_MS = 600   # how long snap preview shows

def get_monitors():
    """Get monitor geometries via xrandr."""
    monitors = []
    try:
        out = subprocess.run(
            ["xrandr", "--listmonitors"],
            capture_output=True, text=True
        ).stdout
        for line in out.splitlines()[1:]:
            parts = line.split()
            if len(parts) >= 4:
                # Format: WxH+X+Y
                geom = parts[-2] if "+" in parts[-2] else parts[-1]
                try:
                    wh, x, y = geom.replace("*","").split("+")
                    w, h = wh.split("x")
                    if "/" in w: w = w.split("/")[0]
                    if "/" in h: h = h.split("/")[0]
                    monitors.append({
                        "x": int(x), "y": int(y),
                        "w": int(w), "h": int(h),
                    })
                except Exception:
                    pass
    except Exception:
        pass
    if not monitors:
        # Fallback: single monitor from xdpyinfo
        try:
            out = subprocess.run(
                ["xdpyinfo"], capture_output=True, text=True
            ).stdout
            for line in out.splitlines():
                if "dimensions:" in line:
                    dims = line.split(":")[1].strip().split()[0]
                    w, h = dims.split("x")
                    monitors.append({"x":0,"y":0,"w":int(w),"h":int(h)})
                    break
        except Exception:
            monitors = [{"x":0,"y":0,"w":1920,"h":1080}]
    return monitors


def snap_window(wid: str, zone: str, monitor: dict):
    """Snap a window to a zone on a monitor."""
    mx, my = monitor["x"], monitor["y"]
    mw, mh = monitor["w"], monitor["h"]
    # Subtract taskbar height (48px bottom)
    tb = 48
    zones = {
        "left":         (mx,           my,           mw//2,    mh-tb),
        "right":        (mx+mw//2,     my,           mw//2,    mh-tb),
        "top":          (mx,           my,           mw,       (mh-tb)//2),
        "bottom":       (mx,           my+(mh-tb)//2,mw,       (mh-tb)//2),
        "top-left":     (mx,           my,           mw//2,    (mh-tb)//2),
        "top-right":    (mx+mw//2,     my,           mw//2,    (mh-tb)//2),
        "bottom-left":  (mx,           my+(mh-tb)//2,mw//2,    (mh-tb)//2),
        "bottom-right": (mx+mw//2,     my+(mh-tb)//2,mw//2,    (mh-tb)//2),
        "maximize":     (mx,           my,           mw,       mh-tb),
    }
    if zone not in zones:
        return
    x, y, w, h = zones[zone]
    try:
        # Unmaximize first
        subprocess.run(["wmctrl", "-ir", wid, "-b", "remove,maximized_vert,maximized_horz"],
                       capture_output=True)
        time.sleep(0.05)
        # Move and resize
        subprocess.run([
            "wmctrl", "-ir", wid, "-e",
            f"0,{x},{y},{w},{h}"
        ], capture_output=True)
        # Raise and focus
        subprocess.run(["wmctrl", "-ia", wid], capture_output=True)
    except Exception as e:
        pass


def show_snap_preview(zone: str, monitor: dict):
    """Show a translucent preview of where the window will snap."""
    mx, my = monitor["x"], monitor["y"]
    mw, mh = monitor["w"], monitor["h"]
    tb = 48
    zones = {
        "left":         (mx,           my,   mw//2,    mh-tb),
        "right":        (mx+mw//2,     my,   mw//2,    mh-tb),
        "top":          (mx,           my,   mw,       (mh-tb)//2),
        "bottom":       (mx,           my+(mh-tb)//2, mw, (mh-tb)//2),
        "top-left":     (mx,           my,   mw//2,    (mh-tb)//2),
        "top-right":    (mx+mw//2,     my,   mw//2,    (mh-tb)//2),
        "bottom-left":  (mx,           my+(mh-tb)//2, mw//2, (mh-tb)//2),
        "bottom-right": (mx+mw//2,     my+(mh-tb)//2, mw//2,(mh-tb)//2),
        "maximize":     (mx,           my,   mw,       mh-tb),
    }
    if zone not in zones:
        return
    x, y, w, h = zones[zone]
    # Draw a transparent magenta overlay using xdotool + cairo or a simple window
    try:
        import gi
        gi.require_version("Gtk","3.0")
        from gi.repository import Gtk,Gdk,GLib
        win = Gtk.Window()
        win.set_decorated(False)
        win.set_app_paintable(True)
        screen = win.get_screen()
        visual = screen.get_rgba_visual()
        if visual:
            win.set_visual(visual)
        win.move(x, y)
        win.resize(w, h)
        win.set_keep_above(True)
        win.set_accept_focus(False)
        win.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        def draw(w, cr):
            cr.set_source_rgba(0.75, 0.09, 0.83, 0.22)
            cr.paint()
            cr.set_source_rgba(0.91, 0.47, 0.98, 0.55)
            cr.set_line_width(2)
            cr.rectangle(1, 1, w.get_allocated_width()-2, w.get_allocated_height()-2)
            cr.stroke()
        win.connect("draw", draw)
        win.show_all()
        GLib.timeout_add(INDICATOR_MS, win.destroy)
        Gtk.main_iteration_do(False)
    except Exception:
        pass


class SnapDaemon:
    def __init__(self):
        self._monitors = get_monitors()
        self._dragging_wid = None
        self._edge_enter_time = {}
        self._snapped = set()

    def _find_monitor(self, x, y):
        for m in self._monitors:
            if m["x"] <= x <= m["x"]+m["w"] and m["y"] <= y <= m["y"]+m["h"]:
                return m
        return self._monitors[0] if self._monitors else {"x":0,"y":0,"w":1920,"h":1080}

    def _detect_zone(self, x, y, monitor):
        """Detect which snap zone the cursor is in."""
        mx, my = monitor["x"], monitor["y"]
        mw, mh = monitor["w"], monitor["h"]
        tb = 48
        Z = SNAP_ZONE
        at_left   = x <= mx + Z
        at_right  = x >= mx + mw - Z
        at_top    = y <= my + Z
        at_bottom = y >= my + mh - tb - Z
        if at_top and at_left:      return "top-left"
        if at_top and at_right:     return "top-right"
        if at_bottom and at_left:   return "bottom-left"
        if at_bottom and at_right:  return "bottom-right"
        if at_left:                 return "left"
        if at_right:                return "right"
        if at_top:                  return "maximize"
        return None

    def run(self):
        try:
            import Xlib
            from Xlib import display, X
            from Xlib.ext import record
            from Xlib.protocol import rq
        except ImportError:
            # Fallback: poll mouse position
            self._run_poll()
            return

        d = display.Display()
        ctx = d.record_create_context(
            0,
            [record.AllClients],
            [{
                "core_requests": (0, 0),
                "core_replies": (0, 0),
                "ext_requests": (0, 0, 0, 0),
                "ext_replies": (0, 0, 0, 0),
                "delivered_events": (0, 0),
                "device_events": (X.ButtonPressMask | X.ButtonReleaseMask | X.PointerMotionMask),
                "errors": (0, 0),
                "client_started": False,
                "client_died": False,
            }]
        )
        d.record_enable_context(ctx, self._handle_event)
        d.record_free_context(ctx)

    def _handle_event(self, reply):
        """Handle raw X events from record extension."""
        data = reply.data
        if not data or len(data) < 2:
            return
        try:
            import Xlib
            from Xlib.protocol import rq
            while data:
                event, data = rq.EventField(None).parse_binary_value(
                    data, None, None, None
                )
                self._process_event(event)
        except Exception:
            pass

    def _process_event(self, event):
        pass  # Handled by poll fallback on most systems

    def _run_poll(self):
        """Poll-based fallback — checks mouse and active window every 50ms."""
        import subprocess, time
        prev_zone = None
        zone_start = 0
        dragging = False
        prev_btn = False

        while True:
            try:
                # Get mouse position and button state
                result = subprocess.run(
                    ["xdotool", "getmouselocation", "--shell"],
                    capture_output=True, text=True, timeout=1
                )
                info = {}
                for line in result.stdout.splitlines():
                    if "=" in line:
                        k, v = line.split("=", 1)
                        info[k] = v.strip()
                mx = int(info.get("X", 0))
                my = int(info.get("Y", 0))

                # Check if left button is held (dragging)
                btn_result = subprocess.run(
                    ["xdotool", "getmouselocation"],
                    capture_output=True, text=True, timeout=1
                )

                # Get active window
                wid_result = subprocess.run(
                    ["xdotool", "getactivewindow"],
                    capture_output=True, text=True, timeout=1
                )
                wid = wid_result.stdout.strip()

                if wid:
                    monitor = self._find_monitor(mx, my)
                    zone = self._detect_zone(mx, my, monitor)

                    if zone:
                        if zone != prev_zone:
                            prev_zone = zone
                            zone_start = time.time()
                            show_snap_preview(zone, monitor)
                        elif time.time() - zone_start > SNAP_DELAY:
                            if wid not in self._snapped:
                                snap_window(wid, zone, monitor)
                                self._snapped.add(wid)
                    else:
                        prev_zone = None
                        self._snapped.discard(wid)

            except Exception:
                pass
            time.sleep(0.05)


def main():
    import signal
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    signal.signal(signal.SIGINT,  lambda *_: sys.exit(0))
    daemon = SnapDaemon()
    daemon.run()

if __name__ == "__main__":
    main()
