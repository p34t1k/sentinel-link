import os, stat, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import uphone_core as core

class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.saved = core.FAVS_FILE; core.FAVS_FILE = self.d + "/sub/favourites.json"
    def tearDown(self): core.FAVS_FILE = self.saved
    def test_empty_and_corrupt(self):
        self.assertEqual(core.favs_load(), [])
        os.makedirs(self.d + "/sub"); open(core.FAVS_FILE, "w").write("[1, {}, null"); self.assertEqual(core.favs_load(), [])
        open(core.FAVS_FILE, "w").write('[1, {}, {"number": "55555"}]'); self.assertEqual(core.favs_load(), [{"name": "", "number": "55555"}])
    def test_toggle_on_off_and_mode(self):
        self.assertTrue(core.favs_toggle("Test One", "+91 11111 11111"))
        self.assertTrue(core.favs_has("0011111 11111"))          # same match key
        self.assertEqual(stat.S_IMODE(os.stat(core.FAVS_FILE).st_mode), 0o600)
        self.assertTrue(core.favs_toggle("Test Two", "22222-22222"))
        self.assertEqual([f["name"] for f in core.favs_load()], ["Test One", "Test Two"])
        self.assertFalse(core.favs_toggle("Test One", "1111111111")); self.assertFalse(core.favs_has("+911111111111"))
        self.assertEqual(len(core.favs_load()), 1)
    def test_junk_and_cap(self):
        self.assertFalse(core.favs_toggle("x", "abc")); self.assertEqual(core.favs_load(), [])
        for i in range(30): core.favs_toggle("n", "6%09d" % i)
        self.assertEqual(len(core.favs_load()), core.FAVS_MAX)
if __name__ == "__main__": unittest.main()
