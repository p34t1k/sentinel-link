import os, sys, tempfile, stat, unittest
os.environ["ULTRON_PHONE_DRYRUN"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import uphone_core as c
N = {"app": "Maps", "title": "Parking at level 3", "text": "Bay 42"}
class T(unittest.TestCase):
    def setUp(self): self.p = tempfile.mktemp()
    def test_roundtrip_and_mode(self):
        self.assertEqual(c.pins_load(self.p), []); self.assertFalse(c.pin_has(N, self.p))
        self.assertEqual(c.pin_add(N, self.p), (True, "")); self.assertTrue(c.pin_has(N, self.p)); self.assertEqual(stat.S_IMODE(os.stat(self.p).st_mode), 0o600)
        c.pin_add(dict(N, text="Bay 43"), self.p); ps = c.pins_load(self.p); self.assertEqual(len(ps), 1); self.assertEqual(ps[0]["text"], "Bay 43")
        c.pin_remove(N, self.p); self.assertEqual(c.pins_load(self.p), [])
    def test_otp_refused(self):
        self.assertEqual(c.pin_add({"app": "SMS", "title": "Bank", "text": "Your OTP is 482913"}, self.p), (False, "otp")); self.assertEqual(c.pins_load(self.p), [])
    def test_cap_and_garbage(self):
        for i in range(30): c.pin_add({"app": "a", "title": f"t{i}", "text": "x"}, self.p)
        self.assertEqual(len(c.pins_load(self.p)), c.PINS_MAX); open(self.p, "w").write("{bad"); self.assertEqual(c.pins_load(self.p), [])
if __name__ == "__main__": unittest.main()
