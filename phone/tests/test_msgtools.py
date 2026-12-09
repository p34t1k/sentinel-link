import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import uphone_core as core

class T(unittest.TestCase):
    def test_otp(self):
        self.assertEqual(core.find_otp("123456 is your OTP for login"), "123456")
        self.assertEqual(core.find_otp("Your verification code is 4821. Do not share."), "4821")
        self.assertEqual(core.find_otp("Use code 88991122 to continue"), "88991122")
        self.assertIsNone(core.find_otp("Call me on 5551234567 about the code"))   # 10 digits: not an OTP
        self.assertIsNone(core.find_otp("Lunch at 1300?"))                          # no OTP wording
        self.assertIsNone(core.find_otp("Your code is 123"))                        # too short
        self.assertIsNone(core.find_otp(None))
        self.assertIsNone(core.find_otp("Amount 1,2345.50 verified"))
    def test_mark_read(self):
        ms = [{"type": 1, "read": 0}, {"type": 1, "read": 1}, {"type": 2, "read": 0}, {"type": 1}]
        self.assertEqual(core.mark_thread_read(ms), 1); self.assertEqual(core.thread_unread(ms), 0)
        self.assertEqual(core.mark_thread_read(ms), 0)
    def test_search(self):
        c = {"addresses": ["+91 55555 12345"], "msgs": {1: {"body": "Hello World", "attachments": []}}}
        self.assertTrue(core.thread_matches(c, ""))
        self.assertTrue(core.thread_matches(c, "world")); self.assertTrue(core.thread_matches(c, "Alice", "alice b"))
        self.assertTrue(core.thread_matches(c, "5555512")); self.assertFalse(core.thread_matches(c, "zzz"))
if __name__ == "__main__": unittest.main()
