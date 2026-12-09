"""FILES page: core helpers (storage state parsing, transfers log, text label) and an offscreen page check."""
import os, subprocess, sys, tempfile, textwrap, unittest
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
    app = QApplication([]); w = m.Phone(); w.show(); app.processEvents()
    assert len(w.nav) == 9 and w.stack.count() == 10
    w.go(4); app.processEvents(); t = w.title.layout().itemAt(0).widget().text(); assert t == "FILES", t
    assert "offline" in w.fstate.text().lower()
    sent = []; m.core.share_text = lambda t: (sent.append(t) or (True, "ok")); w.ftext.setText("hello"); w.files_text(); assert sent == ["hello"]
    m.core.storage_state = lambda: "mounted"; w.files_refresh()
    import time; t0 = time.time()
    while "mounted" not in w.fstate.text() and time.time() - t0 < 5: app.processEvents(); time.sleep(0.05)     # files_refresh is async now
    assert "mounted" in w.fstate.text()
    print("FILES-OK")
''')

class T(unittest.TestCase):
    def test_parse(self):
        self.assertIs(core.parse_busctl_value("b true"), True)
        self.assertIs(core.parse_busctl_value("b false"), False)
        self.assertEqual(core.parse_busctl_value('s "/run/x y"'), "/run/x y")
        self.assertIsNone(core.parse_busctl_value("garbage"))

    def test_offline_and_dryrun(self):
        self.assertEqual(core.storage_state(), "offline")
        self.assertTrue(core.open_storage()[0])

    def test_transfers(self):
        with tempfile.TemporaryDirectory() as d:
            old = core.TRANSFERS_FILE; core.TRANSFERS_FILE = d + "/t.json"
            try:
                self.assertEqual(core.transfers_load(), [])
                core.transfers_add(["/secret/dir/a.pdf", "/x/b.png"])
                names = [t["name"] for t in core.transfers_load()]
                self.assertEqual(names, ["a.pdf", "b.png"])        # basenames only, order kept
                self.assertEqual(os.stat(core.TRANSFERS_FILE).st_mode & 0o777, 0o600)
                for i in range(40): core.transfers_add([f"f{i}"])
                self.assertEqual(len(core.transfers_load()), core.TRANSFERS_MAX)
                open(core.TRANSFERS_FILE, "w").write("not json"); self.assertEqual(core.transfers_load(), [])
            finally: core.TRANSFERS_FILE = old

    def test_text_label(self):
        self.assertEqual(core.text_label("https://example.com/a?b=1"), "Link")
        self.assertEqual(core.text_label("my secret password"), "Text (18 chars)")
        self.assertNotIn("secret", core.text_label("my secret password"))

    def test_page(self):
        try: import PyQt6  # noqa
        except ImportError: self.skipTest("no PyQt6")
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", ULTRON_PHONE_DRYRUN="1")
        code = "import sys; sys.argv_src = %r\n" % os.path.join(ROOT, "ultron-phone") + CODE
        r = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, env=env, timeout=60, cwd=ROOT)
        self.assertIn("FILES-OK", r.stdout, r.stdout[-400:] + r.stderr[-600:])

if __name__ == "__main__": unittest.main()
