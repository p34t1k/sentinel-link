import os, sys, unittest
os.environ["ULTRON_PHONE_DRYRUN"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import uphone_core as core

class T(unittest.TestCase):
    def book(self):
        b = core.Book.__new__(core.Book); b.set([{"name": "Test Person", "numbers": ["+91 98765 43210"]}]); return b
    def test_known(self):
        r = core.caller_label("Incoming call", "+919876543210", self.book())
        self.assertIn("Test Person", r); self.assertIn("Incoming call", r)
    def test_formatting_variants(self):
        self.assertIn("Test Person", core.caller_label("Incoming call from 098765-43210", "", self.book()))
    def test_unknown_and_no_number(self):
        self.assertEqual(core.caller_label("Incoming call", "+14155550123", self.book()), "Incoming call +14155550123")
        self.assertEqual(core.caller_label("Incoming call", "Mum", self.book()), "Incoming call Mum")
        self.assertEqual(core.caller_label(None, None, self.book()), "")
    def test_never_raises(self):
        class Bad:
            def name(self, n): raise RuntimeError
        self.assertEqual(core.caller_label("Ringing", "+919876543210", Bad()), "Ringing +919876543210")
if __name__ == "__main__": unittest.main()
