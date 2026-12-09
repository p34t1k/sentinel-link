import os, sys, unittest
os.environ["ULTRON_PHONE_DRYRUN"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import uphone_core as c
class T(unittest.TestCase):
    def test_merge(self):
        self.assertEqual(c.quick_merge(["a", "", " b "], ["x", "y", "z", "w", "auto1", "auto2"], 4), ["a", "b", "auto1", "auto2"])
        self.assertEqual(c.quick_merge(["a", "a"], ["q"], 4), ["a"]); self.assertEqual(len(c.quick_merge([str(i) for i in range(12)], [], 12)), c.QUICK_MAX)
    def test_palette_clip(self):
        self.assertTrue(any(r.get("arg") == "clip" for r in c.palette_results("send clip", c.Book.__new__(c.Book) if False else type("B", (), {"contacts": []})())))
class Otp(unittest.TestCase):
    def test_not_spoken(self):
        s = c.read_summary([{"title": "Bank", "app": "SMS", "text": "Your OTP is 482913, do not share"}, {"title": "Mom", "app": "SMS", "text": "Dinner at 8"}])
        self.assertNotIn("482913", s); self.assertIn("verification code", s); self.assertIn("Dinner at 8", s)
if __name__ == "__main__": unittest.main()
