"""Command palette: fuzzy core + offscreen UI (texts and calls must go through a confirm dialog). Synthetic data only."""
import os, subprocess, sys, tempfile, textwrap, unittest
ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
import uphone_core as core

class FakeBook:
    contacts = [{"name": "Alice Test", "numbers": ["+911111111111"]}, {"name": "Bob Sample", "numbers": ["+912222222222"]}, {"name": "Alina Demo", "numbers": ["+913333333333"]}]
    def name(self, n): return next((c["name"] for c in self.contacts if n in c["numbers"]), None)

CODE = textwrap.dedent('''
    import sys, importlib.machinery, importlib.util
    sys.argv = ["ultron-phone"]
    l = importlib.machinery.SourceFileLoader("up", sys.argv_src); spec = importlib.util.spec_from_loader("up", l); m = importlib.util.module_from_spec(spec); l.exec_module(m)
    from PyQt6.QtWidgets import QApplication, QMessageBox
    from PyQt6.QtTest import QTest
    from PyQt6.QtCore import Qt
    app = QApplication([]); w = m.Phone(); w.show(); app.processEvents()
    w.book.set([{"name": "Alice Test", "numbers": ["+911111111111"]}])
    sent = []; m.core.send_new = lambda n, t: (sent.append((n, t)), (0, ""))[1]
    ans = [QMessageBox.StandardButton.No]; m.QMessageBox.question = staticmethod(lambda *a, **k: ans[0])
    QTest.keyClick(w, Qt.Key.Key_K, Qt.KeyboardModifier.ControlModifier); assert w.palette.isVisible()
    w.palette.q.setText("text alice hello there"); assert w.palette.res[0]["kind"] == "text"
    QTest.keyClick(w.palette.q, Qt.Key.Key_Return); assert sent == [], "must not send when declined"
    ans[0] = QMessageBox.StandardButton.Yes; w.run_palette({"kind": "text", "arg": ("+911111111111", "hello there")}); assert sent == [("+911111111111", "hello there")]
    w.palette = m.Palette(w); w.palette.q.setText("open files"); w.palette.run(); assert w.stack.currentIndex() == 4
    said = []; w.say = lambda msg, ok=True: said.append((msg, ok))
    w.run_palette({"kind": "action", "arg": "laptop_lock"}); assert said and said[-1][1] is True, said
    print("PALETTE-OK")
''')

class T(unittest.TestCase):
    def test_fuzzy(self):
        self.assertGreater(core.fuzzy_score("ali", "Alice Test"), core.fuzzy_score("ae", "Alice Test")); self.assertEqual(core.fuzzy_score("zzz", "Alice"), 0)
    def test_results(self):
        b = FakeBook()
        r = core.palette_results("call bob", b); self.assertEqual((r[0]["kind"], r[0]["arg"]), ("call", "+912222222222"))
        r = core.palette_results("call ali", b); self.assertTrue(all(x["kind"] == "contact" for x in r)); self.assertEqual(len(r), 2)
        r = core.palette_results("text bob see you at 5", b); self.assertEqual(r[0]["kind"], "text"); self.assertEqual(r[0]["arg"], ("+912222222222", "see you at 5"))
        self.assertEqual(core.palette_results("text nobody hi", b), [])
        self.assertEqual(core.palette_results("find", b)[0]["arg"], "find"); self.assertTrue(core.palette_results("", b))
        self.assertEqual(core.palette_results("lock", b)[0]["arg"], "laptop_lock")
        self.assertEqual(core.palette_results("screenshot", b)[0]["arg"], "laptop_screenshot")
    def test_ui(self):
        try: import PyQt6  # noqa
        except ImportError: self.skipTest("PyQt6 missing")
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, HOME=home, QT_QPA_PLATFORM="offscreen", ULTRON_PHONE_DRYRUN="1")
            r = subprocess.run([sys.executable, "-I", "-c", CODE.replace("sys.argv_src", repr(os.path.join(ROOT, "ultron-phone")))], env=env, capture_output=True, text=True, timeout=90, cwd=home)
            self.assertIn("PALETTE-OK", r.stdout, r.stderr[-600:])
if __name__ == "__main__": unittest.main()
