import os, subprocess, sys, unittest
ROOT = os.path.join(os.path.dirname(__file__), "..")
CODE = r'''
import sys, importlib.machinery, importlib.util
sys.path.insert(0, %r)
from PyQt6.QtWidgets import QApplication
l = importlib.machinery.SourceFileLoader("up", %r); sp = importlib.util.spec_from_loader("up", l); m = importlib.util.module_from_spec(sp); l.exec_module(m)
_orig_settings = m.core.settings_load
m.core.settings_load = lambda: {**_orig_settings(), "default_sim": None}      # isolate from the user's real saved SIM preference
app = QApplication([]); w = m.Phone()
assert w.simbtn.isHidden()
w.set_sims([{"index": 0, "label": "Alpha"}], 0); assert w.simbtn.isHidden()      # single SIM: no chip
w.set_sims([{"index": 0, "label": "Alpha"}, {"index": 1, "label": "Beta"}], 1)
assert not w.simbtn.isHidden() and "BETA" in w.simbtn.text(), w.simbtn.text()
print("OK")
'''
class T(unittest.TestCase):
    def test_chip(self):
        try: import PyQt6  # noqa
        except ImportError: self.skipTest("no PyQt6")
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", ULTRON_PHONE_DRYRUN="1")
        r = subprocess.run([sys.executable, "-c", CODE % (os.path.abspath(ROOT), os.path.abspath(os.path.join(ROOT, "ultron-phone")))], env=env, capture_output=True, text=True, timeout=60)
        self.assertIn("OK", r.stdout, r.stderr[-600:])
if __name__ == "__main__": unittest.main()
