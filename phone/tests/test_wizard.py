"""The setup wizard opens, lists the (dry-run) phones and moves to the link step, in a real offscreen Qt window (subprocess keeps Qt isolated)."""
import os, subprocess, sys, tempfile, textwrap, unittest
ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
CODE = textwrap.dedent('''
    import sys, importlib.machinery, importlib.util
    sys.argv = ["ultron-phone"]; sys.path.insert(0, sys.root)
    l = importlib.machinery.SourceFileLoader("up", sys.root + "/ultron-phone"); spec = importlib.util.spec_from_loader("up", l); m = importlib.util.module_from_spec(spec); l.exec_module(m)
    from PyQt6.QtWidgets import QApplication
    app = QApplication([]); w = m.Phone(); w.show(); app.processEvents()
    w.go(8); w.secure_page.open_wizard(); wz = w.secure_page.wiz
    wz._got_phones([{"id": "a" * 32, "name": "Test phone", "host": "100.64.0.9", "paired": True, "reachable": True}]); app.processEvents()
    assert wz.lst.count() == 1 and wz.b_next.isEnabled() and not wz.b_pair.isEnabled()
    wz.to_link(); assert wz.stk.currentIndex() == 1 and wz.host.text() == "100.64.0.9"
    wz._got_phones([{"id": "b" * 32, "name": "New", "host": "", "paired": False, "reachable": True}]); assert wz.b_pair.isEnabled() and not wz.b_next.isEnabled()
    print("WIZARD-OK")
''')
class T(unittest.TestCase):
    def test_ui(self):
        try: import PyQt6  # noqa
        except ImportError: self.skipTest("PyQt6 missing")
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", ULTRON_PHONE_DRYRUN="1", HOME=tempfile.mkdtemp())
        r = subprocess.run([sys.executable, "-c", "import sys; sys.root = %r\n%s" % (ROOT, CODE)], env=env, capture_output=True, text=True, timeout=90)
        self.assertIn("WIZARD-OK", r.stdout, r.stderr[-600:])
if __name__ == "__main__": unittest.main()
