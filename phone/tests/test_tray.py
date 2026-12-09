"""Toast rule (pure) + toast/tray behaviour through an offscreen window (skipped without PyQt6)."""
import os, subprocess, sys, tempfile, textwrap, unittest
ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
import uphone_core as core
CODE = textwrap.dedent('''
    import os, sys, time, importlib.machinery, importlib.util
    sys.argv = ["ultron-phone"]
    l = importlib.machinery.SourceFileLoader("up", sys.argv_src); spec = importlib.util.spec_from_loader("up", l); m = importlib.util.module_from_spec(spec); l.exec_module(m)
    from PyQt6.QtWidgets import QApplication
    app = QApplication([]); w = m.Phone(); w.show(); app.processEvents()
    now = int(time.time() * 1000)
    def msg(uid, **k): d = {"thread": 1, "addresses": ["+10000000000"], "uid": uid, "date": now, "type": 1, "body": "hello there", "read": 0, "attachments": []}; d.update(k); return d
    w.on_signal("conversationUpdated", msg(1)); assert w.toast is None            # window visible -> no toast
    w.hide(); w.on_signal("conversationUpdated", msg(1)); assert w.toast is None  # not new
    w.on_signal("conversationUpdated", msg(2)); assert w.toast is not None and w.toast.isVisible()
    t = w.toast; w.toast_reply(1); t.close(); assert w.isVisible() and w.stack.currentIndex() == 2
    w.hide(); w.on_signal("conversationUpdated", msg(3)); w.toast.findChildren(m.Btn)[1].click(); assert not w.toast.isVisible()
    # close-to-tray with a fake visible tray
    class FT:
        def isVisible(self): return True
        def hide(self): pass
    w.show(); w.tray = FT(); w.close(); assert not w.isVisible() and not w.quitting
    w.quit_app(); print("TRAY-OK")
    assert not m.hex_icon(64).isNull()
''')
class T(unittest.TestCase):
    def test_toast_rule(self):
        now = 1_000_000_000
        mk = lambda **k: dict({"uid": 5, "type": 1, "read": 0, "date": now, "body": "hi  there"}, **k)
        self.assertEqual(core.toast_for(set(), mk(), "Bob", now), ("Bob", "hi there"))
        self.assertIsNone(core.toast_for({5}, mk(), "Bob", now))
        self.assertIsNone(core.toast_for(set(), mk(type=2), "Bob", now))
        self.assertIsNone(core.toast_for(set(), mk(read=1), "Bob", now))
        self.assertIsNone(core.toast_for(set(), mk(date=now - 10 ** 6), "Bob", now))
        self.assertIsNone(core.toast_for(set(), None, "Bob", now))
        self.assertTrue(core.toast_for(set(), mk(body="x" * 300), "B", now)[1].endswith("…"))
    def test_ui(self):
        try: import PyQt6  # noqa
        except ImportError: self.skipTest("PyQt6 missing")
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, HOME=home, QT_QPA_PLATFORM="offscreen", ULTRON_PHONE_DRYRUN="1")
            r = subprocess.run([sys.executable, "-I", "-c", CODE.replace("sys.argv_src", repr(os.path.join(ROOT, "ultron-phone")))], env=env, capture_output=True, text=True, timeout=90, cwd=home)
            self.assertIn("TRAY-OK", r.stdout, r.stderr[-600:])
if __name__ == "__main__": unittest.main()
