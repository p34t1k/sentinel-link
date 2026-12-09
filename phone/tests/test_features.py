import os, sys, tempfile, unittest
os.environ["ULTRON_PHONE_DRYRUN"] = "1"
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, D)
t = tempfile.mkdtemp(); os.environ["UPHONE_KC_DIR"] = t
import uphone_core as C, uphone_devices as DV, uphone_commands as K, uphone_bus as B

class Tel(unittest.TestCase):
    def test_ok(self):
        self.assertEqual(C.parse_tel_url("tel:+91 98765-43210"), ("dial", "+919876543210")); self.assertEqual(C.parse_tel_url("sms:+1555?body=hi"), ("sms", "+1555"))
        self.assertEqual(C.parse_tel_url("tel:%2B14155550101"), ("dial", "+14155550101")); self.assertEqual(C.parse_tel_url("TEL:112"), ("dial", "112"))
    def test_bad(self):
        for u in ("tel:abc", "tel:1;rm", "javascript:alert(1)", "", None, "tel:" + "9" * 40, "tel:1 && ls"): self.assertIsNone(C.parse_tel_url(u), u)

class Rc(unittest.TestCase):
    def setUp(self):
        p = DV.rc_path(); os.makedirs(os.path.dirname(p), exist_ok=True)
        self.cmds = {"a-1": {"name": 'Quote "x"', "command": "/bin/echo \\ hi"}, "b-2": {"name": "Ünï", "command": "/usr/bin/true"}}
        open(p, "w").write("[General]\n" + DV.rc_encode(self.cmds) + "\nother=1\n")
    def test_roundtrip(self): self.assertEqual(DV.rc_load(), self.cmds); self.assertEqual(DV.rc_decode(DV.rc_encode(self.cmds) + "\n"), self.cmds)
    def test_add_remove_keeps_rest(self):
        ok, _ = DV.rc_add("Lock", "/bin/loginctl lock-session"); self.assertTrue(ok); c = DV.rc_load(); self.assertEqual(len(c), 3)
        self.assertIn("other=1", open(DV.rc_path()).read()); self.assertTrue(os.path.exists(DV.rc_path() + ".bak-sentinel"))
        cid = [k for k, v in c.items() if v["name"] == "Lock"][0]; self.assertTrue(DV.rc_remove(cid)[0]); self.assertEqual(DV.rc_load(), self.cmds)
    def test_validation(self):
        for n, c in (("", "x"), ("x", ""), ("x" * 61, "y"), ("a", "b\nc"), ("a", "z" * 401)): self.assertFalse(DV.rc_add(n, c)[0])
        self.assertFalse(DV.rc_remove("nope")[0])
    def test_gated(self):
        for n, a in (("lcmd_add", {"name": "a", "command": "b"}), ("lcmd_remove", {"id": "a-1"})): self.assertIn("approval", K.run(n, **a)[1])
        self.assertTrue(K.run("lcmd_list")[0])
    def test_not_over_socket(self):
        path = tempfile.mkdtemp() + "/s"; bus = B.Bus(dbus=False); bus.serve(path)
        try: self.assertFalse(B.request({"cmd": "run", "name": "lcmd_add", "args": {"name": "x", "command": "/bin/true"}}, path)["ok"]); self.assertEqual(len(DV.rc_load()), 2)
        finally: bus.close()

class Full(unittest.TestCase):
    def test_event(self): self.assertEqual(B.sanitize("BatteryFull", {"pct": 100, "charging": True}), {"pct": 100, "charging": True})
if __name__ == "__main__": unittest.main()
