import json, os, stat, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import sentinellink_client as ul
TOKEN = "t" * 64
SEEN = []

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, obj):
        b = json.dumps(obj).encode(); self.send_response(code); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def _handle(self, body):
        if self.headers.get("Authorization") != "Bearer " + TOKEN: return self._send(401, {"error": "unauthorized"})
        SEEN.append((self.command, self.path, body))
        if (self.command, self.path) == ("GET", "/status"): return self._send(200, {"call": "idle"})
        if (self.command, self.path) == ("POST", "/dial"):
            n = body.get("number", "")
            if not __import__("re").fullmatch(r"[0-9+*#]{1,32}", n): return self._send(400, {"error": "bad number"})
            if n == "999": return self._send(403, {"error": "CALL_PHONE not granted"})
            return self._send(200, {"ok": True})
        if (self.command, self.path) == ("GET", "/sims"): return self._send(200, {"sims": [{"index": 0, "label": "Alpha"}, {"index": 1}, {"bad": 1}], "default": 1})
        if (self.command, self.path) == ("POST", "/sim"):
            if body.get("index") not in (0, 1): return self._send(400, {"error": "bad sim"})
            return self._send(200, {"ok": True})
        if (self.command, self.path) == ("GET", "/caps"): return self._send(200, {"v": 2, "endpoints": ["status", "ringer"], "perms": {"dnd_access": False}})
        if (self.command, self.path) == ("GET", "/ringer"): return self._send(200, {"mode": "weird"})
        if (self.command, self.path) == ("POST", "/ringer"): return self._send(200, {"ok": True}) if body.get("mode") == "vibrate" else self._send(403, {"error": "do-not-disturb access not granted"})
        if (self.command, self.path) == ("POST", "/hangup"): return self._send(200, {"ok": False})
        if (self.command, self.path) == ("POST", "/answer"): return self._send(200, {"ok": True})
        self._send(404, {"error": "not found"})
    def do_GET(self): self._handle(None)
    def do_POST(self): self._handle(json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}"))

class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = HTTPServer(("127.0.0.1", 0), H); cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
    @classmethod
    def tearDownClass(cls): cls.srv.shutdown()
    def c(self, token=TOKEN): return ul.Client("127.0.0.1", self.port, token, timeout=2)
    def test_status_dial_sanitises(self):
        self.assertEqual(self.c().call_state(), "idle")
        SEEN.clear(); self.c().dial("+1 (000) 000-0000")
        self.assertEqual(SEEN[-1], ("POST", "/dial", {"number": "+10000000000"}))
    def test_empty_number_rejected_locally(self):
        n = len(SEEN)
        with self.assertRaises(ul.SentinelLinkError) as e: self.c().dial("abc")
        self.assertEqual(e.exception.code, "bad_request"); self.assertEqual(len(SEEN), n)
    def test_bad_token(self):
        with self.assertRaises(ul.SentinelLinkError) as e: self.c("x").status()
        self.assertEqual((e.exception.code, e.exception.status), ("unauthorized", 401))
    def test_permission_403(self):
        with self.assertRaises(ul.SentinelLinkError) as e: self.c().dial("999")
        self.assertEqual(e.exception.status, 403)
    def test_caps_ringer(self):
        c = self.c(); k = c.caps(); self.assertEqual(k["v"], 2); self.assertTrue(c.supports("ringer")); self.assertFalse(c.supports("dial"))
        self.assertEqual(c.ringer(), "unknown"); self.assertTrue(c.set_ringer("vibrate"))
        with self.assertRaises(ul.SentinelLinkError) as e: c.set_ringer("loud")
        self.assertEqual(e.exception.code, "bad_request")
        with self.assertRaises(ul.SentinelLinkError) as e: c.set_ringer("silent")
        self.assertEqual(e.exception.status, 403)
    def test_hangup_answer_flags(self):
        self.assertIs(self.c().hangup(), False); self.assertIs(self.c().answer(), True)
    def test_sims_and_set_sim(self):
        L, d = self.c().sims(); self.assertEqual(L, [{"index": 0, "label": "Alpha"}, {"index": 1, "label": "SIM 2"}]); self.assertEqual(d, 1)
        SEEN.clear(); self.assertTrue(self.c().set_sim(0)); self.assertEqual(SEEN[-1], ("POST", "/sim", {"index": 0}))
        n = len(SEEN)
        for bad in (-1, "1", True, None):
            with self.assertRaises(ul.SentinelLinkError): self.c().set_sim(bad)
        self.assertEqual(len(SEEN), n)
        with self.assertRaises(ul.SentinelLinkError) as e: self.c().set_sim(5)
        self.assertEqual(e.exception.status, 400)
    def test_dial_passes_sim(self):
        SEEN.clear(); self.c().dial("123", sim=1); self.assertEqual(SEEN[-1], ("POST", "/dial", {"number": "123", "sim": 1}))
        self.c().dial("123"); self.assertEqual(SEEN[-1], ("POST", "/dial", {"number": "123"}))
        self.c().dial("123", sim=True); self.assertNotIn("sim", SEEN[-1][2])
    def test_number_capped_at_32(self):
        self.assertEqual(len(ul.clean_number("1" * 50)), 32)
    def test_unknown_path_404(self):
        with self.assertRaises(ul.SentinelLinkError) as e: self.c()._req("GET", "/nope")
        self.assertEqual(e.exception.status, 404)
    def test_unreachable(self):
        with self.assertRaises(ul.SentinelLinkError) as e: ul.Client("127.0.0.1", 1, TOKEN, timeout=1).status()
        self.assertEqual(e.exception.code, "unreachable")
    def test_config_rules(self):
        d = tempfile.mkdtemp(); p = os.path.join(d, "c.json")
        self.assertIsNone(ul.load_config(p))
        json.dump({"host": "100.64.0.1", "token": TOKEN}, open(p, "w")); os.chmod(p, 0o644)
        self.assertIsNone(ul.load_config(p))            # group/world readable -> refused
        os.chmod(p, 0o600); c = ul.load_config(p); self.assertEqual(c["port"], 8765)
        open(p, "w").write("{bad"); self.assertIsNone(ul.load_config(p))

if __name__ == "__main__": unittest.main()
