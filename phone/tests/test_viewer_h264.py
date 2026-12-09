"""ultron-phone-screen against a fake phone: real ffmpeg-encoded H.264 in, frames displayed, a mouse click out as a tap. No phone, no ADB."""
import json, os, shutil, subprocess, sys, unittest
ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
class T(unittest.TestCase):
    def test_h264_view_and_tap(self):
        try: import PyQt6  # noqa
        except ImportError: self.skipTest("no PyQt6")
        if not shutil.which("ffmpeg"): self.skipTest("no ffmpeg")
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tests", "_viewer_h264_driver.py")], capture_output=True, text=True, timeout=60, env=dict(os.environ, UP_ROOT=ROOT, QT_QPA_PLATFORM="offscreen"))
        line = next((l for l in r.stdout.splitlines() if l.startswith("FRAMES=")), "")
        self.assertTrue(line, r.stdout[-300:] + r.stderr[-500:])
        frames = int(line.split()[0].split("=")[1]); self.assertGreater(frames, 5, line)
        ev = json.loads(line.split("EVENTS=", 1)[1]); self.assertEqual(ev[0]["t"], "tap"); self.assertAlmostEqual(ev[0]["x"], 0.5, 1)
if __name__ == "__main__": unittest.main()
