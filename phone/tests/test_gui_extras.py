"""APPS and PHOTOS pages, offscreen, with fake phone data (nothing touches a phone)."""
import os, subprocess, sys, textwrap, unittest
ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
CODE = textwrap.dedent('''
    import os, sys, time, tempfile, importlib.machinery, importlib.util
    sys.argv = ["ultron-phone"]
    l = importlib.machinery.SourceFileLoader("up", sys.argv_src); spec = importlib.util.spec_from_loader("up", l); m = importlib.util.module_from_spec(spec); l.exec_module(m)
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtGui import QImage, QColor
    app = QApplication([]); w = m.Phone(); w.show(); app.processEvents()
    def pump(s=1.5):
        t = time.time()
        while time.time() - t < s: app.processEvents(); time.sleep(0.02)
    d = tempfile.mkdtemp(); ps = []
    for i in range(3):
        img = QImage(400, 300, QImage.Format.Format_RGB32); img.fill(QColor(20 * i, 100, 200)); p = f"{d}/IMG_{i}.jpg"; assert img.save(p); ps.append({"path": p, "name": f"IMG_{i}.jpg", "mtime": 1.0})
    m.XT.photos = lambda: (True, ps)
    m.XT.read_head = lambda path, n=0, timeout=0: open(path, "rb").read(); m.XT.exif_thumbnail = lambda b: b      # fixtures have no EXIF thumbnail: use the file itself
    w.go(9); pump(); assert w.ph_list.count() == 3, w.ph_list.count()
    assert all(not w.ph_list.item(i).icon().isNull() for i in range(3)), "thumbnails missing"
    w.ph_list.setCurrentRow(0); saved = []; m.XT.photo_save = lambda p, dest=None: (saved.append(p) or (True, "saved")); w.photo_save(); assert saved == [ps[0]["path"]]
    m.XT.photos = lambda: (False, "Phone is offline or its file-sharing plugin is off."); w.photos_load(); pump(); assert "offline" in w.ph_state.text() and w.ph_list.count() == 0
    urls = []; m.XT.open_url = lambda u: (urls.append(u) or (True, "ok")); QApplication.clipboard().setText("https://example.com/x"); w.open_on_phone(); assert urls == ["https://example.com/x"]
    QApplication.clipboard().setText("not a link"); w.open_on_phone(); assert len(urls) == 1 or urls[-1] == "not a link"
    print("EXTRAS-OK")
''')
class T(unittest.TestCase):
    def test_pages(self):
        env = dict(os.environ, ULTRON_PHONE_DRYRUN="1", QT_QPA_PLATFORM="offscreen", PYTHONPATH=ROOT)
        r = subprocess.run([sys.executable, "-c", "import sys; sys.argv_src=%r\n" % (ROOT + "/ultron-phone") + CODE], capture_output=True, text=True, env=env, cwd=ROOT, timeout=90)
        self.assertIn("EXTRAS-OK", r.stdout, r.stdout[-400:] + r.stderr[-900:])
if __name__ == "__main__": unittest.main()
