import os, stat, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import uphone_core as core

class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.saved = core.RECENTS_FILE; core.RECENTS_FILE = self.d + "/recents.json"
    def tearDown(self): core.RECENTS_FILE = self.saved
    def test_empty_and_corrupt(self):
        self.assertEqual(core.recents_load(), [])
        open(core.RECENTS_FILE, "w").write("{not json"); self.assertEqual(core.recents_load(), [])
    def test_add_order_dedupe_mode(self):
        core.recents_add("+91 11111 11111", 1); core.recents_add("22222-22222", 2); r = core.recents_add("0011111 11111", 3)
        self.assertEqual([x["number"] for x in r][0], "0011111" + "11111")
        self.assertEqual(len(core.recents_load()), 2)    # first and third share a match key
        self.assertEqual(stat.S_IMODE(os.stat(core.RECENTS_FILE).st_mode), 0o600)
    def test_cap_and_junk(self):
        for i in range(60): core.recents_add("5%09d" % i, i)
        self.assertEqual(len(core.recents_load()), core.RECENTS_MAX)
        n = len(core.recents_load()); core.recents_add("abc"); self.assertEqual(len(core.recents_load()), n)
if __name__ == "__main__": unittest.main()
