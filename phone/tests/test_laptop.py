#!/usr/bin/env python3
"""Tests for uphone_laptop: laptop-side controls registered into uphone_commands' REG. Forces DRYRUN so nothing real
runs (no actual lock/sleep/restart/shutdown, no real D-Bus/pactl/nmcli/rfkill call)."""
import os, sys, unittest
os.environ["ULTRON_PHONE_DRYRUN"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import uphone_commands as K

LAPTOP_SAFE = ("laptop_brightness", "laptop_volume", "laptop_mute", "laptop_lock", "laptop_screenshot")
LAPTOP_GATED = ("laptop_wifi", "laptop_bluetooth", "laptop_media_route", "laptop_sleep", "laptop_restart", "laptop_shutdown")


class Registration(unittest.TestCase):
    def test_all_laptop_commands_registered(self):
        for n in LAPTOP_SAFE + LAPTOP_GATED:
            self.assertIn(n, K.REG, f"{n} missing from REG (not imported?)")

    def test_risk_levels(self):
        for n in LAPTOP_SAFE: self.assertEqual(K.REG[n]["risk"], "safe", n)
        for n in LAPTOP_GATED: self.assertEqual(K.REG[n]["risk"], "gated", n)


class GatedNeedsApproval(unittest.TestCase):
    def test_gated_without_approval_refused(self):
        for n in LAPTOP_GATED:
            ok, msg = K.run(n, mode="off") if K.REG[n]["args"] else K.run(n)
            self.assertFalse(ok, n)
            self.assertIn("approval", msg.lower(), n)

    def test_destructive_gated_commands_never_run_without_approval(self):
        # sleep/restart/shutdown must be refused, never attempted, when approved is not True
        for n in ("laptop_sleep", "laptop_restart", "laptop_shutdown"):
            ok, msg = K.run(n)
            self.assertFalse(ok)
            self.assertEqual(msg, "This action needs your approval first.")


class SafeCommandsDryRun(unittest.TestCase):
    def test_brightness_bounds(self):
        ok, msg = K.run("laptop_brightness", level="50"); self.assertTrue(ok); self.assertIn("50", msg)
        ok, msg = K.run("laptop_brightness", level="500"); self.assertTrue(ok); self.assertIn("100", msg)  # clamped
        ok, msg = K.run("laptop_brightness", level="-5"); self.assertTrue(ok); self.assertIn("0", msg)

    def test_brightness_rejects_garbage(self):
        ok, msg = K.run("laptop_brightness", level="loud")
        self.assertFalse(ok)

    def test_volume_bounds(self):
        ok, msg = K.run("laptop_volume", level="200"); self.assertTrue(ok); self.assertIn("100", msg)

    def test_lock_dryrun_does_not_touch_the_real_session(self):
        ok, msg = K.run("laptop_lock")
        self.assertTrue(ok)
        self.assertIn("locked", msg.lower())

    def test_screenshot_dryrun(self):
        ok, msg = K.run("laptop_screenshot", path="/tmp/x.png")
        self.assertTrue(ok)


class GatedCommandsApprovedDryRun(unittest.TestCase):
    """With approved=True (the real approval flow having already happened) these still must not touch the real
    system because DRYRUN is set; this only proves the dispatch path, not real hardware."""
    def test_wifi_toggle(self):
        ok, msg = K.run("laptop_wifi", approved=True, mode="off"); self.assertTrue(ok)
        ok, msg = K.run("laptop_wifi", approved=True, mode="on"); self.assertTrue(ok)

    def test_bluetooth_toggle(self):
        ok, msg = K.run("laptop_bluetooth", approved=True, mode="off"); self.assertTrue(ok)

    def test_sleep_restart_shutdown_with_approval_dryrun_only(self):
        for n in ("laptop_sleep", "laptop_restart", "laptop_shutdown"):
            ok, msg = K.run(n, approved=True)
            self.assertTrue(ok, f"{n}: {msg}")


class UnknownArgsRejected(unittest.TestCase):
    def test_unexpected_argument_refused(self):
        ok, msg = K.run("laptop_lock", bogus="x")
        self.assertFalse(ok)
        self.assertEqual(msg, "Unexpected argument.")


if __name__ == "__main__":
    unittest.main()
