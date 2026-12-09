import os, sys, tempfile, time, unittest
os.environ["ULTRON_PHONE_DRYRUN"] = "1"
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, D)
import uphone_extras as X, uphone_commands as K, uphone_bus as B

class Photos(unittest.TestCase):
    def setUp(self):
        self.r = tempfile.mkdtemp(); self.cam = os.path.join(self.r, "storage", "emulated", "DCIM", "Camera"); os.makedirs(self.cam)
        for i, n in enumerate(("a.jpg", "b.PNG", "c.mp4", ".hidden.jpg", "d.txt")): open(os.path.join(self.cam, n), "w").write("x"); os.utime(os.path.join(self.cam, n), (time.time() - i * 100,) * 2)
        os.symlink("/etc/passwd", os.path.join(self.cam, "evil.jpg"))
    def test_find_and_list(self):
        self.assertEqual(X.find_dcim(self.r), self.cam); l = X.list_photos(self.cam); self.assertEqual([p["name"] for p in l], ["a.jpg", "b.PNG"])
    def test_limit(self): self.assertEqual(len(X.list_photos(self.cam, 1)), 1)
    def test_missing(self): self.assertEqual(X.list_photos("/nonexistent"), []); self.assertIsNone(X.find_dcim(tempfile.mkdtemp()))
    def test_save_never_overwrites(self):
        d = tempfile.mkdtemp(); p = os.path.join(self.cam, "a.jpg"); self.assertTrue(X.photo_save(p, d)[0]); self.assertTrue(X.photo_save(p, d)[0]); self.assertEqual(sorted(os.listdir(d)), ["a-1.jpg", "a.jpg"])
    def test_save_rejects(self):
        for p in ("/etc/passwd", os.path.join(self.cam, "d.txt"), "", None): self.assertFalse(X.photo_save(p, tempfile.mkdtemp())[0])

class Url(unittest.TestCase):
    def test_ok(self): self.assertTrue(K.run("open_url", url="https://example.com/a?b=1")[0])
    def test_bad(self):
        for u in ("", "javascript:alert(1)", "file:///etc/passwd", "http://a b", "https://x\nhttps://y", "ftp://x.y", "https://" + "a" * 3000, "tel:123"): self.assertFalse(K.run("open_url", url=u)[0], u)

class Bus(unittest.TestCase):
    def test_not_over_socket(self):
        p = tempfile.mkdtemp() + "/s"; b = B.Bus(dbus=False); b.serve(p)
        try:
            for n, a in (("unlock", {}), ("cmd_run", {"id": "x"})): self.assertFalse(B.request({"cmd": "run", "name": n, "args": a}, p)["ok"])
        finally: b.close()
if __name__ == "__main__": unittest.main()
