"""The status line never keeps a stale 'Calling...': empty number is refused, a busy dial says so, and messages fade."""
import os, subprocess, sys, tempfile, textwrap, unittest
ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
CODE = textwrap.dedent('''
    import sys, importlib.machinery, importlib.util
    sys.argv = ["ultron-phone"]; sys.path.insert(0, sys.root)
    l = importlib.machinery.SourceFileLoader("up", sys.root + "/ultron-phone"); spec = importlib.util.spec_from_loader("up", l); m = importlib.util.module_from_spec(spec); l.exec_module(m)
    from PyQt6.QtWidgets import QApplication
    app = QApplication([]); w = m.Phone(); w.show(); app.processEvents()
    w.num.setText(""); w.do_call(); assert w.msg.text() == "Type a number first.", w.msg.text()
    w.num.setText("100"); w._busy = {"dial"}; w.do_call(); assert w.msg.text().startswith("Still dialing"), w.msg.text()
    w.say("Calling...", True); assert w._say_timer.isActive() and w._say_timer.interval() <= 8000
    w._say_timer.timeout.emit(); assert w.msg.text() == ""
    print("SAY-OK")
''')
class T(unittest.TestCase):
    def test_ui(self):
        try: import PyQt6  # noqa
        except ImportError: self.skipTest("PyQt6 missing")
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", ULTRON_PHONE_DRYRUN="1", HOME=tempfile.mkdtemp())
        r = subprocess.run([sys.executable, "-c", "import sys; sys.root = %r\n%s" % (ROOT, CODE)], env=env, capture_output=True, text=True, timeout=90)
        self.assertIn("SAY-OK", r.stdout, r.stderr[-600:])
if __name__ == "__main__": unittest.main()
