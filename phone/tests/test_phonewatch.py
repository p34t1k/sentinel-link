"""Phone-state toasts: PhoneWatch rules (pure) + offscreen window wiring (skipped without PyQt6)."""
import os, subprocess, sys, textwrap, unittest
ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
import uphone_core as core
CODE = textwrap.dedent('''
    import sys, importlib.machinery, importlib.util
    sys.argv = ["ultron-phone"]
    l = importlib.machinery.SourceFileLoader("up", sys.argv_src); spec = importlib.util.spec_from_loader("up", l); m = importlib.util.module_from_spec(spec); l.exec_module(m)
    from PyQt6.QtWidgets import QApplication
    app = QApplication([]); w = m.Phone(); w.show(); app.processEvents()
    w.settings["low_battery"] = 20; w.settings["notifications"] = True; w.watch = m.core.PhoneWatch(); w.toast = None
    w.set_batt("12% battery"); assert w.toast is not None and w.toast.isVisible()
    assert len(w.toast.findChildren(m.Btn)) == 1          # DISMISS only, no REPLY
    w.toast.close(); w.toast = None
    w.set_batt("11% battery"); assert w.toast is None      # no repeat
    w.watch.link(True); w.set_call("ringing"); w.set_call("idle"); assert w.toast is not None   # missed call
    w.toast.close(); w.toast = None; w.settings["notifications"] = False
    w.set_call("ringing"); w.watch.last_missed = None; w.set_call("idle"); assert w.toast is None  # setting off
    print("WATCH-OK")
''')
class T(unittest.TestCase):
    def test_battery(self):
        w = core.PhoneWatch()
        self.assertEqual(w.battery(50, False, 20), [])
        self.assertEqual(w.battery(19, False, 20)[0][0], "lowbatt")
        self.assertEqual(w.battery(18, False, 20), [])           # no repeat
        self.assertEqual(w.battery(22, False, 20), [])           # not yet re-armed
        self.assertEqual(w.battery(30, False, 20), []); self.assertEqual(w.battery(10, False, 20)[0][0], "lowbatt")
        w2 = core.PhoneWatch(); self.assertEqual(w2.battery(5, True, 20), [])   # charging
        self.assertEqual(w2.battery(5, False, 0), [])             # off
        self.assertEqual(w2.battery(None, False, 20), [])
    def test_link(self):
        w = core.PhoneWatch()
        self.assertEqual(w.link(False), [])                       # first observation is silent
        self.assertEqual(w.link(True), [])
        self.assertEqual(w.link(False), [])                       # debounce: one down poll
        self.assertEqual(w.link(True), [])                        # blip never announced
        self.assertEqual(w.link(False), []); self.assertEqual(w.link(False)[0][0], "lost"); self.assertEqual(w.link(False), [])
        self.assertEqual(w.link(True)[0][0], "regained"); self.assertEqual(w.link(True), [])
    def test_missed(self):
        w = core.PhoneWatch()
        self.assertEqual(w.call("idle", 0), []); self.assertEqual(w.call(None, 1), [])
        self.assertEqual(w.call("ringing", 2), []); self.assertEqual(w.call("idle", 5)[0][0], "missed")
        self.assertEqual(w.call("ringing", 6), []); self.assertEqual(w.call("idle", 8), [])     # rate limited
        self.assertEqual(w.call("ringing", 100), []); self.assertEqual(w.call("offhook", 102), []); self.assertEqual(w.call("idle", 160), [])  # answered
        self.assertEqual(w.call("ringing", 200), []); self.assertEqual(w.call("idle", 205)[0][0], "missed")   # offhook flag reset
    def test_no_private_text(self):
        for k, t in core.PhoneWatch().battery(3, False, 20) + [("missed", "Missed call")]: self.assertFalse(any(c.isdigit() for c in t.replace("3%", "")))
    def test_ui(self):
        try: import PyQt6  # noqa
        except ImportError: self.skipTest("PyQt6 missing")
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", ULTRON_PHONE_DRYRUN="1", HOME=__import__("tempfile").mkdtemp())
        r = subprocess.run([sys.executable, "-c", "import sys; sys.argv_src = %r\n%s" % (os.path.join(ROOT, "ultron-phone"), CODE.replace("sys.argv = [\"ultron-phone\"]", "sys.argv = [\"ultron-phone\"]; sys.path.insert(0, %r)" % ROOT))], capture_output=True, text=True, env=env, timeout=90)
        self.assertIn("WATCH-OK", r.stdout, r.stdout[-300:] + r.stderr[-600:])
if __name__ == "__main__": unittest.main()
