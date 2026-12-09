"""Call buttons after the window has painted (offscreen, phone mocked). Regression: 2026-12-04 the cached window
background was stored as self._bg, overwriting the _bg() helper, so REJECT/ANSWER crashed the app (core dump)."""
import os, subprocess, sys, textwrap, unittest
ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
CODE = textwrap.dedent('''
    import sys, time, importlib.machinery, importlib.util
    sys.argv = ["ultron-phone"]
    l = importlib.machinery.SourceFileLoader("up", sys.argv_src); spec = importlib.util.spec_from_loader("up", l); m = importlib.util.module_from_spec(spec); l.exec_module(m)
    from PyQt6.QtWidgets import QApplication
    app = QApplication([]); w = m.Phone(); w.show()
    def pump(s=1.0):
        t = time.time()
        while time.time() - t < s: app.processEvents(); time.sleep(0.02)
    w.repaint(); pump()
    assert callable(w._bg), "the _bg() helper was overwritten by an attribute"
    calls = []
    class FakeClient:
        def hangup(self): calls.append("hangup")
        def answer(self): calls.append("answer")
    w._client = lambda: FakeClient()
    w.reject_call(); pump(); w.repaint(); pump(0.3)
    w.answer_phone(); pump(); w.repaint(); pump(0.3)
    assert callable(w._bg)
    assert calls == ["hangup", "answer"], calls
    print("CALLBTN-OK")
''')
class T(unittest.TestCase):
    def test_call_buttons(self):
        env = dict(os.environ, ULTRON_PHONE_DRYRUN="1", QT_QPA_PLATFORM="offscreen", PYTHONPATH=ROOT)
        r = subprocess.run([sys.executable, "-c", "import sys; sys.argv_src=%r\n" % (ROOT + "/ultron-phone") + CODE], capture_output=True, text=True, env=env, cwd=ROOT, timeout=90)
        self.assertIn("CALLBTN-OK", r.stdout, r.stdout[-1500:] + r.stderr[-3000:])
if __name__ == "__main__": unittest.main()
