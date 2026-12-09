import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["ULTRON_PHONE_DRYRUN"] = "0"
import importlib

class T(unittest.TestCase):
    def setUp(self):
        os.environ["ULTRON_PHONE_DRYRUN"] = "0"; self.d = tempfile.mkdtemp(); os.environ["UPHONE_ACTIVE_FILE"] = os.path.join(self.d, "active")
        import uphone_core, sentinellink_client
        importlib.reload(uphone_core); importlib.reload(sentinellink_client); self.C, self.U = uphone_core, sentinellink_client
    def test_default_is_primary(self):
        self.assertEqual(self.C.DEV, self.C.PRIMARY_DEV); self.assertTrue(self.C.is_primary())
    def test_switch_persists_and_updates_paths(self):
        other = "0123456789abcdef0123456789abcdef"; self.C.set_device(other)
        self.assertEqual(self.C.OBJ, "/modules/kdeconnect/devices/" + other); self.assertIn(other, self.C.VCARDS); self.assertFalse(self.C.is_primary())
        importlib.reload(self.C); self.assertEqual(self.C.DEV, other)
    def test_bad_id_rejected(self):
        with self.assertRaises(ValueError): self.C.set_device("../../etc")
    def test_link_features_follow_active_device(self):
        cfg = os.path.join(self.d, "c.json"); open(cfg, "w").write('{"host":"1.2.3.4","token":"t"}'); os.chmod(cfg, 0o600)
        self.assertIsNotNone(self.U.load_config(cfg))           # explicit path: not gated (tests, tools)
        self.C.set_device("0123456789abcdef0123456789abcdef")
        self.U.CONF_PATH = cfg; self.assertIsNone(self.U.load_config())    # another device active -> SentinelLink features off
    def tearDown(self):
        os.environ["ULTRON_PHONE_DRYRUN"] = "1"; os.environ.pop("UPHONE_ACTIVE_FILE", None); importlib.reload(self.C); importlib.reload(self.U)
if __name__ == "__main__": unittest.main()
