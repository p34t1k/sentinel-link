"""The UI thread must stay responsive while phone/D-Bus/adb calls hang (the 2026-11-27 freeze class)."""
import os, subprocess, sys, textwrap, unittest
ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
CODE = textwrap.dedent('''
    import sys, time, importlib.machinery, importlib.util
    sys.argv = ["ultron-phone"]
    l = importlib.machinery.SourceFileLoader("up", sys.argv_src); spec = importlib.util.spec_from_loader("up", l); m = importlib.util.module_from_spec(spec); l.exec_module(m)
    from PyQt6.QtWidgets import QApplication
    app = QApplication([]); w = m.Phone(); w.show(); app.processEvents()
    hang = lambda *a, **k: time.sleep(8)
    for n in ("dial", "hangup", "send_new", "reply", "storage_state", "reachable", "active_notifications", "request_threads"): setattr(m.core, n, hang)
    m.DV.devices = hang; m.DV.plugins = hang; m.DV.ip_list = hang; m.XT.adb_connect = hang
    m.K.run = hang
    t0 = time.time()
    w.num.setText("100"); w.do_call(); w.do_end(); w.refresh_status(); w.files_refresh(); w.load_notifs(); w.run_k("find"); w.do_find(); w.do_ping(); w.dev_refresh(); w.dev_pick(); w.do_media("Next")
    for _ in range(20): app.processEvents(); time.sleep(0.01)
    dt = time.time() - t0
    assert dt < 3, "UI thread blocked %.1fs" % dt
    print("NEVER-BLOCKS-OK")
''')
class T(unittest.TestCase):
    def test_hung_phone_calls_do_not_block_ui(self):
        try: import PyQt6  # noqa
        except ImportError: self.skipTest("no PyQt6")
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", ULTRON_PHONE_DRYRUN="1")
        code = "import sys; sys.argv_src = %r\n" % os.path.join(ROOT, "ultron-phone") + CODE
        r = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, env=env, timeout=60, cwd=ROOT)
        self.assertIn("NEVER-BLOCKS-OK", r.stdout, r.stdout[-300:] + r.stderr[-600:])
if __name__ == "__main__": unittest.main()
