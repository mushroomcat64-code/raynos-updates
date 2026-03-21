#!/usr/bin/env python3
"""RaynOS Controller Daemon — reads any gamepad, emits as Xbox/DS4/DualSense/Switch via uinput"""
import sys,os,json,time,signal,threading,logging
from pathlib import Path

logging.basicConfig(level=logging.INFO,format="[ctrl] %(message)s")
log=logging.getLogger(__name__)

CFG_FILE=Path.home()/".config"/"raynos"/"settings.json"

PROFILES={
    "xbox":      {"name":"Xbox 360 Controller",                       "vendor":0x045e,"product":0x028e,"version":0x0110},
    "ds4":       {"name":"Sony Interactive Entertainment DualShock 4","vendor":0x054c,"product":0x09cc,"version":0x0100},
    "dualsense": {"name":"Sony Interactive Entertainment DualSense",  "vendor":0x054c,"product":0x0ce6,"version":0x0100},
    "switch":    {"name":"Pro Controller",                            "vendor":0x057e,"product":0x2009,"version":0x0200},
}

def load_profile():
    try: return json.loads(CFG_FILE.read_text()).get("controller_profile","xbox")
    except Exception: return "xbox"

def find_gamepads():
    try:
        import evdev; from evdev import ecodes as e
        pads=[]
        for path in evdev.list_devices():
            try:
                d=evdev.InputDevice(path); caps=d.capabilities()
                if e.EV_KEY in caps and (e.BTN_SOUTH in caps[e.EV_KEY] or e.BTN_A in caps[e.EV_KEY] or e.BTN_GAMEPAD in caps[e.EV_KEY]):
                    pads.append(d)
            except Exception: pass
        return pads
    except Exception as ex: log.warning(f"evdev: {ex}"); return []

def create_vdev(profile_id):
    try:
        from evdev import UInput,AbsInfo,ecodes as e
        prof=PROFILES.get(profile_id,PROFILES["xbox"])
        caps={
            e.EV_KEY:[e.BTN_SOUTH,e.BTN_EAST,e.BTN_NORTH,e.BTN_WEST,
                      e.BTN_TL,e.BTN_TR,e.BTN_TL2,e.BTN_TR2,
                      e.BTN_SELECT,e.BTN_START,e.BTN_MODE,
                      e.BTN_THUMBL,e.BTN_THUMBR,
                      e.BTN_DPAD_UP,e.BTN_DPAD_DOWN,e.BTN_DPAD_LEFT,e.BTN_DPAD_RIGHT],
            e.EV_ABS:[
                (e.ABS_X,    AbsInfo(0,-32768,32767,16,128,0)),
                (e.ABS_Y,    AbsInfo(0,-32768,32767,16,128,0)),
                (e.ABS_RX,   AbsInfo(0,-32768,32767,16,128,0)),
                (e.ABS_RY,   AbsInfo(0,-32768,32767,16,128,0)),
                (e.ABS_Z,    AbsInfo(0,0,255,0,0,0)),
                (e.ABS_RZ,   AbsInfo(0,0,255,0,0,0)),
                (e.ABS_HAT0X,AbsInfo(0,-1,1,0,0,0)),
                (e.ABS_HAT0Y,AbsInfo(0,-1,1,0,0,0)),
            ],
        }
        ui=UInput(events=caps,name=prof["name"],vendor=prof["vendor"],
                  product=prof["product"],version=prof["version"],bustype=0x03)
        log.info(f"Virtual device: {prof['name']}")
        return ui
    except Exception as ex: log.error(f"uinput error: {ex}"); return None

def forward(src,vdev):
    try:
        from evdev import ecodes as e
        log.info(f"Forwarding: {src.name}")
        for ev in src.read_loop():
            if vdev:
                try:
                    vdev.write(ev.type,ev.code,ev.value)
                    if ev.type==e.EV_SYN: vdev.syn()
                except Exception: pass
    except Exception as ex: log.warning(f"Forward stopped: {ex}")

def main():
    if not Path("/dev/uinput").exists():
        os.system("modprobe uinput 2>/dev/null"); time.sleep(0.5)
    if not Path("/dev/uinput").exists():
        log.error("/dev/uinput missing. Run: sudo modprobe uinput"); sys.exit(1)

    log.info("RaynOS Controller Daemon started")
    threads={}; vdevs={}

    def shutdown(sig,frame):
        for v in vdevs.values():
            try: v.close()
            except Exception: pass
        sys.exit(0)
    signal.signal(signal.SIGTERM,shutdown); signal.signal(signal.SIGINT,shutdown)

    while True:
        pads=find_gamepads()
        for pad in pads:
            if pad.path not in threads or not threads[pad.path].is_alive():
                prof=load_profile()
                vdev=create_vdev(prof)
                if vdev:
                    vdevs[pad.path]=vdev
                    t=threading.Thread(target=forward,args=(pad,vdev),daemon=True)
                    t.start(); threads[pad.path]=t
                    log.info(f"Controller connected: {pad.name}")
        time.sleep(3)

if __name__=="__main__": main()
