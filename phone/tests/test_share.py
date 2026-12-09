"""Share-to-phone: core helpers (DRYRUN) and a real offscreen drop onto the window."""
import io, os, subprocess, sys, tempfile, textwrap, unittest, contextlib
ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
os.environ["ULTRON_PHONE_DRYRUN"] = "1"
import uphone_core as core
core.DRYRUN = True

CODE = textwrap.dedent('''
    import os, sys, importlib.machinery, importlib.util
    sys.argv = ["ultron-phone"]
    l = importlib.machinery.SourceFileLoader("up", sys.argv_src); spec = importlib.util.spec_from_loader("up", l); m = importlib.util.module_from_spec(spec); l.exec_module(m)
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtCore import QMimeData, QUrl, QPointF, Qt
    from PyQt6.QtGui import QDropEvent
    app = QApplication([]); w = m.Phone(); w.show(); app.processEvents()
    got = []; m.core.share_files = lambda ps: (got.append(list(ps)) or (True, "ok", len(ps)))
    md = QMimeData(); md.setUrls([QUrl.fromLocalFile(sys.argv_file)])
    ev = QDropEvent(QPointF(50, 50), Qt.DropAction.CopyAction, md, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    w.dropEvent(ev); assert got == [[sys.argv_file]], got
    assert w.acceptDrops()
    sent = []; m.core.share_text = lambda t: (sent.append(t) or (True, "ok")); QApplication.clipboard().setText("hello"); w.send_clip(); assert sent == ["hello"], sent
    print("SHARE-OK")
''')

class T(unittest.TestCase):
    def test_paths(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "a.txt"); open(f, "w").write("x")
            self.assertEqual(core.share_paths([f, f, d, d + "/nope"]), [os.path.realpath(f)])
            self.assertEqual(len(core.share_paths([f] * 3)), 1)
    def test_files_dryrun(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "a b.txt"); open(f, "w").write("x")
            b = io.StringIO()
            with contextlib.redirect_stdout(b): ok, m, n = core.share_files([f])
            self.assertTrue(ok); self.assertEqual(n, 1); self.assertNotIn("a b", b.getvalue())
            self.assertFalse(core.share_files([d])[0])
    def test_text(self):
        self.assertFalse(core.share_text("  ")[0]); self.assertTrue(core.share_text("hi")[0]); self.assertFalse(core.share_text("x" * 100001)[0])
    def test_uri_encoding(self):
        # the exact busctl argv for a name with spaces/unicode
        calls = []; old = core.sh; core.DRYRUN = False; core.sh = lambda a, t=8: (calls.append(a) or (0, ""))
        try:
            with tempfile.TemporaryDirectory() as d:
                f = os.path.join(d, "a b é.txt"); open(f, "w").write("x"); ok, m, n = core.share_files([f])
        finally: core.sh = old; core.DRYRUN = True
        a = calls[0]; self.assertEqual(a[a.index("shareUrls") + 1:a.index("shareUrls") + 3], ["as", "1"]); self.assertTrue(a[-1].startswith("file:///") and "%20" in a[-1])
    def test_ui_drop(self):
        try: import PyQt6  # noqa
        except ImportError: self.skipTest("PyQt6 missing")
        with tempfile.TemporaryDirectory() as home:
            f = os.path.join(home, "x.txt"); open(f, "w").write("x")
            env = dict(os.environ, HOME=home, QT_QPA_PLATFORM="offscreen", ULTRON_PHONE_DRYRUN="1")
            code = CODE.replace("sys.argv_src", repr(os.path.join(ROOT, "ultron-phone"))).replace("sys.argv_file", repr(f))
            r = subprocess.run([sys.executable, "-I", "-c", code], env=env, capture_output=True, text=True, timeout=90, cwd=home)
            self.assertIn("SHARE-OK", r.stdout, r.stderr[-600:])
if __name__ == "__main__": unittest.main()
