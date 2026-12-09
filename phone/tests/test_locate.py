import os, sys, json, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import uphone_locate as L

class Fake:
    def __init__(s, pts): s.pts = pts
    def trail(s, since=0): return [p for p in s.pts if p["t"] > since]

class T(unittest.TestCase):
    def test_age(self):
        self.assertEqual(L.age_text(-1), "no fix yet"); self.assertEqual(L.age_text(5), "5s ago"); self.assertEqual(L.age_text(600), "10m ago")
    def test_map(self): self.assertIn("mlat=17.000000", L.map_url(17, 74))
    def test_trail_sync_is_incremental_and_private(self):
        with tempfile.TemporaryDirectory() as d:
            L.TRAIL_FILE = os.path.join(d, "t.jsonl"); c = Fake([{"t": 1, "lat": 1, "lon": 2}, {"t": 2, "lat": 1, "lon": 2}])
            self.assertEqual(L.sync_trail(c), 2); self.assertEqual(L.sync_trail(c), 0); c.pts.append({"t": 3, "lat": 1, "lon": 2}); self.assertEqual(L.sync_trail(c), 1)
            self.assertEqual(oct(os.stat(L.TRAIL_FILE).st_mode & 0o777), "0o600")
if __name__ == "__main__": unittest.main()
