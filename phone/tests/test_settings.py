"""Settings: core load/save/clean (0600), autostart entry in a temp dir, and an offscreen page check."""
import os, stat, subprocess, sys, tempfile, textwrap, unittest
ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
os.environ["ULTRON_PHONE_DRYRUN"] = "1"
import uphone_core as core

CODE = textwrap.dedent('''
    import sys, importlib.machinery, importlib.util
    sys.argv = ["ultron-phone"]
    l = importlib.machinery.SourceFileLoader("up", sys.argv_src); spec = importlib.util.spec_from_loader("up", l); m = importlib.util.module_from_spec(spec); l.exec_module(m)
    from PyQt6.QtWidgets import QApplication
    app = QApplication([]); w = m.Phone(); w.show(); app.processEvents()
    assert len(w.nav) == 9
    w.go(5); app.processEvents(); assert w.title.layout().itemAt(0).widget().text() == "SETTINGS"
    assert w.rt_edits[0].text() and w.set_notif.isChecked()
    w.rt_edits[0].setText("Custom one"); w.set_lowb.setText("abc"); w.settings_save(); assert "0-100" in w.msg.text()
    w.set_lowb.setText("35"); w.set_notif.setChecked(False); w.settings_save()
    assert w.settings["low_battery"] == 35 and w.settings["notifications"] is False and w.settings["reject_texts"][0] == "Custom one"
    w.sims = [{"index": 0, "label": "Jio"}, {"index": 1, "label": "Airtel"}]; w.settings_cycle_sim(); assert w.set_sim_pick == 0; w.settings_cycle_sim(); assert w.set_sim_pick == 1; w.settings_cycle_sim(); assert w.set_sim_pick is None
    print("SETTINGS-OK")
''')

class T(unittest.TestCase):
    def test_clean_defaults_and_garbage(self):
        d = core.settings_clean(None); self.assertEqual(d["low_battery"], 20); self.assertTrue(d["notifications"]); self.assertEqual(len(d["reject_texts"]), 4)
        g = core.settings_clean({"reject_texts": ["a", "", 5, "b" * 500] + ["x"] * 9, "default_sim": True, "low_battery": 500, "notifications": "yes"})
        self.assertEqual(len(g["reject_texts"]), core.REJECT_MAX); self.assertEqual(len(g["reject_texts"][1]), core.REJECT_LEN)
        self.assertIsNone(g["default_sim"]); self.assertEqual(g["low_battery"], 20); self.assertTrue(g["notifications"])
        self.assertEqual(core.settings_clean({"low_battery": 0})["low_battery"], 0)

    def test_save_load_mode(self):
        with tempfile.TemporaryDirectory() as d:
            old = core.SETTINGS_FILE; core.SETTINGS_FILE = d + "/s.json"
            try:
                self.assertEqual(core.settings_load()["low_battery"], 20)
                core.settings_save({"low_battery": 15, "default_sim": 1, "reject_texts": ["hi"]})
                s = core.settings_load(); self.assertEqual((s["low_battery"], s["default_sim"], s["reject_texts"]), (15, 1, ["hi"]))
                self.assertEqual(stat.S_IMODE(os.stat(core.SETTINGS_FILE).st_mode), 0o600)
                open(core.SETTINGS_FILE, "w").write("{not json"); self.assertEqual(core.settings_load()["low_battery"], 20)
            finally: core.SETTINGS_FILE = old

    def test_autostart_temp(self):
        with tempfile.TemporaryDirectory() as d:
            p = d + "/autostart/ultron-phone.desktop"
            self.assertFalse(core.autostart_is_on(p)); self.assertTrue(core.autostart_set(True, p)); self.assertTrue(core.autostart_is_on(p))
            body = open(p).read(); self.assertIn("Exec=", body); self.assertIn("sentinel-phone", body)
            self.assertTrue(core.autostart_set(False, p)); self.assertFalse(core.autostart_is_on(p))
            self.assertTrue(core.autostart_set(False, p))

    def test_ui(self):
        try: import PyQt6  # noqa
        except ImportError: self.skipTest("no PyQt6")
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", ULTRON_PHONE_DRYRUN="1", HOME=tempfile.mkdtemp())
        src = os.path.join(ROOT, "ultron-phone")
        r = subprocess.run([sys.executable, "-I", "-c", "import sys; sys.argv_src = %r; sys.path.insert(0, %r)\n" % (src, ROOT) + CODE], env=env, capture_output=True, text=True, timeout=90)
        self.assertIn("SETTINGS-OK", r.stdout, r.stdout + r.stderr[-800:])

if __name__ == "__main__": unittest.main()
