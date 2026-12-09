import os, sys, unittest
os.environ["ULTRON_PHONE_DRYRUN"] = "1"
sys.path.insert(0, os.path.expanduser("~/ultron-core")); sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import ultron_intent as I
class T(unittest.TestCase):
    def test_intents(self):
        for t, e in {"how is my phone": "pstatus", "find my phone": "pfind", "where is my phone": "pfind", "mute my phone": "pringer mute", "put my phone on vibrate": "pringer vibrate",
                     "unmute my phone": "pringer normal", "send this to my phone": "pclip", "send the clipboard to my phone": "pclip"}.items():
            self.assertEqual(I.parse(t), ("act", e), t)
    def test_not_hijacked(self):
        for t in ("send this", "call mom", "find my keys", "mute"): self.assertNotIn(I.parse(t), (("act", "pclip"), ("act", "pfind")), t)
    def test_ringer_words(self):
        import uphone_voice as v; self.assertIn("did not catch", v.pringer("banana"))
if __name__ == "__main__": unittest.main()
