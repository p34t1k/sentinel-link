"""SentinelLink client: panel policy, call log and SMS endpoints against a fake phone (no phone, no ADB)."""
import http.server, json, os, sys, threading, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["ULTRON_PHONE_DRYRUN"] = ""
import sentinellink_client as U

TOKEN = "tok"; SENT = []
class H(http.server.BaseHTTPRequestHandler):
    sms_on = True
    def log_message(self, *a): pass
    def _j(self, c, o):
        b = json.dumps(o).encode(); self.send_response(c); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.headers.get("Authorization") != "Bearer " + TOKEN: return self._j(401, {"error": "unauthorized"})
        if self.path == "/policy": return self._j(200, {"master": True, "features": {"dial": True, "sms": H.sms_on}})
        if self.path.startswith("/calls"): return self._j(200, {"calls": [{"number": "+911234567890", "name": "Mom", "type": 3, "date": 1, "duration": 0}, "junk"]})
        self._j(404, {"error": "nf"})
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        if self.path == "/sms":
            if not H.sms_on: return self._j(403, {"error": "disabled_on_phone", "feature": "sms"})
            SENT.append(body); return self._j(200, {"ok": True})
        self._j(404, {"error": "nf"})

class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.cl = U.Client("127.0.0.1", cls.srv.server_address[1], TOKEN)
    @classmethod
    def tearDownClass(cls): cls.srv.shutdown()
    def test_policy(self):
        p = self.cl.policy(); self.assertTrue(p["master"]); self.assertTrue(p["features"]["dial"])
    def test_calls_filters_junk_and_clamps(self):
        c = self.cl.calls(5000); self.assertEqual(len(c), 1); self.assertEqual(c[0]["name"], "Mom")
    def test_sms_ok_and_validation(self):
        H.sms_on = True; SENT.clear()
        self.assertTrue(self.cl.sms("+91 12345-67890", "hello")); self.assertEqual(SENT[0]["number"], "+911234567890")
        for n, t in (("", "x"), ("abc", "x"), ("+911234567890", ""), ("+911234567890", "x" * 601)):
            with self.assertRaises(U.SentinelLinkError): self.cl.sms(n, t)
    def test_sms_switched_off_on_phone(self):
        H.sms_on = False
        try:
            with self.assertRaises(U.SentinelLinkError) as e: self.cl.sms("+911234567890", "hi")
            self.assertEqual(e.exception.code, "disabled_on_phone")
        finally: H.sms_on = True
if __name__ == "__main__": unittest.main()
