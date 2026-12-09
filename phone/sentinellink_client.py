"""SentinelLink side-channel client (laptop). Protocol: see OVERNIGHT.md "FIXED PROTOCOL" / PROTOCOL.md. stdlib only.
HTTPS (mutual TLS) over the tailnet to <host>:8765 when the config has "tls": true (REQUIRED once the phone runs SentinelLink build 4+):
the laptop presents its KDE Connect certificate, and the phone's certificate must equal the one stored in ~/.config/kdeconnect/trusted_devices
(pinned: no CA, no hostname trust). No fallback to plain HTTP. `Authorization: Bearer <token>` stays as a second factor.
  POST /dial {"number":..} | POST /hangup | POST /answer | GET /status -> {"call":"idle|ringing|offhook|unknown"}
Never logs numbers or the token.  Config: ~/.config/ultron-phone/ultronlink.json {"host","port","token"} (mode 600)."""
import base64, configparser, hashlib, hmac, http.client, json, os, re, socket, ssl, stat, urllib.request, urllib.error
CONF_PATH = os.path.expanduser("~/.config/ultron-phone/ultronlink.json")
DEFAULT_PORT = 8765
TIMEOUT = 5.0

class SentinelLinkError(Exception):
    def __init__(self, code, message="", status=0): super().__init__(f"{code}: {message}"); self.code, self.message, self.status = code, message, status

def _cfg_device():
    """the phone's KDE Connect id: from the SentinelLink config (written by the first-run setup), never hardcoded"""
    import json as _j
    try: return str(_j.load(open(os.path.expanduser("~/.config/ultron-phone/ultronlink.json"))).get("device") or "")
    except (OSError, ValueError, AttributeError): return ""
PRIMARY_DEV = _cfg_device()
ACTIVE_PATH = os.environ.get("UPHONE_ACTIVE_FILE") or os.path.expanduser("~/.config/ultron-phone/active_device")

def _active_matches(cfg):
    """SentinelLink features belong to ONE phone (the one with the app and the token). If another paired device is active, they are off."""
    try: act = open(ACTIVE_PATH).read().strip() or PRIMARY_DEV
    except OSError: act = PRIMARY_DEV
    return act == str(cfg.get("device") or PRIMARY_DEV)

def load_config(path=None):
    """-> dict or None when missing/unusable (including a config readable by group/others, or another device being active)."""
    default = path is None
    path = path or CONF_PATH
    try:
        if os.stat(path).st_mode & (stat.S_IRWXG | stat.S_IRWXO): return None
        c = json.load(open(path))
        if not (c.get("host") and c.get("token")): return None
        if default and not _active_matches(c): return None
        return {"host": str(c["host"]), "port": int(c.get("port", DEFAULT_PORT)), "token": str(c["token"]),
                "tls": c.get("tls") is True, "device": str(c.get("device") or PRIMARY_DEV)}
    except (OSError, ValueError, TypeError, AttributeError): return None

def clean_number(n): return re.sub(r"[^\d+*#]", "", n or "")[:32]

def _kde_dir(): return os.environ.get("ULTRON_KDE_DIR") or os.path.expanduser("~/.config/kdeconnect")

def pinned_der(dev):
    """the phone's certificate (DER) exactly as KDE Connect stored it when the two were paired"""
    cp = configparser.RawConfigParser(); cp.optionxform = str; cp.read(os.path.join(_kde_dir(), "trusted_devices"))
    txt = cp.get(dev, "certificate").replace("\\n", "\n").strip()
    return ssl.PEM_cert_to_DER_cert(txt) if "BEGIN CERTIFICATE" in txt else base64.b64decode(txt)

def tls_context():
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE        # identity is the PIN below, not a CA/hostname
    ctx.load_cert_chain(os.path.join(_kde_dir(), "certificate.pem"), os.path.join(_kde_dir(), "privateKey.pem"))
    return ctx

class Client:
    def __init__(self, host, port, token, timeout=TIMEOUT, tls=False, dev=PRIMARY_DEV):
        self.host, self.port, self.token, self.timeout, self.tls, self.dev = host, int(port), token, timeout, bool(tls), dev
        if not self.tls and str(host) not in ("127.0.0.1", "localhost", "::1"):      # plain HTTP, token included, never leaves this machine
            raise SentinelLinkError("plaintext_refused", "refusing plain HTTP to a remote host")
        self.base = f"{'https' if tls else 'http'}://{host}:{port}"
    @classmethod
    def from_config(cls, path=None):
        c = load_config(path); return cls(c["host"], c["port"], c["token"], tls=c["tls"], dev=c["device"]) if c else None
    def _conn(self, timeout):
        """-> connected http.client connection. TLS mode: mutual TLS + the phone's certificate must equal the pinned one, else SentinelLinkError."""
        if not self.tls: return http.client.HTTPConnection(self.host, self.port, timeout=timeout)
        try:
            conn = http.client.HTTPSConnection(self.host, self.port, timeout=timeout, context=tls_context()); conn.connect()
            der = conn.sock.getpeercert(binary_form=True)
            if not der or not hmac.compare_digest(hashlib.sha256(der).digest(), hashlib.sha256(pinned_der(self.dev)).digest()):
                conn.close(); raise SentinelLinkError("pin_mismatch", "the phone's certificate is not the paired one")
            return conn
        except SentinelLinkError: raise
        except TimeoutError: raise SentinelLinkError("timeout", "no reply")
        except ssl.SSLError as e: raise SentinelLinkError("tls_failed", type(e).__name__)
        except (OSError, ValueError, KeyError, configparser.Error) as e: raise SentinelLinkError("unreachable", type(e).__name__)
    def _req(self, method, path, body=None):
        # (a "disabled_on_phone" 403 means the phone's own panel switched that feature off; callers show SentinelLinkError.code)
        data = json.dumps(body if body is not None else {}).encode() if method == "POST" else None
        conn = self._conn(self.timeout)
        try:
            conn.request(method, path, body=data, headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"})
            resp = conn.getresponse(); raw = resp.read().decode() or "{}"; status = resp.status
        except TimeoutError: raise SentinelLinkError("timeout", "no reply (request may have been delivered)")
        except ssl.SSLError as e: raise SentinelLinkError("tls_failed", type(e).__name__)
        except (OSError, http.client.HTTPException, ValueError) as e: raise SentinelLinkError("unreachable", type(e).__name__)
        finally: conn.close()
        try: out = json.loads(raw)
        except ValueError: out = {}
        if status >= 400: raise SentinelLinkError(str(out.get("error", "http_%d" % status)) if isinstance(out, dict) else "http_%d" % status, "", status)
        if not isinstance(out, dict): raise SentinelLinkError("bad_response")
        return out
    def status(self): return self._req("GET", "/status")
    def totp_offer(self, label, secret):
        """Offer a lock-screen code secret to the phone over the encrypted link; it is only stored if the user accepts on the phone."""
        return self._req("POST", "/totp/offer", {"label": str(label)[:40], "secret": str(secret)})
    def call_state(self): return str(self.status().get("call", "unknown"))
    def sims(self):
        """-> ([{"index":int,"label":str}], default_index or None). Bad entries are dropped."""
        out = self._req("GET", "/sims"); L = []
        for x in out.get("sims") or []:
            try: L.append({"index": int(x["index"]), "label": str(x.get("label") or "SIM %d" % (int(x["index"]) + 1))[:24]})
            except (KeyError, TypeError, ValueError, AttributeError): pass
        d = out.get("default")
        return L, (d if isinstance(d, int) and not isinstance(d, bool) else None)
    def set_sim(self, index):
        if not isinstance(index, int) or isinstance(index, bool) or index < 0: raise SentinelLinkError("bad_request", "bad sim index")
        return bool(self._req("POST", "/sim", {"index": index}).get("ok", True))
    def dial(self, number, sim=None):
        """Never auto-retried by callers: a retry could place a second call."""
        n = clean_number(number)
        if not n: raise SentinelLinkError("bad_request", "empty number")
        body = {"number": n}
        if isinstance(sim, int) and not isinstance(sim, bool) and sim >= 0: body["sim"] = sim
        out = self._req("POST", "/dial", body)
        if out.get("ok") is not True: raise SentinelLinkError("dial_failed")
        return out
    def hangup(self): return bool(self._req("POST", "/hangup").get("ok"))
    def answer(self): return bool(self._req("POST", "/answer").get("ok"))
    def caps(self):
        """-> {"v":int,"endpoints":[str],"perms":{..}}; an older APK answers 404 -> {"v":1,"endpoints":[...legacy...],"perms":{}}."""
        try: out = self._req("GET", "/caps")
        except SentinelLinkError as e:
            if e.status != 404: raise
            return {"v": 1, "endpoints": ["status", "dial", "hangup", "answer", "sims", "sim"], "perms": {}}
        return {"v": out.get("v") if isinstance(out.get("v"), int) else 1, "endpoints": [str(x) for x in out.get("endpoints") or []], "perms": out.get("perms") if isinstance(out.get("perms"), dict) else {}}
    def supports(self, endpoint):
        try: return endpoint in self.caps()["endpoints"]
        except SentinelLinkError: return False
    # ---- screen / camera streaming (APK with SentinelMedia): MJPEG over the same token HTTP server, NO adb ----
    def location(self): return self._req("GET", "/location")
    def set_lost(self, on): return self._req("POST", "/location/lost", {"on": bool(on)})
    def trail(self, since=0): return self._req("GET", "/location/trail?since=%d" % int(since)).get("points", [])
    def push_peer_location(self, lat, lon, acc=0.0, src=""): return self._req("POST", "/peer/location", {"lat": float(lat), "lon": float(lon), "acc": float(acc), "src": str(src)[:24]})

    def media(self):
        o = self._req("GET", "/media"); return {"screen": o.get("screen") is True, "camera": o.get("camera") is True, "h264": o.get("h264") is True, "camera_h264": o.get("camera_h264") is True, "control": o.get("control") is True}
    def start_media(self, kind, facing="back"):
        if kind == "screen": return self._req("POST", "/screen/start")
        if kind == "camera": return self._req("POST", "/camera/start", {"facing": "front" if facing == "front" else "back"})
        raise SentinelLinkError("bad_request", "kind")
    def stop_media(self, kind):
        if kind not in ("screen", "camera"): raise SentinelLinkError("bad_request", "kind")
        return bool(self._req("POST", "/%s/stop" % kind).get("ok"))
    def input(self, **ev):
        """tap/swipe/key on the phone (needs the SentinelLink control accessibility service). -> True | "needs_accessibility" """
        try: return bool(self._req("POST", "/input", ev).get("ok"))
        except SentinelLinkError as e:
            if e.status == 409 or e.code == "accessibility_off": return "needs_accessibility"
            raise
    def open_h264(self, kind="screen", timeout=12):
        """-> (conn, resp) raw Annex-B H.264 of the screen or camera (APK with hardware encoders); resp.getheader("X-Rotation"/"X-Mirror") describe the camera picture"""
        if kind not in ("screen", "camera"): raise SentinelLinkError("bad_request", "kind")
        conn = self._conn(timeout)
        conn.request("GET", "/%s.h264" % kind, headers={"Authorization": "Bearer " + self.token})
        resp = conn.getresponse()
        if resp.status != 200:
            conn.close(); raise SentinelLinkError("not_started" if resp.status == 409 else "http_%d" % resp.status, "", resp.status)
        return conn, resp
    def open_stream(self, kind, timeout=12):
        """-> (conn, resp) for GET /<kind>.mjpeg; the caller iterates frames() and closes conn. The token only travels in the header."""
        conn = self._conn(timeout)
        conn.request("GET", "/%s.mjpeg" % kind, headers={"Authorization": "Bearer " + self.token})
        resp = conn.getresponse()
        if resp.status != 200:
            conn.close(); raise SentinelLinkError("not_started" if resp.status == 409 else "http_%d" % resp.status, "", resp.status)
        return conn, resp
    def policy(self):
        """what the phone's own panel allows: {"master":bool,"features":{id:bool}} (APK with the control panel)"""
        o = self._req("GET", "/policy"); f = o.get("features") if isinstance(o.get("features"), dict) else {}
        return {"master": o.get("master") is True, "features": {k: v is True for k, v in f.items()}}
    def calls(self, limit=30):
        """the phone's recent calls, newest first: [{"number","name","type","date","duration"}]; type 1 in, 2 out, 3 missed, 5 rejected. Needs 'Read the call log' ON in the phone panel."""
        o = self._req("GET", "/calls?limit=%d" % max(1, min(int(limit), 100)))
        return [c for c in (o.get("calls") or []) if isinstance(c, dict)]
    def sms(self, number, text):
        """send a text through the phone's SmsManager (needs 'Send text messages' ON in the phone panel)"""
        n = clean_number(number)
        if not n or not isinstance(text, str) or not text.strip() or len(text) > 600: raise SentinelLinkError("bad_request", "number/text")
        return bool(self._req("POST", "/sms", {"number": n, "text": text}).get("ok"))
    def lock(self):
        """lock the phone (APK with the force-lock device-admin). -> "locked" | "needs_admin" (user must tap the phone notification once)"""
        try: return "locked" if self._req("POST", "/lock").get("ok") else "failed"
        except SentinelLinkError as e:
            if e.status == 409 or e.code == "device_admin_off": return "needs_admin"
            raise
    def ringer(self):
        m = self._req("GET", "/ringer").get("mode"); return m if m in ("normal", "vibrate", "silent") else "unknown"
    def set_ringer(self, mode):
        if mode not in ("normal", "vibrate", "silent"): raise SentinelLinkError("bad_request", "bad ringer mode")
        return bool(self._req("POST", "/ringer", {"mode": mode}).get("ok"))
    def security(self):
        """read-only: {"adb_usb":bool,"adb_wifi":bool} - is debugging switched ON on the phone (it should never be)"""
        o = self._req("GET", "/security"); return {"adb_usb": o.get("adb_usb") is True, "adb_wifi": o.get("adb_wifi") is True}


def frames(resp, max_bytes=8_000_000):
    """Parse the multipart MJPEG stream -> yields (jpeg_bytes, {"rotation":int,"mirror":bool}). Ends when the stream ends."""
    while True:
        hdr = {}
        line = resp.readline()
        while line and not line.strip().startswith(b"--"):   # boundary
            line = resp.readline()
        if not line: return
        while True:
            h = resp.readline()
            if not h: return
            h = h.strip()
            if not h: break
            k, _, v = h.decode("latin-1").partition(":"); hdr[k.strip().lower()] = v.strip()
        try: n = int(hdr.get("content-length", "0"))
        except ValueError: return
        if n <= 0 or n > max_bytes: return
        data = resp.read(n)
        if len(data) != n: return
        yield data, {"rotation": int(hdr.get("x-rotation", "0") or 0) % 360, "mirror": hdr.get("x-mirror") == "1"}


def split_jpegs(buf):
    """bytes -> (list of complete JPEG frames, leftover). Used on ffmpeg's image2pipe MJPEG output."""
    out = []
    while True:
        a = buf.find(b"\xff\xd8")
        if a < 0: return out, b""
        b = buf.find(b"\xff\xd9", a + 2)
        if b < 0: return out, buf[a:]
        out.append(buf[a:b + 2]); buf = buf[b + 2:]
