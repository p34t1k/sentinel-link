"""uphone_laptop: laptop-side system controls (brightness, volume, wifi, bluetooth, lock,
sleep/shutdown/restart, screenshot), registered into uphone_commands' same REG/run() so
every caller (GUI, voice, Claude tool-use) reaches phone AND laptop actions through one
registry. Borrowed idea from pranithvelar/Jarvis's Laptop_Controls dispatch table, ported
to real Linux mechanisms on this machine (no pycaw/Windows assumptions):
  brightness -> org.kde.ScreenBrightness over D-Bus (the user's own powerdevil session,
                no root; confirmed working - AdjustBrightnessRatio takes 0.0-1.0)
  volume     -> pactl (PipeWire/PulseAudio)
  wifi       -> nmcli radio wifi
  bluetooth  -> rfkill block/unblock bluetooth
  lock       -> loginctl lock-session (the laptop's own screen; distinct from uphone_commands'
                "lock", which locks the PHONE)
  sleep/shutdown/restart -> systemctl suspend/poweroff/reboot
  screenshot -> spectacle
Honours ULTRON_PHONE_DRYRUN=1, same as uphone_commands."""
import os
import uphone_core as C
from uphone_commands import command, REG

def _rc(rc, o, good, bad):
    return (True, good) if rc == 0 else (False, bad + ": " + (o or "").strip()[:100])

def _sh(args, t=8):
    if C.DRYRUN: print("DRYRUN", *args); return 0, ""
    return C.sh(args, t)

@command("laptop_brightness", "Set laptop brightness", risk="safe", args=("level",))
def _brightness(level=""):
    try: pct = max(0, min(100, int(level)))
    except (TypeError, ValueError): return False, "Give a brightness level 0-100."
    rc, o = _sh(["busctl", "--user", "call", "org.kde.ScreenBrightness", "/org/kde/ScreenBrightness",
                 "org.kde.ScreenBrightness", "AdjustBrightnessRatio", "du", str(pct / 100.0), "0"])
    return _rc(rc, o, "Brightness set to %d%%." % pct, "Could not change brightness")

@command("laptop_volume", "Set laptop volume", risk="safe", args=("level",))
def _volume(level=""):
    try: pct = max(0, min(100, int(level)))
    except (TypeError, ValueError): return False, "Give a volume level 0-100."
    rc, o = _sh(["pactl", "set-sink-volume", "@DEFAULT_SINK@", "%d%%" % pct])
    return _rc(rc, o, "Volume set to %d%%." % pct, "Could not change volume")

@command("laptop_mute", "Mute/unmute laptop audio", risk="safe", args=("mode",))
def _mute(mode=""):
    arg = {"on": "1", "mute": "1", "off": "0", "unmute": "0"}.get(mode.lower().strip(), "toggle")
    rc, o = _sh(["pactl", "set-sink-mute", "@DEFAULT_SINK@", arg])
    return _rc(rc, o, "Done.", "Could not change mute state")

@command("laptop_wifi", "Toggle laptop WiFi", risk="gated", args=("mode",))
def _wifi(mode=""):
    m = mode.lower().strip()
    if m not in ("on", "off"): return False, "Say wifi on or wifi off."
    rc, o = _sh(["nmcli", "radio", "wifi", m])
    return _rc(rc, o, "WiFi turned %s." % m, "Could not change WiFi state")

@command("laptop_bluetooth", "Toggle laptop Bluetooth", risk="gated", args=("mode",))
def _bluetooth(mode=""):
    m = mode.lower().strip()
    if m not in ("on", "off"): return False, "Say bluetooth on or bluetooth off."
    rc, o = _sh(["rfkill", "unblock" if m == "on" else "block", "bluetooth"])
    return _rc(rc, o, "Bluetooth turned %s." % m, "Could not change Bluetooth state")

@command("laptop_media_route", "Route the phone's media audio to/from the laptop speakers", risk="gated", args=("mode",))
def _media_route(mode=""):
    m = mode.lower().strip()
    if m not in ("phone", "off", "on"):
        return False, "Say media to laptop or media to phone."
    script = os.path.expanduser("~/.local/bin/media-to-laptop")
    rc, o = _sh([script, "release" if m == "off" else "take"])
    return _rc(rc, o, "Phone audio on laptop." if m != "off" else "Phone audio back on the phone.", "Could not switch phone audio")

@command("laptop_lock", "Lock the laptop screen", risk="safe")
def _lock():
    rc, o = _sh(["loginctl", "lock-session"])
    return _rc(rc, o, "Laptop locked.", "Could not lock the screen")

@command("laptop_sleep", "Suspend the laptop", risk="gated")
def _sleep():
    rc, o = _sh(["systemctl", "suspend"])
    return _rc(rc, o, "Suspending.", "Could not suspend")

@command("laptop_restart", "Restart the laptop", risk="gated")
def _restart():
    rc, o = _sh(["systemctl", "reboot"])
    return _rc(rc, o, "Restarting.", "Could not restart")

@command("laptop_shutdown", "Shut down the laptop", risk="gated")
def _shutdown():
    rc, o = _sh(["systemctl", "poweroff"])
    return _rc(rc, o, "Shutting down.", "Could not shut down")

@command("laptop_screenshot", "Take a screenshot", risk="safe", args=("path",))
def _screenshot(path=""):
    out = path or os.path.expanduser("~/Pictures/Screenshots/sentinel-%d.png" % int(__import__("time").time()))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    rc, o = _sh(["spectacle", "-b", "-n", "-o", out])
    return _rc(rc, o, "Screenshot saved to %s." % out, "Could not take screenshot")
