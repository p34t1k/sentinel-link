import os, subprocess, sys, unittest
ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
import uphone_core as core
CODE = r'''
import sys, tempfile, importlib.machinery, importlib.util
sys.path.insert(0, %r)
from PyQt6.QtWidgets import QApplication
l = importlib.machinery.SourceFileLoader("up", %r); sp = importlib.util.spec_from_loader("up", l); m = importlib.util.module_from_spec(sp); l.exec_module(m)
d = tempfile.mkdtemp(); m.core.FAVS_FILE = d + "/f.json"; m.core.RECENTS_FILE = d + "/r.json"
app = QApplication([]); w = m.Phone()
cb = app.clipboard(); cb.setText("+91 11111 22222"); w.check_clip()
assert not w.clipchip.isHidden() and "911111122222" in w.clipchip.text(), w.clipchip.text()
w.use_clip(); assert w.num.text() == "+911111122222"; assert w.clipchip.isHidden()       # loaded, not dialled
cb.setText("hello world"); w.num.clear(); w.check_clip(); assert w.clipchip.isHidden()
m.core.recents_add("5551234567", 1); w.show_recents(); w.match.setCurrentRow(0)
w.copy_sel(); assert cb.text() == "5551234567"
w.fav_sel(); assert m.core.favs_has("5551234567")
# drafts + quick replies
w.convs = {"a": {"addresses": ["1"], "msgs": {}}, "b": {"addresses": ["2"], "msgs": {}}}
class It:
    def __init__(s, v): s.v = v
    def data(s, r): return s.v
w.open_thread(It("a")); w.box.setText("draft for a"); w.open_thread(It("b")); assert w.box.text() == ""
w.box.setText("draft b"); w.open_thread(It("a")); assert w.box.text() == "draft for a"; w.open_thread(It("b")); assert w.box.text() == "draft b"
n = len(w.settings["quick_replies"]); w.box.setText("See you soon"); w.qr_save(); assert w.settings["quick_replies"][-1] == "See you soon" and len(w.settings["quick_replies"]) == n + 1
w.qr_del("See you soon"); assert len(w.settings["quick_replies"]) == n
print("OK")
'''
class T(unittest.TestCase):
    def test_clipboard_number(self):
        f = core.clipboard_number
        self.assertEqual(f(" +91 98765-43210 "), "+919876543210"); self.assertEqual(f("(555) 123-4567"), "5551234567")
        for bad in ("hello", "12345", "call 5551234567", "1234567890123456", "", None, "5551234567 and more text here"): self.assertIsNone(f(bad))
    def test_quick_add_and_clean(self):
        r = core.quick_add(["a", "b"], "a"); self.assertEqual(r, ["b", "a"]); self.assertEqual(core.quick_add(r, "  "), r)
        self.assertEqual(len(core.quick_add([str(i) for i in range(20)], "z")), core.QUICK_MAX)
        self.assertEqual(core.settings_clean({"quick_replies": ["x", 5, ""]})["quick_replies"], ["x"])
        self.assertEqual(core.settings_clean({})["quick_replies"], core.DEFAULT_QUICK)
    def test_ui(self):
        try: import PyQt6  # noqa
        except ImportError: self.skipTest("no PyQt6")
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", ULTRON_PHONE_DRYRUN="1")
        r = subprocess.run([sys.executable, "-c", CODE % (os.path.abspath(ROOT), os.path.abspath(os.path.join(ROOT, "ultron-phone")))], env=env, capture_output=True, text=True, timeout=90)
        self.assertIn("OK", r.stdout, r.stderr[-800:])
if __name__ == "__main__": unittest.main()
