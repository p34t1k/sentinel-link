"""uphone_devices: KDE Connect device management that the stock app had: device list, pair/unpair, add device by IP/hostname, per-device plugin toggles. No Qt."""
import os, re, shutil
import uphone_core as C

def _kcconf(): return os.environ.get("UPHONE_KC_CONFIG") or os.path.expanduser("~/.config/kdeconnect/config")   # read at call time: tests (and users) can redirect it
HOST_RE = re.compile(r"^(?=.{1,253}$)[A-Za-z0-9]([A-Za-z0-9.\-]*[A-Za-z0-9])?$|^\[?[0-9a-fA-F:]{2,39}\]?$")
ID_RE = re.compile(r"^[0-9a-f]{32}$|^_?[0-9a-fA-F_]{16,40}$")

def devices():
    """-> [{'id','name','paired','reachable'}]"""
    if C.DRYRUN: print("DRYRUN devices"); return []
    rc, o = C.sh(["kdeconnect-cli", "-l"], 8); out = []
    for ln in o.splitlines():
        m = re.match(r"-\s*(.+?):\s*([0-9a-f]{32})\s*(?:on\s+\S+\s+via\s+\S+\s*)?\((.*)\)", ln)
        if m: out.append({"id": m.group(2), "name": m.group(1), "paired": "paired" in m.group(3) and "unpaired" not in m.group(3), "reachable": "reachable" in m.group(3) and "unreachable" not in m.group(3)})
    return out

def _obj(dev): return f"/modules/kdeconnect/devices/{dev}"

def _check(dev):
    if not ID_RE.match(dev or ""): raise ValueError("bad device id")

def pair(dev):
    _check(dev)
    if C.DRYRUN: print("DRYRUN pair"); return True, "dry run"
    rc, o = C.sh(["busctl", "--user", "call", "org.kde.kdeconnect", _obj(dev), "org.kde.kdeconnect.device", "requestPairing"], 8)
    return (True, "Pairing requested. Accept it on the phone.") if rc == 0 else (False, "Pair failed: " + o.strip()[:100])

def unpair(dev):
    _check(dev)
    if C.DRYRUN: print("DRYRUN unpair"); return True, "dry run"
    rc, o = C.sh(["busctl", "--user", "call", "org.kde.kdeconnect", _obj(dev), "org.kde.kdeconnect.device", "unpair"], 8)
    return (True, "Unpaired.") if rc == 0 else (False, "Unpair failed: " + o.strip()[:100])

def plugins(dev):
    """-> [(plugin_id, enabled)] for the plugins the laptop supports"""
    _check(dev)
    if C.DRYRUN: print("DRYRUN plugins"); return []
    rc, o = C.sh(["busctl", "--user", "--json=short", "get-property", "org.kde.kdeconnect", _obj(dev), "org.kde.kdeconnect.device", "supportedPlugins"], 5)
    if rc != 0: return []
    import json
    try: ids = sorted(json.loads(o)["data"])
    except (ValueError, KeyError): return []
    res = []
    for p in ids:
        rc, o = C.sh(["busctl", "--user", "call", "org.kde.kdeconnect", _obj(dev), "org.kde.kdeconnect.device", "isPluginEnabled", "s", p], 4)
        res.append((p, rc == 0 and o.split()[-1:] == ["true"]))
    return res

def plugin_set(dev, plugin, on):
    _check(dev)
    if not re.fullmatch(r"kdeconnect_[a-z_0-9]{1,40}", plugin or ""): return False, "Bad plugin id."
    if C.DRYRUN: print("DRYRUN plugin_set"); return True, "dry run"
    rc, o = C.sh(["busctl", "--user", "call", "org.kde.kdeconnect", _obj(dev), "org.kde.kdeconnect.device", "setPluginEnabled", "sb", plugin, "true" if on else "false"], 5)
    return (True, "Plugin " + ("enabled." if on else "disabled.")) if rc == 0 else (False, "Plugin change failed.")

# ---- add device by IP / hostname (the stock "Add devices by IP" list = kdeconnect config customDevices) ----
def ip_list():
    try: txt = open(_kcconf()).read()
    except OSError: return []
    m = re.search(r"^customDevices=(.*)$", txt, re.M)
    return [x for x in (m.group(1).split(",") if m else []) if x.strip()]

def _ip_save(lst):
    try: txt = open(_kcconf()).read()
    except OSError: txt = "[General]\n"
    line = "customDevices=" + ",".join(lst)
    if re.search(r"^customDevices=.*$", txt, re.M): txt = re.sub(r"^customDevices=.*$", lambda _: line, txt, count=1, flags=re.M)
    elif "[General]" in txt: txt = txt.replace("[General]\n", "[General]\n" + line + "\n", 1)
    else: txt = "[General]\n" + line + "\n" + txt
    if os.path.exists(_kcconf()) and not os.path.exists(_kcconf() + ".bak-sentinel"): shutil.copy2(_kcconf(), _kcconf() + ".bak-sentinel")
    tmp = _kcconf() + ".tmp"; open(tmp, "w").write(txt); os.replace(tmp, _kcconf())

def _refresh():
    if not C.DRYRUN: C.sh(["kdeconnect-cli", "--refresh"], 8)

def ip_add(host):
    host = (host or "").strip()
    if not HOST_RE.match(host): return False, "Enter a valid IP address or hostname."
    l = ip_list()
    if host in l: _refresh(); return True, "Already in the list; refreshing."
    _ip_save(l + [host]); _refresh(); return True, "Added. Searching for the device..."

def ip_remove(host):
    l = ip_list()
    if host not in l: return False, "Not in the list."
    _ip_save([x for x in l if x != host]); _refresh(); return True, "Removed."

# ---- laptop commands the PHONE can run (stock "Run command" plugin: ~/.config/kdeconnect/<dev>/kdeconnect_runcommand/config) ----
import json, uuid
def rc_path(dev=None):
    base = os.environ.get("UPHONE_KC_DIR") or os.path.expanduser("~/.config/kdeconnect")
    return os.path.join(base, dev or C.DEV, "kdeconnect_runcommand", "config")

_RC_RE = re.compile(r'^commands="@ByteArray\((.*)\)"$', re.M)

def rc_decode(txt):
    m = _RC_RE.search(txt or "")
    if not m: return {}
    raw = m.group(1).replace('\\"', '"').replace("\\\\", "\\")
    try: d = json.loads(raw)
    except ValueError: return {}
    return {k: {"name": str(v.get("name", "")), "command": str(v.get("command", ""))} for k, v in d.items() if isinstance(v, dict)}

def rc_encode(cmds):
    raw = json.dumps(cmds, separators=(",", ":"), ensure_ascii=False)
    return 'commands="@ByteArray(' + raw.replace("\\", "\\\\").replace('"', '\\"') + ')"'

def rc_load(dev=None):
    try: return rc_decode(open(rc_path(dev)).read())
    except OSError: return {}

def rc_save(cmds, dev=None):
    p = rc_path(dev)
    try: txt = open(p).read()
    except OSError: txt = "[General]\n"
    line = rc_encode(cmds)
    txt = _RC_RE.sub(lambda _: line, txt, count=1) if _RC_RE.search(txt) else (txt if txt.endswith("\n") else txt + "\n") + line + "\n"
    if "[General]" not in txt: txt = "[General]\n" + txt
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if os.path.exists(p) and not os.path.exists(p + ".bak-sentinel"): shutil.copy2(p, p + ".bak-sentinel")
    tmp = p + ".tmp"; open(tmp, "w").write(txt); os.replace(tmp, p)
    if not C.DRYRUN: C.sh(["busctl", "--user", "call", "org.kde.kdeconnect", _obj(dev or C.DEV), "org.kde.kdeconnect.device", "reloadPlugins"], 5)

def rc_add(name, command, dev=None):
    name, command = (name or "").strip(), (command or "").strip()
    if not name or not command: return False, "Give the command a name and a command line."
    if len(name) > 60 or len(command) > 400 or "\n" in name + command: return False, "Name or command is too long."
    c = rc_load(dev); c[str(uuid.uuid4())] = {"name": name, "command": command}; rc_save(c, dev); return True, "Command added."

def rc_remove(cid, dev=None):
    c = rc_load(dev)
    if cid not in c: return False, "No such command."
    del c[cid]; rc_save(c, dev); return True, "Command removed."
