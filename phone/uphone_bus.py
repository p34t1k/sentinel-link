"""uphone_bus: the phone-event bus published by ultron-linkd (no Qt, stdlib only).
Signals (user D-Bus, interface org.sentinel.Link, path /org/sentinel/Link, one string arg = JSON) AND a JSONL unix socket ($XDG_RUNTIME_DIR/ultron-link.sock, mode 600).
Redaction happens HERE: every payload is whitelisted per event and every string is scrubbed (OTP codes and 5+ digit runs/phone numbers), so no consumer can see them.
Socket commands (one JSON per line): subscribe | recent | state | run {name,args} (approved is ALWAYS false over the socket: gated actions never run from here) | emit PhoneButton {name}."""
import json, os, re, socket, socketserver, subprocess, threading, time
import uphone_core as C

SCHEMA = {   # event -> {field: type}
    "LinkChanged": {"state": str, "path": str},
    "CallRinging": {"known": bool, "name": str},
    "CallActive": {}, "CallEnded": {},
    "SmsReceived": {"thread": int, "sender": str, "preview": str, "has_code": bool},
    "BatteryLow": {"pct": int, "charging": bool},
    "BatteryFull": {"pct": int, "charging": bool},
    "MediaChanged": {"title": str, "artist": str, "playing": bool},
    "ClipboardReceived": {"chars": int},
    "PhoneButton": {"name": str},
}
BUTTONS = ("ask", "listen", "status", "find_laptop", "lock_laptop")   # PhoneButton names the phone may send
IFACE, OBJ = "org.sentinel.Link", "/org/sentinel/Link"

def sock_path(): return os.environ.get("UPHONE_BUS_SOCK") or os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "ultron-link.sock")

def scrub(s, maxlen=80):
    s = str(s or "")
    code = C.find_otp(s)
    if code: s = s.replace(code, "•••")
    s = re.sub(r"\+?\d[\d\s().-]{4,}\d", "•••", s)          # phone-number-like runs
    s = re.sub(r"\d{5,}", "•••", s)
    return re.sub(r"\s+", " ", s).strip()[:maxlen]

def sanitize(event, payload):
    """-> clean dict or None (unknown event). Only whitelisted fields survive, typed and scrubbed."""
    sch = SCHEMA.get(event)
    if sch is None: return None
    out = {}
    for k, t in sch.items():
        v = (payload or {}).get(k)
        if t is str: out[k] = scrub(v, 120 if k == "preview" else 60)
        elif t is bool: out[k] = bool(v)
        elif t is int:
            try: out[k] = int(v)
            except (TypeError, ValueError): out[k] = 0
    if event == "PhoneButton" and out.get("name") not in BUTTONS: return None
    if event == "CallRinging" and not out.get("known"): out["name"] = ""
    return out

class Bus:
    def __init__(self, dbus=True, keep=50):
        self.dbus, self.recent, self.subs, self.lock, self.keep, self.state = dbus, [], [], threading.Lock(), keep, {}
        self.srv = None
    def emit(self, event, payload=None):
        clean = sanitize(event, payload)
        if clean is None: return None
        msg = {"event": event, "t": int(time.time()), "data": clean}
        line = json.dumps(msg, separators=(",", ":"))
        with self.lock:
            self.recent.append(msg); self.recent = self.recent[-self.keep:]
            subs = list(self.subs)
        for q in subs:
            try: q.sendall((line + "\n").encode())
            except OSError: self._drop(q)
        if self.dbus and not C.DRYRUN:
            try: subprocess.Popen(["busctl", "--user", "emit", OBJ, IFACE, event, "s", line], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError: pass
        return msg
    def _drop(self, q):
        with self.lock:
            if q in self.subs: self.subs.remove(q)
    def serve(self, path=None):
        path = path or sock_path()
        try: os.unlink(path)
        except OSError: pass
        bus = self
        class H(socketserver.StreamRequestHandler):
            def handle(self):
                for raw in self.rfile:
                    try: req = json.loads(raw.decode() or "{}")
                    except ValueError: self._w({"ok": False, "msg": "bad json"}); continue
                    c = req.get("cmd")
                    if c == "subscribe":
                        with bus.lock: bus.subs.append(self.request)
                        self._w({"ok": True, "msg": "subscribed"}); return self._hold()
                    if c == "recent": self._w({"ok": True, "events": list(bus.recent)})
                    elif c == "state": self._w({"ok": True, "state": bus.state})
                    elif c == "run":
                        import uphone_commands as K
                        args = req.get("args") or {}
                        if not isinstance(args, dict) or "approved" in args: self._w({"ok": False, "msg": "bad args"}); continue
                        try: ok, m = K.run(str(req.get("name", "")), approved=False, **args)
                        except Exception: ok, m = False, "bad args"
                        self._w({"ok": ok, "msg": m})
                    elif c == "emit" and req.get("event") == "PhoneButton":
                        r = bus.emit("PhoneButton", req.get("data") or {}); self._w({"ok": bool(r), "msg": "sent" if r else "rejected"})
                    else: self._w({"ok": False, "msg": "unknown command"})
            def _w(self, o): self.wfile.write((json.dumps(o) + "\n").encode()); self.wfile.flush()
            def _hold(self):
                try:
                    while self.request.recv(1): pass
                except OSError: pass
                bus._drop(self.request)
        class S(socketserver.ThreadingMixIn, socketserver.UnixStreamServer): daemon_threads = True
        old = os.umask(0o177); self.srv = S(path, H); os.umask(old)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start(); return path
    def close(self):
        if self.srv: self.srv.shutdown(); self.srv.server_close()

def request(obj, path=None, timeout=3):
    """client helper: one request, one reply line"""
    s = socket.socket(socket.AF_UNIX); s.settimeout(timeout); s.connect(path or sock_path()); s.sendall((json.dumps(obj) + "\n").encode())
    r = b""
    while not r.endswith(b"\n"):
        c = s.recv(65536)
        if not c: break
        r += c
    s.close(); return json.loads(r.decode() or "{}")

def subscribe(path=None):
    """generator of event dicts (blocks); for Sentinel / scripts"""
    s = socket.socket(socket.AF_UNIX); s.connect(path or sock_path()); s.sendall(b'{"cmd":"subscribe"}\n'); f = s.makefile("r")
    f.readline()
    for ln in f:
        try: yield json.loads(ln)
        except ValueError: continue
