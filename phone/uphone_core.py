"""ultron-phone core (no Qt): contacts from KDE Connect vCards, dialing, SMS via KDE Connect D-Bus.
Private data (contacts, messages) is never logged; only counts and error text are."""
import glob, json, os, re, subprocess, time
HOME = os.path.expanduser("~")
def _cfg_device():
    """the phone's KDE Connect id: from the Sentinel config (written by the first-run setup), never hardcoded"""
    import json as _j
    try: return str(_j.load(open(os.path.expanduser("~/.config/ultron-phone/ultronlink.json"))).get("device") or "")
    except (OSError, ValueError, AttributeError): return ""
PRIMARY_DEV = _cfg_device()     # the phone that runs SentinelLink
CACHE = f"{HOME}/.cache/ultron-phone"; CONF = f"{HOME}/.config/ultron-phone"
ACTIVE_FILE = os.environ.get("UPHONE_ACTIVE_FILE") or f"{CONF}/active_device"   # which paired device this app talks to (multi-device)
_DEV_RE = re.compile(r"^[0-9a-f]{32}$")

def _read_active():
    try: v = open(ACTIVE_FILE).read().strip()
    except OSError: return None
    return v if _DEV_RE.match(v) else None

DEV = _read_active() or PRIMARY_DEV
OBJ = f"/modules/kdeconnect/devices/{DEV}"
VCARDS = f"{HOME}/.local/share/kpeoplevcard/kdeconnect-{DEV}"

def set_device(dev, persist=True):
    """Switch the device every KDE Connect call goes to. Persisted, so the next start comes back to it. Sentinel-only features follow is_primary()."""
    global DEV, OBJ, VCARDS, NOBJ
    if not _DEV_RE.match(dev or ""): raise ValueError("bad device id")
    DEV = dev; OBJ = f"/modules/kdeconnect/devices/{DEV}"; VCARDS = f"{HOME}/.local/share/kpeoplevcard/kdeconnect-{DEV}"; NOBJ = OBJ + "/notifications"
    if persist and not DRYRUN:
        os.makedirs(os.path.dirname(ACTIVE_FILE), exist_ok=True); tmp = ACTIVE_FILE + ".tmp"
        with open(tmp, "w") as f: f.write(dev + "\n")
        os.replace(tmp, ACTIVE_FILE)

def is_primary(): return DEV == PRIMARY_DEV
DRYRUN = os.environ.get("ULTRON_PHONE_DRYRUN") == "1"   # tests: log instead of sending/dialing
os.makedirs(CACHE, exist_ok=True); os.makedirs(CONF, exist_ok=True)


def key(num):  # match key: last 10 digits (handles +91 / 0 prefixes)
    d = re.sub(r"\D", "", num or ""); return d[-10:] if len(d) >= 7 else d


# ---------- contacts ----------
def _unfold(t): return re.sub(r"\r?\n[ \t]", "", t)

def parse_vcf(path):
    try: t = _unfold(open(path, errors="replace").read())
    except OSError: return None
    fn = re.search(r"^FN[^:]*:(.*)$", t, re.M); name = (fn.group(1).strip() if fn else "")
    nums = [m.group(1).strip() for m in re.finditer(r"^TEL[^:]*:(.*)$", t, re.M)]
    nums = [n for n in nums if re.search(r"\d", n)]
    return (name, nums) if nums else None

def load_contacts(force=False):
    """-> list of {name, numbers[]} sorted by name; cached by folder mtime."""
    cf = f"{CACHE}/contacts.json" if DEV == PRIMARY_DEV else f"{CACHE}/contacts-{DEV[:8]}.json"; files = glob.glob(VCARDS + "/*.vcf")
    stamp = max((os.path.getmtime(f) for f in files), default=0), len(files)
    try:
        c = json.load(open(cf))
        if not force and c.get("stamp") == list(stamp): return c["contacts"]
    except (OSError, ValueError): pass
    out = []
    for f in files:
        r = parse_vcf(f)
        if r: out.append({"name": r[0] or r[1][0], "numbers": r[1]})
    out.sort(key=lambda c: c["name"].lower())
    json.dump({"stamp": list(stamp), "contacts": out}, open(cf, "w")); os.chmod(cf, 0o600)
    return out

def merge_contacts(contacts):
    """Merge entries that share a number (by match key). Name = the longest of the merged names; numbers de-duplicated by key, order kept."""
    parent = list(range(len(contacts)))
    def find(i):
        while parent[i] != i: parent[i] = parent[parent[i]]; i = parent[i]
        return i
    owner = {}
    for i, c in enumerate(contacts):
        for n in c.get("numbers", []):
            k = key(n)
            if not k: continue
            if k in owner: parent[find(i)] = find(owner[k])
            else: owner[k] = i
    groups = {}
    for i in range(len(contacts)): groups.setdefault(find(i), []).append(i)
    out = []
    for idx in groups.values():
        names = [contacts[i].get("name", "") for i in idx]; name = max(names, key=lambda n: (len(n.strip()), n)) if any(names) else ""
        nums, seen = [], set()
        for i in idx:
            for n in contacts[i].get("numbers", []):
                k = key(n) or n
                if k not in seen: seen.add(k); nums.append(n)
        out.append({"name": name, "numbers": nums})
    out.sort(key=lambda c: c["name"].lower()); return out

def section_letter(name):
    """A-Z for names starting with a letter, '#' for anything else"""
    for ch in (name or "").strip()[:1].upper():
        if "A" <= ch <= "Z": return ch
    return "#"

def sectioned(contacts):
    """-> list of ('hdr', letter) / ('row', index into contacts); contacts must already be name-sorted; '#' goes last"""
    by = {}
    for i, c in enumerate(contacts): by.setdefault(section_letter(c["name"]), []).append(i)
    out = []
    for L in sorted(by, key=lambda x: (x == "#", x)):
        out.append(("hdr", L)); out += [("row", i) for i in by[L]]
    return out

class Book:
    def __init__(self): self.set(load_contacts())
    def set(self, contacts):
        contacts = merge_contacts(contacts); self.contacts = contacts; self.by_key = {}
        for c in contacts:
            for n in c["numbers"]: self.by_key.setdefault(key(n), c["name"])
    def name(self, number): return self.by_key.get(key(number))
    def search(self, q):
        q = q.strip().lower(); qd = re.sub(r"\D", "", q)
        if not q: return self.contacts
        return [c for c in self.contacts if q in c["name"].lower() or (qd and any(qd in re.sub(r"\D", "", n) for n in c["numbers"]))]


# ---------- phone link ----------
def sh(args, timeout=8):
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except (OSError, subprocess.TimeoutExpired) as e: return 1, str(e)

def reachable():
    rc, o = sh(["busctl", "--user", "get-property", "org.kde.kdeconnect", OBJ, "org.kde.kdeconnect.device", "isReachable"], 3)
    return rc == 0 and o.split()[-1:] == ["true"]

def busctl_call(member, sig, *args, iface="org.kde.kdeconnect.device.conversations"):
    if DRYRUN: print("DRYRUN call", member, sig, "<%d args>" % len(args)); return 0, ""
    return sh(["busctl", "--user", "call", "org.kde.kdeconnect", OBJ, iface, member, sig, *map(str, args)])


# ---------- dialing ----------
def tailnet_addr(addr):
    """True only for 'host:port' where host is a literal Tailscale address (100.64.0.0/10 or fd7a:115c:a1e0::/48).
    Names, LAN, loopback and anything else are refused so wireless debugging is never used off the tailnet."""
    import ipaddress
    h = (addr or "").strip().rsplit(":", 1)[0].strip("[]")
    try: ip = ipaddress.ip_address(h)
    except ValueError: return False
    return ip in ipaddress.ip_network("100.64.0.0/10") or ip in ipaddress.ip_network("fd7a:115c:a1e0::/48")

# ADB / wireless debugging is NOT used by any feature (security decision 2026-11-27): everything goes through SentinelLink
# (tailnet, token) or KDE Connect. tests/test_no_adb.py fails the build if adb or scrcpy sneaks back in.

def dial(number, sim=None):
    """-> (ok, how, message). Sentinel places the call; otherwise the number is sent to the phone's dialer (KDE Connect share)."""
    num = re.sub(r"[^\d+*#]", "", number)
    if not num: return False, "none", "Enter a number."
    if DRYRUN: print("DRYRUN dial <number>"); return True, "dryrun", "dry run"
    cl = sentinellink()
    if cl:
        try: cl.dial(num, sim) if sim is not None else cl.dial(num); return True, "sentinellink", "Calling…"
        except Exception as e:
            code = getattr(e, "code", "error")
            if code == "timeout": return False, "sentinellink", "Sentinel did not reply; check the phone before retrying (a call may have started)."
            # anything else means no call was placed: fall through to the KDE Connect share
    if reachable():
        rc, o = sh(["kdeconnect-cli", "-d", DEV, "--share", "tel:" + num], 8)
        if rc == 0: return True, "share", "Sent to the phone: tap Call there (Sentinel is not answering)."
    return False, "none", "Phone not reachable."

# ---------- recents (numbers dialed from the app; local file, mode 600, never logged) ----------
RECENTS_FILE = f"{CACHE}/recents.json"; RECENTS_MAX = 50

def recents_load():
    """-> [{"number": str, "ts": float}] newest first; [] if missing/corrupt."""
    try:
        d = json.load(open(RECENTS_FILE))
        return [{"number": str(x["number"]), "ts": float(x.get("ts", 0))} for x in d if isinstance(x, dict) and x.get("number")]
    except (OSError, ValueError, TypeError, KeyError): return []

def recents_add(number, ts=None):
    """Remember a dialed number (deduplicated by match key, newest first, capped). Returns the new list."""
    num = re.sub(r"[^\d+*#]", "", number or "")
    if not num: return recents_load()
    items = [r for r in recents_load() if key(r["number"]) != key(num)]
    items.insert(0, {"number": num, "ts": ts if ts is not None else time.time()}); items = items[:RECENTS_MAX]
    tmp = RECENTS_FILE + ".tmp"
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f: json.dump(items, f)
        os.replace(tmp, RECENTS_FILE); os.chmod(RECENTS_FILE, 0o600)
    except OSError: pass
    return items

def clipboard_number(text):
    """Return the phone number in clipboard text if the WHOLE text looks like one (7-15 digits, only + space - . ( ) allowed), else None."""
    t = (text or "").strip()
    if not t or len(t) > 24 or not re.fullmatch(r"\+?[\d\s\-.()]+", t): return None
    n = re.sub(r"\D", "", t)
    return ("+" if t.startswith("+") else "") + n if 7 <= len(n) <= 15 else None

def quick_add(replies, text):
    """Add a saved quick reply (dedupe, newest last, capped). Returns the new list."""
    t = (text or "").strip()[:QUICK_LEN]
    if not t: return list(replies)
    out = [r for r in replies if r != t] + [t]; return out[-QUICK_MAX:]

# ---------- favourites (starred contacts; local file, mode 600, never logged) ----------
FAVS_FILE = f"{CACHE}/favourites.json"; FAVS_MAX = 24

def quick_merge(edited, old, nedit):
    """Setup-page rows replace the first `nedit` quick replies; replies beyond the editable rows (auto-added ones) are kept. Empties dropped, duplicates removed."""
    rows = [t.strip()[:QUICK_LEN] for t in edited if t and t.strip()]
    rest = [r for r in old[nedit:] if r not in rows]
    out = []
    for r in rows + rest:
        if r not in out: out.append(r)
    return out[:QUICK_MAX]

def favs_load():
    """-> [{"name": str, "number": str}] in the order starred; [] if missing/corrupt."""
    try:
        d = json.load(open(FAVS_FILE))
        return [{"name": str(x.get("name") or ""), "number": str(x["number"])} for x in d if isinstance(x, dict) and x.get("number")]
    except (OSError, ValueError, TypeError, KeyError, AttributeError): return []

def favs_has(number): return any(key(f["number"]) == key(number) for f in favs_load())

def favs_toggle(name, number):
    """Star/unstar by number match key. Returns True if the number is now a favourite."""
    num = re.sub(r"[^\d+*#]", "", number or "")
    if not num: return False
    items = favs_load(); kept = [f for f in items if key(f["number"]) != key(num)]; now = len(kept) == len(items)
    if now: kept.append({"name": name or "", "number": num}); kept = kept[-FAVS_MAX:]
    tmp = FAVS_FILE + ".tmp"
    try:
        os.makedirs(os.path.dirname(FAVS_FILE), exist_ok=True)
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f: json.dump(kept, f)
        os.replace(tmp, FAVS_FILE); os.chmod(FAVS_FILE, 0o600)
    except OSError: return not now
    return now

def sentinellink():
    """Sentinel client from ~/.config/ultron-phone/ultronlink.json, or None (not configured)."""
    try:
        import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import sentinellink_client; return sentinellink_client.Client.from_config()
    except Exception: return None

def hangup():
    cl = sentinellink()
    if cl:
        try: return bool(cl.hangup())
        except Exception: pass
    return False

def take_audio(): subprocess.Popen([f"{HOME}/.local/bin/call-to-laptop", "take"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# ---------- messages ----------
def _int(v, d=0):
    try: return int(v)
    except (TypeError, ValueError): return d

def _addr(a):
    if isinstance(a, dict): a = a.get("address", a.get("data", ""))
    while isinstance(a, (list, tuple)): a = a[0] if a else ""   # MMS addresses may be wrapped
    return str(a or "")

def parse_attachments(atts):
    """tolerant: each attachment is a tuple/list/dict in varying layouts; keep only mime + file name (never the preview blob)"""
    out = []
    for a in atts or []:
        if isinstance(a, dict): vals = list(a.values())
        elif isinstance(a, (list, tuple)): vals = list(a)
        else: continue
        strs = [v for v in vals if isinstance(v, str)]
        mime = next((s for s in strs if re.fullmatch(r"[\w.+-]+/[\w.+-]+", s)), "")
        name = next((s for s in reversed(strs) if s != mime and len(s) < 200 and "." in s and " " not in s.strip()), "")
        out.append({"mime": mime, "name": name})
    return out

def attachment_text(atts):
    if not atts: return ""
    kinds = {"image": "photo", "video": "video", "audio": "audio"}
    n = len(atts); k = kinds.get(atts[0]["mime"].split("/")[0], "attachment")
    return f"[{n} {k}{'s' if n > 1 else ''}]" if n > 1 else f"[{k}]"

def parse_message(data):
    """data = the decoded conversation struct: [eventField, body, addresses, date, type, read, threadID, uID, subID, attachments].
    Tolerates dict wrappers, missing trailing fields, None body, attachments, odd address layouts. Raises ValueError if unusable."""
    for _ in range(3):
        if isinstance(data, dict): data = data.get("data", data.get("message", None))
        else: break
    if isinstance(data, (list, tuple)) and len(data) == 1 and isinstance(data[0], (list, tuple, dict)): return parse_message(data[0])
    if not isinstance(data, (list, tuple)) or len(data) < 8: raise ValueError("unrecognised conversation struct")
    ev, body, addrs, date, typ, read, tid, uid = data[:8]
    atts = parse_attachments(data[9]) if len(data) > 9 else []
    body = "" if body is None else str(body)
    addresses = [x for x in (_addr(a) for a in (addrs if isinstance(addrs, (list, tuple)) else [addrs] if addrs else [])) if x]
    return {"event": ev, "body": body, "addresses": addresses, "date": _int(date), "type": _int(typ), "read": _int(read, 1),
            "thread": _int(tid, -1), "uid": _int(uid), "attachments": atts, "group": len(set(addresses)) > 1}

def display_body(m):
    """body for list/thread views: text, or an attachment marker when it is a picture-only MMS"""
    a = attachment_text(m.get("attachments"))
    return (m.get("body") or "") if not a else ((m.get("body") + "  " if m.get("body") else "") + a)

def thread_unread(msgs):
    """number of unread incoming messages in a thread (type 1 = received, read == 0)"""
    return sum(1 for m in msgs if m.get("type") == 1 and not m.get("read", 1))

def toast_for(known, msg, title, now_ms, max_age_ms=120000):
    """(title, preview) for a desktop toast, or None. Only NEW (uid not in `known`), received, unread, recent messages qualify,
    so history loading on connect never spams. Never logs content."""
    try:
        if msg.get("uid") in known or msg.get("type") != 1 or msg.get("read", 1): return None
        if now_ms - int(msg.get("date") or 0) > max_age_ms: return None
        body = " ".join(display_body(msg).split()) or "(no text)"
        return (title or "(unknown)", body[:140] + ("…" if len(body) > 140 else ""))
    except Exception: return None

def unread_total(convs):
    return sum(thread_unread(c["msgs"].values()) for c in convs.values())

_OTP_CTX = re.compile(r"otp|code|verif|passcode|pin\b|one[- ]time", re.I)
def find_otp(body):
    """4-8 digit code near OTP/code/verification wording, else None. Skips digit runs that look like phone numbers/amounts."""
    if not body or not _OTP_CTX.search(body): return None
    for m in re.finditer(r"(?<![\d+.,-])(\d{4,8})(?![\d]|[.,]\d)", body):
        c = m.group(1)
        if re.fullmatch(r"(19|20)\d\d", c) and not re.search(r"otp|code|verif", body[max(0, m.start() - 25):m.start()], re.I): continue
        return c
    return None

def mark_thread_read(msgs):
    """local-only: mark received messages read; returns how many changed (KDE Connect has no mark-read D-Bus call)"""
    n = 0
    for m in msgs:
        if m.get("type") == 1 and not m.get("read", 1): m["read"] = 1; n += 1
    return n

def thread_matches(conv, query, name=""):
    """case-insensitive substring match on contact name, addresses and message bodies; empty query matches all"""
    q = (query or "").strip().lower()
    if not q: return True
    if q in (name or "").lower() or any(q in a.lower() for a in conv.get("addresses", [])): return True
    qd = re.sub(r"\D", "", q)
    if qd and any(qd in re.sub(r"\D", "", a) for a in conv.get("addresses", [])): return True
    return any(q in display_body(m).lower() for m in conv.get("msgs", {}).values())

def monitor_line_to_message(line):
    """one line of `busctl --user monitor --json=short` -> (member, message|None) for conversation signals, else None"""
    try: j = json.loads(line)
    except ValueError: return None
    if j.get("type") != "signal" or "conversations" not in (j.get("interface") or ""): return None
    m = j.get("member"); p = (j.get("payload") or {}).get("data") or []
    try:
        if m in ("conversationCreated", "conversationUpdated"):
            v = p[0]; v = v.get("data", v) if isinstance(v, dict) else v
            return m, parse_message(v)
        if m in ("conversationLoaded", "conversationRemoved"): return m, {"thread": int(p[0]), "count": int(p[1]) if len(p) > 1 else 0}
    except (IndexError, KeyError, ValueError, TypeError): return m, None
    return m, None

def request_threads(): return busctl_call("requestAllConversationThreads", "")
def request_thread(tid, n=50): return busctl_call("requestConversation", "xii", tid, 0, n)
def reply(tid, text): return busctl_call("replyToConversation", "xsav", tid, text, 0)
def send_new(number, text):
    if DRYRUN: print("DRYRUN send-new"); return 0, ""
    rc, o = sh(["kdeconnect-cli", "-d", DEV, "--send-sms", text, "--destination", number], 15)
    if rc == 0: return rc, o
    cl = sentinellink()          # fallback: the phone's own SmsManager through Sentinel (needs "Send text messages" ON in the phone panel)
    try:
        if cl and cl.supports("sms") and cl.sms(number, text): return 0, "sent via Sentinel"
    except Exception as e:
        if getattr(e, "code", "") == "disabled_on_phone": return 1, "Texting through Sentinel is switched off in the phone's Sentinel panel."
    return rc, o


# ---------- notifications (KDE Connect notifications plugin) ----------
# Device object .../notifications (iface org.kde.kdeconnect.device.notifications): activeNotifications() -> as,
# signals notificationPosted(s) / notificationRemoved(s) / allNotificationsRemoved(), sendReply(replyId, message).
# Each notification is an object .../notifications/<id> (iface ...notifications.notification): props
# internalId, appName, ticker, title, text, dismissable, hasIcon, silent, replyId; method dismiss(), reply().
NIF = "org.kde.kdeconnect.device.notifications"
NITEM = NIF + ".notification"
NOBJ = OBJ + "/notifications"

def _unwrap(v):
    """busctl --json variant {'type':..,'data':..} -> plain python value (recursive)"""
    if isinstance(v, dict) and "data" in v and "type" in v: return _unwrap(v["data"])
    if isinstance(v, dict): return {k: _unwrap(x) for k, x in v.items()}
    if isinstance(v, list): return [_unwrap(x) for x in v]
    return v

def parse_notification(props, nid=""):
    """props: dict from Properties.GetAll (variants or plain). Tolerates missing fields -> normalised dict."""
    p = _unwrap(props) if isinstance(props, (dict, list)) else {}
    if isinstance(p, list): p = p[0] if p and isinstance(p[0], dict) else {}
    s = lambda k: str(p.get(k) or "")
    return {"id": s("internalId") or str(nid), "app": s("appName"), "title": s("title"), "text": s("text") or s("ticker"),
            "dismissable": bool(p.get("dismissable", True)), "silent": bool(p.get("silent", False)), "reply_id": s("replyId")}

def notification_monitor_line(line):
    """one `busctl monitor --json=short` line -> (member, id|None) for notification signals, else None"""
    try: j = json.loads(line)
    except ValueError: return None
    if j.get("type") != "signal" or (j.get("interface") or "") != NIF: return None
    m = j.get("member"); p = (j.get("payload") or {}).get("data") or []
    if m in ("notificationPosted", "notificationUpdated", "notificationRemoved"):
        return (m, str(p[0])) if p and isinstance(p[0], (str, int)) else (m, None)
    if m == "allNotificationsRemoved": return m, None
    return None

def get_notification(nid):
    if DRYRUN: print("DRYRUN get-notification"); return None
    rc, o = sh(["busctl", "--user", "--json=short", "call", "org.kde.kdeconnect", f"{NOBJ}/{nid}", "org.freedesktop.DBus.Properties", "GetAll", "s", NITEM], 4)
    if rc != 0: return None
    try: return parse_notification(json.loads(o)["data"], nid)
    except (ValueError, KeyError, TypeError): return None

def active_notifications():
    """-> list of normalised notifications currently shown on the phone ([] if unreachable)"""
    if DRYRUN: print("DRYRUN active-notifications"); return []
    rc, o = sh(["busctl", "--user", "--json=short", "call", "org.kde.kdeconnect", NOBJ, NIF, "activeNotifications"], 4)
    if rc != 0: return []
    try: ids = _unwrap(json.loads(o)["data"]); ids = ids[0] if ids and isinstance(ids[0], list) else ids
    except (ValueError, KeyError, TypeError): return []
    return [n for n in (get_notification(i) for i in ids) if n]

def dismiss_notification(nid):
    if DRYRUN: print("DRYRUN dismiss"); return 0, ""
    return sh(["busctl", "--user", "call", "org.kde.kdeconnect", f"{NOBJ}/{nid}", NITEM, "dismiss"])

def reply_notification(reply_id, text):
    if DRYRUN: print("DRYRUN notification-reply"); return 0, ""
    return sh(["busctl", "--user", "call", "org.kde.kdeconnect", NOBJ, NIF, "sendReply", "ss", reply_id, text])


# ---------- status: battery, find-my-phone, media (KDE Connect plugins) ----------
# battery (.../battery, iface org.kde.kdeconnect.device.battery): props charge (i), isCharging (b); signal refreshed(bi).
# findmyphone (.../findmyphone): ring().  mprisremote (.../mprisremote): props player, isPlaying, title, artist; sendAction(s).
# Ringer mode / DND is NOT exposed by KDE Connect, so the header cannot show it (see HANDOFF).
BIF, FIF, MIF = "org.kde.kdeconnect.device.battery", "org.kde.kdeconnect.device.findmyphone", "org.kde.kdeconnect.device.mprisremote"
MEDIA_ACTIONS = ("Previous", "PlayPause", "Next")

def parse_battery(charge, charging):
    """-> {'charge': int 0..100 | None, 'charging': bool}; tolerates junk (-1 means unknown in KDE Connect)"""
    try: c = int(charge)
    except (TypeError, ValueError): c = None
    if c is not None and not 0 <= c <= 100: c = None
    return {"charge": c, "charging": str(charging).lower() in ("true", "1")}

def battery_text(b):
    if not b or b.get("charge") is None: return "battery ?"
    return f'battery {b["charge"]}%' + (" ⚡" if b["charging"] else "")

def battery_monitor_line(line):
    """`busctl monitor --json=short` line -> battery dict for the refreshed(bi) signal, else None"""
    try: j = json.loads(line)
    except ValueError: return None
    if j.get("type") != "signal" or (j.get("interface") or "") != BIF or j.get("member") != "refreshed": return None
    p = (j.get("payload") or {}).get("data") or []
    return parse_battery(p[1], p[0]) if len(p) >= 2 else None

def get_battery():
    """-> battery dict or None if the plugin is not available / phone unreachable"""
    if DRYRUN: print("DRYRUN get-battery"); return None
    out = []
    for prop in ("charge", "isCharging"):
        rc, o = sh(["busctl", "--user", "--json=short", "get-property", "org.kde.kdeconnect", f"{OBJ}/battery", BIF, prop], 3)
        if rc != 0: return None
        try: out.append(_unwrap(json.loads(o)["data"]))
        except (ValueError, KeyError, TypeError): return None
    return parse_battery(out[0], out[1])

def find_phone():
    if DRYRUN: print("DRYRUN find-phone"); return 0, ""
    return sh(["busctl", "--user", "call", "org.kde.kdeconnect", f"{OBJ}/findmyphone", FIF, "ring"], 5)

def parse_tel_url(url):
    """tel:/callto:/sms:/smsto: link -> ("dial"|"sms", number) or None. Never dials; the user presses CALL. Rejects anything that is not a plain number."""
    import urllib.parse
    m = re.match(r"^(tel|callto|sms|smsto):(?://)?([^?#]*)", (url or "").strip(), re.I)
    if not m: return None
    num = urllib.parse.unquote(m.group(2)).strip()
    num = re.sub(r"[\s().-]", "", num)
    if not re.fullmatch(r"\+?[0-9*#]{2,20}", num): return None
    return ("dial" if m.group(1).lower() in ("tel", "callto") else "sms"), num

def get_connectivity():
    """-> {'type': '5G', 'bars': 0..4} or None (plugin missing / phone offline)"""
    if DRYRUN: return None
    base = f"{OBJ}/connectivity_report"; out = {}
    for prop, key in (("cellularNetworkType", "type"), ("cellularNetworkStrength", "bars")):
        rc, o = sh(["busctl", "--user", "--json=short", "get-property", "org.kde.kdeconnect", base, "org.kde.kdeconnect.device.connectivity_report", prop], 3)
        if rc != 0: return None
        try: out[key] = json.loads(o)["data"]
        except (ValueError, KeyError): return None
    try: out["bars"] = max(0, min(4, int(out["bars"])))
    except (TypeError, ValueError): out["bars"] = 0
    out["type"] = re.sub(r"[^A-Za-z0-9+ ]", "", str(out["type"]))[:8]
    return out

def ping(message=""):
    message = (message or "").strip()[:200] or "Ping from Sentinel"
    if DRYRUN: print("DRYRUN ping"); return True, "dry run"
    rc, o = sh(["kdeconnect-cli", "-d", DEV, "--ping-msg", message], 8)
    return (True, "Ping sent.") if rc == 0 else (False, "Ping failed: " + o.strip()[:100])

def phone_calls(limit=30):
    """the phone's own call log via the Sentinel app (read-only) -> [{"number","name","kind","ts","dur"}], [] when unavailable or switched off on the phone"""
    if DRYRUN: return []
    try:
        cl = sentinellink()
        if not cl: return []
        kinds = {1: "IN", 2: "OUT", 3: "MISSED", 5: "REJECTED"}
        return [{"number": str(r.get("number") or ""), "name": str(r.get("name") or ""), "kind": kinds.get(r.get("type"), "?"), "ts": int(r.get("date") or 0) // 1000, "dur": int(r.get("duration") or 0)} for r in cl.calls(limit)]
    except Exception: return []


def media_action(action):
    if action not in MEDIA_ACTIONS: return 1, "unknown action"
    if DRYRUN: print("DRYRUN media", action); return 0, ""
    return sh(["busctl", "--user", "call", "org.kde.kdeconnect", f"{OBJ}/mprisremote", MIF, "sendAction", "s", action], 5)

def get_media():
    """-> {'title','artist','playing'} or None when nothing is playing / plugin missing"""
    if DRYRUN: return None
    vals = {}
    for prop in ("title", "artist", "isPlaying"):
        rc, o = sh(["busctl", "--user", "--json=short", "get-property", "org.kde.kdeconnect", f"{OBJ}/mprisremote", MIF, prop], 3)
        if rc != 0: return None
        try: vals[prop] = _unwrap(json.loads(o)["data"])
        except (ValueError, KeyError, TypeError): return None
    if not vals.get("title"): return None
    return {"title": str(vals["title"]), "artist": str(vals.get("artist") or ""), "playing": bool(vals.get("isPlaying"))}


# ---------- incoming-call caller label ----------
def caller_label(summary, body, book=None):
    """Incoming-call notification text -> text with the contact name when the number is known.
    Never raises; returns 'summary body' unchanged when nothing matches."""
    text = f"{summary or ''} {body or ''}".strip()
    try:
        m = re.search(r"\+?\d[\d ()\-.]{5,}\d", text)
        if not m: return text
        name = (book or Book()).name(m.group(0))
        if not name: return text
        return f"{summary or ''} {name} ({m.group(0).strip()})".strip()
    except Exception:
        return text


# ---------- voice helpers (ultron-act pcall / ptext / pread) ----------
def resolve_contact(book, query):
    """spoken name or digits -> ('ok', name, number) | ('none', query, '') | ('many', [names], ''). Exact name wins, then a unique match."""
    q = (query or "").strip().lower()
    if not q: return "none", "", ""
    qd = re.sub(r"[^\d+]", "", q)
    if len(re.sub(r"\D", "", qd)) >= 5 and not re.search(r"[a-z]", q): return "ok", book.name(qd) or qd, qd
    hits = [c for c in book.contacts if q in c["name"].lower()]
    exact = [c for c in hits if c["name"].lower() == q] or [c for c in hits if q in c["name"].lower().split()]
    if len(exact) == 1: hits = exact
    if not hits: return "none", query, ""
    if len({c["name"] for c in hits}) > 1: return "many", sorted({c["name"] for c in hits})[:4], ""
    return "ok", hits[0]["name"], hits[0]["numbers"][0]

def read_summary(notifs, limit=5):
    """spoken digest of phone notifications (counts first, then the newest few; nothing is logged)"""
    ns = [n for n in notifs if n.get("title") or n.get("text")]
    if not ns: return "No notifications on the phone."
    out = [f"{len(ns)} notification{'s' if len(ns) != 1 else ''} on the phone."]
    for n in ns[:limit]:
        body = n.get("text") or ""
        if find_otp(f"{n.get('title') or ''} {body}"): body = "a verification code (not read aloud)"      # codes are never spoken
        out.append(f"{n['title'] or n['app']}: {body}".strip(": ")[:160] + ".")
    return " ".join(out)


# ---------- share to phone (KDE Connect share plugin over D-Bus; never logs paths or text) ----------
SIF = "org.kde.kdeconnect.device.share"; SHARE_MAX = 20

def share_paths(paths):
    """-> list of absolute regular-file paths (dirs, missing, unreadable and duplicates dropped; capped)."""
    out = []
    for p in paths or []:
        p = os.path.realpath(os.path.expanduser(str(p)))
        if os.path.isfile(p) and os.access(p, os.R_OK) and p not in out: out.append(p)
    return out[:SHARE_MAX]

def share_files(paths):
    """-> (ok, message, count). Sends local files via the share plugin's shareUrls."""
    fs = share_paths(paths)
    if not fs: return False, "No readable files to send.", 0
    uris = [__import__("pathlib").Path(f).as_uri() for f in fs]
    if DRYRUN: print("DRYRUN share <%d files>" % len(uris)); return True, "dry run", len(uris)
    rc, o = sh(["busctl", "--user", "call", "org.kde.kdeconnect", f"{OBJ}/share", SIF, "shareUrls", "as", str(len(uris)), *uris], 10)
    if rc != 0: return False, "Send failed: " + o.strip()[:100], 0
    return True, "Sent %d file%s to the phone." % (len(uris), "" if len(uris) == 1 else "s"), len(uris)

def share_text(text):
    """-> (ok, message). Sends text (e.g. the clipboard) to the phone's clipboard/share."""
    t = (text or "").strip()
    if not t: return False, "Nothing to send (clipboard is empty)."
    if len(t) > 100000: return False, "Text too long to send."
    if DRYRUN: print("DRYRUN share text <%d chars>" % len(t)); return True, "dry run"
    rc, o = sh(["busctl", "--user", "call", "org.kde.kdeconnect", f"{OBJ}/share", SIF, "shareText", "s", t], 10)
    return (True, "Sent to the phone.") if rc == 0 else (False, "Send failed: " + o.strip()[:100])


# ---------- phone storage (KDE Connect sftp plugin) + recent transfers (names only, local, mode 600) ----------
SFTP = "org.kde.kdeconnect.device.sftp"; TRANSFERS_FILE = f"{CACHE}/transfers.json"; TRANSFERS_MAX = 30

def _atomic_json(path, data):
    tmp = path + ".tmp"
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f: json.dump(data, f)
        os.replace(tmp, path); os.chmod(path, 0o600)
    except OSError: pass

def parse_busctl_value(o):
    """'b true' -> True, 's "/x"' -> '/x' (busctl one-line output); None if unparsable."""
    o = (o or "").strip()
    if o.startswith("b "): return o[2:].strip() == "true"
    m = re.match(r's\s+"(.*)"$', o)
    return m.group(1).replace('\\"', '"').replace("\\\\", "\\") if m else None

def storage_state():
    """-> 'offline' (phone unreachable / no sftp plugin) | 'unmounted' | 'mounted'. DRYRUN -> 'offline'."""
    if DRYRUN: return "offline"
    if not reachable(): return "offline"
    rc, o = sh(["busctl", "--user", "call", "org.kde.kdeconnect", f"{OBJ}/sftp", SFTP, "isMounted"], 5)
    if rc != 0: return "offline"
    return "mounted" if parse_busctl_value(o) else "unmounted"

def open_storage():
    """Mount the phone via sftp (if needed) and open the mount point in the file manager. -> (ok, message)."""
    if DRYRUN: print("DRYRUN open-storage"); return True, "dry run"
    st = storage_state()
    if st == "offline": return False, "Phone is offline or the sftp plugin is off; cannot open storage."
    if st == "unmounted":
        rc, o = sh(["busctl", "--user", "call", "org.kde.kdeconnect", f"{OBJ}/sftp", SFTP, "mountAndWait"], 30)
        if rc != 0 or parse_busctl_value(o) is not True:
            rc2, e = sh(["busctl", "--user", "call", "org.kde.kdeconnect", f"{OBJ}/sftp", SFTP, "getMountError"], 5)
            return False, "Mount failed: " + ((parse_busctl_value(e) if rc2 == 0 else None) or o.strip() or "unknown error")[:100]
    rc, o = sh(["busctl", "--user", "call", "org.kde.kdeconnect", f"{OBJ}/sftp", SFTP, "mountPoint"], 5)
    mp = parse_busctl_value(o) if rc == 0 else None
    if not mp or not os.path.isdir(mp): return False, "Mounted, but the mount point is not available yet."
    try: subprocess.Popen(["xdg-open", mp], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError as e: return False, "Could not open the file manager: " + str(e)[:80]
    return True, "Phone storage opened."

def transfers_load():
    try: d = json.load(open(TRANSFERS_FILE))
    except (OSError, ValueError): return []
    return [t for t in d if isinstance(t, dict) and isinstance(t.get("name"), str)][:TRANSFERS_MAX] if isinstance(d, list) else []

def transfers_add(names, kind="file", ts=None):
    """Remember sent item names (basenames only; text/links are stored as a count label, never the content)."""
    items = transfers_load(); now = ts if ts is not None else time.time()
    for n in reversed([os.path.basename(str(n)) for n in names or [] if n]): items.insert(0, {"name": n[:120], "kind": kind, "ts": now})
    items = items[:TRANSFERS_MAX]; _atomic_json(TRANSFERS_FILE, items); return items

def text_label(text):
    """Label for a sent text/link that never contains the content: 'Link' for a URL, else 'Text (N chars)'."""
    t = (text or "").strip()
    return "Link" if re.match(r"https?://\S+$", t) else "Text (%d chars)" % len(t)


# ---------- command palette (Ctrl+K) ----------
PALETTE_ACTIONS = (("open files", "files", "Open the FILES page"), ("send clipboard", "clip", "Send the clipboard text to the phone"), ("find phone", "find", "Ring the phone"), ("locate phone", "locate", "Live GPS location of the phone + Lost mode"), ("view screen", "mirror", "View the phone screen"), ("open dialer", "page0", "Go to DIAL"), ("open people", "page1", "Go to PEOPLE"), ("open texts", "page2", "Go to TEXTS"), ("open alerts", "page3", "Go to ALERTS"),
                   ("lock laptop", "laptop_lock", "Lock this laptop's screen"), ("screenshot laptop", "laptop_screenshot", "Take a screenshot of this laptop"), ("mute laptop", "laptop_mute", "Mute/unmute this laptop's audio"))

def fuzzy_score(query, text):
    """0 = no match; higher is better. Substring beats prefix-of-word beats in-order subsequence."""
    q, t = (query or "").strip().lower(), (text or "").lower()
    if not q: return 1
    if t == q: return 100
    if t.startswith(q): return 80
    if any(w.startswith(q) for w in t.split()): return 70
    if q in t: return 50
    i = 0
    for ch in t:
        if i < len(q) and ch == q[i]: i += 1
    return 20 if i == len(q) else 0

def palette_results(query, book, limit=8):
    """-> list of dicts {label, sub, kind, arg}. kinds: call(arg=number) text(arg=(number, message)) action(arg=key) contact(arg=number).
    'text <name> <msg>' only PROPOSES a text; the UI must confirm before sending."""
    q = (query or "").strip(); out = []
    m = re.match(r"(?i)^(call|dial)\s+(.+)$", q)
    if m:
        st, nm, num = resolve_contact(book, m.group(2))
        if st == "ok": out.append({"label": f"Call {nm}", "sub": num, "kind": "call", "arg": num})
        elif st == "many": out += [{"label": f"Call {n}", "sub": "ambiguous: pick one", "kind": "contact", "arg": n} for n in nm]
        return out[:limit]
    m = re.match(r"(?i)^(text|sms|message)\s+(\S+)\s+(.+)$", q)
    if m:
        st, nm, num = resolve_contact(book, m.group(2))
        if st == "ok": out.append({"label": f"Text {nm}", "sub": m.group(3)[:80], "kind": "text", "arg": (num, m.group(3).strip())})
        return out[:limit]
    scored = [(fuzzy_score(q, a[0]), a) for a in PALETTE_ACTIONS]
    out += [{"label": a[0].upper(), "sub": a[2], "kind": "action", "arg": a[1]} for s, a in sorted(scored, key=lambda x: -x[0]) if s]
    cs = sorted(((fuzzy_score(q, c["name"]), c) for c in book.contacts), key=lambda x: (-x[0], x[1]["name"]))
    for s, c in cs:
        if s and c["numbers"]: out.append({"label": c["name"], "sub": "Enter: call", "kind": "call", "arg": c["numbers"][0]})
        if len(out) >= limit: break
    return out[:limit]


# ------------------------------------------------------------------ settings (settings.json, mode 600)
SETTINGS_FILE = f"{CONF}/settings.json"; AUTOSTART_FILE = f"{HOME}/.config/autostart/ultron-phone.desktop"
DEFAULT_REJECT_TEXTS = ["Can't talk right now, I'll call you back.", "In a meeting, will text later.", "Driving, will call when I stop.", "Call me on WhatsApp instead."]
REJECT_MAX = 6; REJECT_LEN = 160
DEFAULT_QUICK = ["On my way.", "Thanks!", "Can I call you later?"]; QUICK_MAX = 8; QUICK_LEN = 160
SETTINGS_DEFAULTS = {"quick_replies": DEFAULT_QUICK, "reject_texts": DEFAULT_REJECT_TEXTS, "default_sim": None, "notifications": True, "low_battery": 20, "autostart": False}

def settings_clean(d):
    """Validate/normalise a settings dict; anything wrong falls back to the default for that key."""
    d = d if isinstance(d, dict) else {}; o = {}
    rt = d.get("reject_texts")
    if isinstance(rt, list):
        o["reject_texts"] = [t.strip()[:REJECT_LEN] for t in rt if isinstance(t, str) and t.strip()][:REJECT_MAX]
    else: o["reject_texts"] = list(DEFAULT_REJECT_TEXTS)
    qr = d.get("quick_replies")
    o["quick_replies"] = [t.strip()[:QUICK_LEN] for t in qr if isinstance(t, str) and t.strip()][:QUICK_MAX] if isinstance(qr, list) else list(DEFAULT_QUICK)
    s = d.get("default_sim"); o["default_sim"] = s if isinstance(s, int) and not isinstance(s, bool) and s >= 0 else None
    n = d.get("notifications"); o["notifications"] = n if isinstance(n, bool) else True
    a = d.get("autostart"); o["autostart"] = a if isinstance(a, bool) else False
    b = d.get("low_battery"); o["low_battery"] = b if isinstance(b, int) and not isinstance(b, bool) and 0 <= b <= 100 else 20
    return o

def settings_load():
    try:
        with open(SETTINGS_FILE) as f: return settings_clean(json.load(f))
    except (OSError, ValueError): return settings_clean({})

def settings_save(d):
    d = settings_clean(d); _atomic_json(SETTINGS_FILE, d); return d

def autostart_set(on, path=None):
    """Create/remove the start-with-login desktop entry. Returns True if the state now matches `on`."""
    path = path or AUTOSTART_FILE
    try:
        if on:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            exe = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), "ultron-phone"))
            body = f"[Desktop Entry]\nType=Application\nName=Sentinel\nExec={exe}\nX-GNOME-Autostart-enabled=true\nTerminal=false\n"
            with open(path, "w") as f: f.write(body)
        elif os.path.exists(path): os.remove(path)
        return os.path.exists(path) == bool(on)
    except OSError: return False

def autostart_is_on(path=None): return os.path.exists(path or AUTOSTART_FILE)


class PhoneWatch:
    """Pure phone-state watcher -> list of (kind, text) toast events. No I/O, no numbers or names in any text.
    kinds: lowbatt, lost, regained, missed. Debounced: link loss needs `lost_polls` consecutive down polls (first
    observation never fires), low-battery re-arms only after charging or +5 points over the threshold, missed calls
    are rate-limited to one per `missed_gap` seconds."""
    def __init__(self, lost_polls=2, missed_gap=20):
        self.lost_polls, self.missed_gap = lost_polls, missed_gap
        self.up = None; self.down_n = 0; self.lost = False
        self.low_fired = False; self.prev_call = None; self.offhook = False; self.last_missed = None

    def link(self, up):
        if self.up is None: self.up = bool(up); self.down_n = 0; return []
        out = []
        if up:
            if self.lost: out.append(("regained", "Phone is back on the link"))
            self.lost = False; self.down_n = 0
        else:
            self.down_n += 1
            if self.down_n >= self.lost_polls and not self.lost: self.lost = True; out.append(("lost", "Phone went offline"))
        self.up = bool(up); return out

    def battery(self, pct, charging, threshold):
        if pct is None or not isinstance(threshold, int) or threshold <= 0: return []
        if charging or pct >= threshold + 5: self.low_fired = False; return []
        if pct < threshold and not self.low_fired: self.low_fired = True; return [("lowbatt", f"Phone battery low: {int(pct)}%")]
        return []

    def call(self, state, now):
        if state is None: return []
        prev, self.prev_call = self.prev_call, state
        if state == "offhook": self.offhook = True
        out = []
        if prev == "ringing" and state == "idle" and not self.offhook:
            if self.last_missed is None or now - self.last_missed >= self.missed_gap: self.last_missed = now; out.append(("missed", "Missed call"))
        if state == "idle": self.offhook = False
        return out


# ---------- pinned notifications (local snapshots, survive the phone dismissing them) ----------
PINS_FILE = f"{CACHE}/pins.json"; PINS_MAX = 20
def pin_key(n): return f'{(n.get("app") or "")[:40]}|{(n.get("title") or "")[:80]}'
def pins_load(path=None):
    try: d = json.load(open(path or PINS_FILE))
    except (OSError, ValueError): return []
    return [p for p in d if isinstance(p, dict) and p.get("key")][:PINS_MAX] if isinstance(d, list) else []
def pin_has(n, path=None): return any(p["key"] == pin_key(n) for p in pins_load(path))
def pin_add(n, path=None):
    """-> (ok, reason). Verification codes are never stored."""
    if find_otp(f'{n.get("title") or ""} {n.get("text") or ""}'): return False, "otp"
    ps = [p for p in pins_load(path) if p["key"] != pin_key(n)]
    ps.insert(0, {"key": pin_key(n), "app": (n.get("app") or "")[:40], "title": (n.get("title") or "")[:80], "text": (n.get("text") or "")[:300]})
    _atomic_json(path or PINS_FILE, ps[:PINS_MAX]); return True, ""
def pin_remove(n, path=None): _atomic_json(path or PINS_FILE, [p for p in pins_load(path) if p["key"] != pin_key(n)])
