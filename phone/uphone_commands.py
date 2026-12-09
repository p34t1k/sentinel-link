"""uphone_commands: THE single registry of phone actions (no Qt).
The GUI buttons, command palette, plasmoid, uphone_cli and Sentinel (ultron-act / voice) are all thin callers of run().
run(cmd, approved=False, **args) -> (ok, message). risk: safe | gated (needs approved=True: the user clicked, or the spoken-yes popup was accepted) | private (output is redacted).
Honours ULTRON_PHONE_DRYRUN=1. Never prints numbers, tokens or OTP codes in messages."""
import os, re
import uphone_core as C, uphone_voice as V, uphone_devices as D, uphone_extras as X

REG = {}

def command(name, label, risk="safe", args=(), phrases=()):
    def deco(fn):
        REG[name] = {"name": name, "label": label, "risk": risk, "args": tuple(args), "phrases": tuple(phrases), "fn": fn}; return fn
    return deco

import uphone_laptop  # noqa: E402  (must come after `command`/REG are defined: uphone_laptop imports them back to self-register laptop_* commands)

def _rc(rc, o, good, bad):
    return (True, good) if rc == 0 else (False, bad + ": " + (o or "").strip()[:100])

def _kc(*a, t=8):
    if C.DRYRUN: print("DRYRUN kdeconnect-cli", a[0]); return 0, ""
    return C.sh(["kdeconnect-cli", "-d", C.DEV, *a], t)

@command("status", "Phone status", phrases=("how is my phone",))
def _status(): return True, V.pstatus()

@command("find", "Find phone", phrases=("find my phone",))
def _find():
    if not C.reachable() and not C.DRYRUN: return False, "The phone is not reachable."
    rc, o = C.find_phone(); return _rc(rc, o, "Ringing your phone.", "Find failed")

@command("ping", "Ping phone", args=("message",))
def _ping(message=""): return C.ping(message)

@command("clip", "Send clipboard", args=("text",), phrases=("send this to my phone",))
def _clip(text=""): return C.share_text(text)

@command("media", "Phone media", args=("action",))
def _media(action="PlayPause"):
    rc, o = C.media_action(action); return _rc(rc, o, "Done.", "Media control failed")

@command("ringer", "Phone ringer", args=("mode",), phrases=("mute my phone", "vibrate my phone"))
def _ringer(mode=""): r = V.pringer(mode); return (r.startswith("The phone"), r)

@command("lock", "Lock phone")
def _lock():
    # KDE Connect's "--lock" is NOT handled by the Android app (the request is sent, nothing happens), so it is not used.
    if C.DRYRUN: print("DRYRUN lock"); return True, "Phone locked."
    cl = C.sentinellink()
    if cl:
        try:
            if cl.supports("lock"):
                r = cl.lock()
                if r == "locked": return True, "Phone locked."
                if r == "needs_admin": return False, "One-time setup: tap the 'Enable remote lock' notification on the phone, activate it, then press LOCK again."
            else: raise RuntimeError("old apk")
        except Exception as e:
            if getattr(e, "code", "") == "disabled_on_phone": return False, "Locking is switched off in the phone's Sentinel panel."
    return False, "Phone lock needs the new Sentinel app build (remote-lock support). Install it, then press LOCK again."

@command("unlock", "Unlock phone", risk="gated")
def _unlock(): return False, "The phone cannot be unlocked remotely (by design). Unlock it on the phone."

@command("keys", "Send key to phone", args=("key",))
def _keys(key=""):
    if not re.fullmatch(r"[\w\- ]{1,40}", key or ""): return False, "Bad key."
    rc, o = _kc("-k", key); return _rc(rc, o, "Key sent.", "Send key failed")

def list_commands():
    """phone-defined commands: -> [(id, name)]"""
    rc, o = _kc("--list-commands"); out = []
    for ln in (o or "").splitlines():
        m = re.match(r"\s*([0-9a-fA-F-]{4,}|\w+):\s*(.+?)(?:\s*:\s*.*)?$", ln)
        if rc == 0 and m: out.append((m.group(1), m.group(2).strip()))
    return out

@command("cmd_list", "List phone commands")
def _cmd_list():
    l = list_commands(); return True, ("Commands: " + ", ".join(n for _, n in l)) if l else "No commands defined."

@command("cmd_run", "Run saved command", risk="gated", args=("id",))
def _cmd_run(id=""):
    if not re.fullmatch(r"[\w-]{1,64}", id or ""): return False, "Bad command id."
    rc, o = _kc("--execute-command", id); return _rc(rc, o, "Command executed.", "Command failed")

@command("dial", "Call", risk="gated", args=("number", "sim"))
def _dial(number="", sim=None): ok, how, msg = C.dial(number, sim); return ok, msg

@command("text", "Send SMS", risk="gated", args=("number", "message"))
def _text(number="", message=""):
    if not (message or "").strip(): return False, "Empty message."
    rc, o = C.send_new(number, message); return (True, "Message sent.") if rc == 0 else (False, "Sending failed.")

@command("read", "Read notifications", risk="private", phrases=("read my notifications",))
def _read():
    return (True, C.read_summary(C.active_notifications())) if C.reachable() or C.DRYRUN else (False, "The phone is not reachable.")

@command("devices", "List devices")
def _devices():
    l = D.devices(); return True, ("; ".join(f"{d['name']} ({'paired' if d['paired'] else 'not paired'}, {'online' if d['reachable'] else 'offline'})" for d in l) or "No devices.")

@command("ip_list", "Devices added by IP")
def _ip_list(): l = D.ip_list(); return True, ", ".join(l) if l else "None."

@command("ip_add", "Add device by IP", risk="gated", args=("host",))
def _ip_add(host=""): return D.ip_add(host)

@command("ip_remove", "Remove IP device", risk="gated", args=("host",))
def _ip_remove(host=""): return D.ip_remove(host)

@command("pair", "Pair device", risk="gated", args=("device",))
def _pair(device=""):
    try: return D.pair(device)
    except ValueError as e: return False, str(e)

@command("unpair", "Unpair device", risk="gated", args=("device",))
def _unpair(device=""):
    try: return D.unpair(device)
    except ValueError as e: return False, str(e)

@command("plugins", "List plugins", args=("device",))
def _plugins(device=""):
    try: l = D.plugins(device or C.DEV)
    except ValueError as e: return False, str(e)
    return True, ", ".join(p.replace("kdeconnect_", "") + (" on" if on else " off") for p, on in l) or "No plugins."

@command("plugin_set", "Enable/disable plugin", risk="gated", args=("device", "plugin", "on"))
def _plugin_set(device="", plugin="", on=True):
    try: return D.plugin_set(device or C.DEV, plugin, str(on).lower() in ("1", "true", "yes", "on"))
    except ValueError as e: return False, str(e)

@command("lcmd_list", "Laptop commands the phone can run")
def _lcmd_list():
    c = D.rc_load(); return True, ("; ".join(v["name"] for v in c.values()) or "None.")

@command("lcmd_add", "Add laptop command", risk="gated", args=("name", "command"))
def _lcmd_add(name="", command=""): return D.rc_add(name, command)

@command("lcmd_remove", "Remove laptop command", risk="gated", args=("id",))
def _lcmd_remove(id=""): return D.rc_remove(id)

@command("photos_list", "Recent phone photos")
def _photos_list():
    ok, r = X.photos(); return (True, f"{len(r)} recent photos.") if ok else (False, r)

@command("photo_save", "Save phone photo to laptop", args=("path",))
def _photo_save(path=""): return X.photo_save(path)

@command("open_url", "Open link on phone", args=("url",), phrases=("open this on my phone",))
def _open_url(url=""): return X.open_url(url)

@command("mirror", "View phone screen (view only, no ADB)", phrases=("show my phone screen",))
def _mirror(view_only=True, **_): return X.screen_view()

@command("webcam_start", "Phone as webcam", risk="gated", args=("facing",))
def _webcam_start(facing="front"): return X.webcam_start(facing)

@command("webcam_stop", "Stop phone webcam")
def _webcam_stop(): return X.webcam_stop()

@command("calls", "Phone recent calls", risk="private", args=("limit",), phrases=("my recent calls", "who called me"))
def _calls(limit=15):
    cl = C.sentinellink()
    if not cl: return False, "Sentinel is not configured."
    try:
        if not cl.supports("calllog"): return False, "The installed Sentinel app is too old for the call log."
        rows = cl.calls(int(limit) if str(limit).isdigit() else 15)
    except Exception as e:
        return False, ("Reading the call log is switched off in the phone's Sentinel panel." if getattr(e, "code", "") == "disabled_on_phone" else "Could not read the call log: " + getattr(e, "code", "error"))
    kinds = {1: "in", 2: "out", 3: "missed", 5: "rejected"}
    return True, "; ".join("%s %s" % (kinds.get(r.get("type"), "?"), r.get("name") or "unknown caller") for r in rows[:5]) or "No calls."

def run(cmd, /, approved=False, **args):
    c = REG.get(cmd)
    if not c: return False, "Unknown command."
    if c["risk"] == "gated" and not approved: return False, "This action needs your approval first."
    bad = set(args) - set(c["args"])
    if bad: return False, "Unexpected argument."
    try: return c["fn"](**args)
    except Exception as e: return False, "Command error: " + type(e).__name__

def names(): return sorted(REG)
