import json, os, socket, sys, tempfile, threading, time, unittest
os.environ["ULTRON_PHONE_DRYRUN"] = "1"
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, D)
import uphone_bus as B

class San(unittest.TestCase):
    def test_otp_and_numbers(self):
        c = B.sanitize("SmsReceived", {"thread": "7", "sender": "Bank +91 98765 43210", "preview": "Your OTP is 482913. Call 9876543210 now", "has_code": 1})
        self.assertEqual(c["thread"], 7); self.assertTrue(c["has_code"])
        blob = json.dumps(c); self.assertNotIn("482913", blob); self.assertNotIn("98765", blob); self.assertNotIn("9876543210", blob)
    def test_whitelist(self):
        c = B.sanitize("BatteryLow", {"pct": "12", "charging": 0, "token": "secret", "number": "123456"}); self.assertEqual(c, {"pct": 12, "charging": False})
        self.assertIsNone(B.sanitize("Evil", {})); self.assertEqual(B.sanitize("CallEnded", {"x": 1}), {})
    def test_unknown_caller_has_no_name(self):
        self.assertEqual(B.sanitize("CallRinging", {"known": False, "name": "+919876543210"}), {"known": False, "name": ""})
        self.assertEqual(B.sanitize("CallRinging", {"known": True, "name": "Mom"})["name"], "Mom")
    def test_button_allowlist(self):
        self.assertEqual(B.sanitize("PhoneButton", {"name": "ask"}), {"name": "ask"}); self.assertIsNone(B.sanitize("PhoneButton", {"name": "rm -rf"}))
    def test_bad_ints(self): self.assertEqual(B.sanitize("BatteryLow", {"pct": "x"})["pct"], 0)

class Sock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = tempfile.mkdtemp() + "/b.sock"; cls.bus = B.Bus(dbus=False); cls.bus.serve(cls.path)
    @classmethod
    def tearDownClass(cls): cls.bus.close()
    def test_mode_600(self): self.assertEqual(os.stat(self.path).st_mode & 0o777, 0o600)
    def test_recent_and_state(self):
        self.bus.emit("CallEnded"); self.bus.state = {"up": True}
        r = B.request({"cmd": "recent"}, self.path); self.assertTrue(any(e["event"] == "CallEnded" for e in r["events"]))
        self.assertEqual(B.request({"cmd": "state"}, self.path)["state"], {"up": True})
    def test_subscribe_receives(self):
        got = []
        def sub():
            for e in B.subscribe(self.path): got.append(e); break
        t = threading.Thread(target=sub, daemon=True); t.start(); time.sleep(0.3)
        self.bus.emit("BatteryLow", {"pct": 9, "charging": False}); t.join(3)
        self.assertEqual(got[0]["event"], "BatteryLow"); self.assertEqual(got[0]["data"]["pct"], 9)
    def test_run_safe_ok_gated_refused(self):
        self.assertTrue(B.request({"cmd": "run", "name": "ping"}, self.path)["ok"])
        r = B.request({"cmd": "run", "name": "dial", "args": {"number": "123"}}, self.path); self.assertFalse(r["ok"]); self.assertIn("approval", r["msg"])
        self.assertFalse(B.request({"cmd": "run", "name": "unlock"}, self.path)["ok"])
    def test_cannot_self_approve(self):
        r = B.request({"cmd": "run", "name": "text", "approved": True, "args": {"number": "1", "message": "x"}}, self.path); self.assertFalse(r["ok"])
        r = B.request({"cmd": "run", "name": "dial", "args": {"approved": True, "number": "1"}}, self.path); self.assertFalse(r["ok"])
    def test_phone_button(self):
        self.assertTrue(B.request({"cmd": "emit", "event": "PhoneButton", "data": {"name": "ask"}}, self.path)["ok"])
        self.assertFalse(B.request({"cmd": "emit", "event": "PhoneButton", "data": {"name": "x"}}, self.path)["ok"])
        self.assertFalse(B.request({"cmd": "emit", "event": "CallRinging", "data": {}}, self.path)["ok"])   # phone cannot forge other events
    def test_garbage(self):
        s = socket.socket(socket.AF_UNIX); s.connect(self.path); s.sendall(b"not json\n"); self.assertIn(b"bad json", s.recv(200)); s.close()
if __name__ == "__main__": unittest.main()
