import os, sys, tempfile, unittest
os.environ["ULTRON_PHONE_DRYRUN"] = "1"
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, D)
t = tempfile.mkdtemp(); os.environ["UPHONE_KC_CONFIG"] = t + "/config"
import uphone_devices as DV, uphone_commands as K

class T(unittest.TestCase):
    def setUp(self): open(os.environ["UPHONE_KC_CONFIG"], "w").write("[General]\ncustomDevices=100.1.1.1\nname=x\n")
    def test_add_remove(self):
        self.assertTrue(DV.ip_add("100.100.100.100")[0]); self.assertEqual(DV.ip_list(), ["100.1.1.1", "100.100.100.100"])
        self.assertTrue(DV.ip_add("100.100.100.100")[0]); self.assertEqual(len(DV.ip_list()), 2)
        self.assertTrue(DV.ip_remove("100.1.1.1")[0]); self.assertEqual(DV.ip_list(), ["100.100.100.100"])
        self.assertIn("name=x", open(os.environ["UPHONE_KC_CONFIG"]).read())
    def test_bad_hosts(self):
        for h in ("", "a b", "x;rm", "a,b", "http://x", "-bad", "a" * 300): self.assertFalse(DV.ip_add(h)[0], h)
    def test_no_config(self):
        os.remove(os.environ["UPHONE_KC_CONFIG"]); self.assertEqual(DV.ip_list(), []); self.assertTrue(DV.ip_add("host.example")[0]); self.assertEqual(DV.ip_list(), ["host.example"])
    def test_gated(self):
        for n, a in (("ip_add", {"host": "1.2.3.4"}), ("pair", {"device": "a" * 32}), ("unpair", {"device": "a" * 32}), ("plugin_set", {"device": "a" * 32, "plugin": "kdeconnect_ping", "on": True})): self.assertIn("approval", K.run(n, **a)[1])
    def test_bad_ids(self):
        self.assertFalse(K.run("pair", approved=True, device="../x")[0]); self.assertFalse(K.run("plugin_set", approved=True, device="a" * 32, plugin="evil", on=True)[0])
    def test_ok(self):
        self.assertTrue(K.run("pair", approved=True, device="a" * 32)[0]); self.assertTrue(K.run("plugin_set", approved=True, device="a" * 32, plugin="kdeconnect_ping", on=False)[0])
if __name__ == "__main__": unittest.main()
