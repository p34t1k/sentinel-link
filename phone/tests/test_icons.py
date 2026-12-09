"""--make-icons writes the Sentinel sigil PNG set (offscreen; skipped without PyQt6)."""
import os, subprocess, sys, tempfile, unittest
ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
class T(unittest.TestCase):
    def test_make_icons(self):
        try: import PyQt6  # noqa
        except ImportError: self.skipTest("PyQt6 missing")
        with tempfile.TemporaryDirectory() as d:
            env = dict(os.environ, HOME=d, QT_QPA_PLATFORM="offscreen", ULTRON_PHONE_DRYRUN="1")
            r = subprocess.run([sys.executable, os.path.join(ROOT, "sentinel-phone"), "--make-icons", d + "/ic"], env=env, capture_output=True, text=True, timeout=60, cwd=d)
            self.assertEqual(r.returncode, 0, r.stderr[-500:])
            for n in (16, 24, 32, 48, 64, 128, 256):
                p = f"{d}/ic/{n}x{n}/apps/sentinel-phone.png"
                self.assertTrue(os.path.getsize(p) > 100, p)
                self.assertEqual(open(p, "rb").read(8), b"\x89PNG\r\n\x1a\n")
if __name__ == "__main__": unittest.main()
