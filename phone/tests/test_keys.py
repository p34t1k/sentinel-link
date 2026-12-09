"""Keyboard shortcuts, driven through a real offscreen Qt window (skipped if PyQt6 is missing). Runs in a subprocess so Qt state stays isolated."""
import os, subprocess, sys, tempfile, textwrap, unittest
ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
CODE = textwrap.dedent('''
    import os, sys, importlib.machinery, importlib.util
    sys.argv = ["ultron-phone"]
    l = importlib.machinery.SourceFileLoader("up", sys.argv_src); spec = importlib.util.spec_from_loader("up", l); m = importlib.util.module_from_spec(spec); l.exec_module(m)
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtTest import QTest
    from PyQt6.QtCore import Qt
    app = QApplication([]); w = m.Phone(); w.show(); app.processEvents()
    for i in range(4):
        QTest.keyClick(w, getattr(Qt.Key, "Key_%d" % (i + 1)), Qt.KeyboardModifier.ControlModifier); assert w.stack.currentIndex() == i
    w.go(0); w.num.setText("123"); QTest.keyClick(w, Qt.Key.Key_Escape); assert w.num.text() == ""
    w.num.setText("12"); w.num.setFocus(); QTest.keyClick(w.num, Qt.Key.Key_Slash); assert w.num.text() == "12/"
    w.num.clearFocus(); w.go(2); w.setFocus(); QTest.keyClick(w, Qt.Key.Key_Slash); assert w.tsearch.hasFocus()
    sent = []; w.cur = 1; w.send = lambda: sent.append(1); w.setFocus(); QTest.keyClick(w, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier); assert sent == [1]
    print("KEYS-OK")
''')

class T(unittest.TestCase):
    def test_shortcuts(self):
        try: import PyQt6  # noqa
        except ImportError: self.skipTest("PyQt6 missing")
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, HOME=home, QT_QPA_PLATFORM="offscreen", ULTRON_PHONE_DRYRUN="1")
            code = CODE.replace("sys.argv_src", repr(os.path.join(ROOT, "ultron-phone")))
            r = subprocess.run([sys.executable, "-I", "-c", code], env=env, capture_output=True, text=True, timeout=90, cwd=home)
            self.assertIn("KEYS-OK", r.stdout, r.stderr[-500:])
if __name__ == "__main__": unittest.main()
