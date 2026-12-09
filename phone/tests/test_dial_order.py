import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import uphone_core as core, sentinellink_client as ul

class FakeClient:
    def __init__(self, dial=None, hang=True): self._dial, self._hang, self.dials = dial, hang, 0
    def dial(self, n, sim=None):
        self.dials += 1; self.sim = sim
        if self._dial: raise self._dial
    def hangup(self):
        if isinstance(self._hang, Exception): raise self._hang
        return self._hang

class T(unittest.TestCase):
    def setUp(self):
        self.saved = (core.DRYRUN, core.sentinellink, core.reachable, core.sh)
        core.DRYRUN = False; self.calls = []
        core.reachable = lambda: (self.calls.append("reach"), True)[1]
        core.sh = lambda *a, **k: (self.calls.append("sh"), (0, "ok"))[1]
    def tearDown(self): core.DRYRUN, core.sentinellink, core.reachable, core.sh = self.saved
    def test_prefers_sentinellink(self):
        c = FakeClient(); core.sentinellink = lambda: c
        self.assertEqual(core.dial("+10000000000")[:2], (True, "sentinellink")); self.assertEqual(self.calls, [])
    def test_sim_passed_only_when_given(self):
        c = FakeClient(); core.sentinellink = lambda: c
        core.dial("123"); self.assertIsNone(c.sim); core.dial("123", 1); self.assertEqual(c.sim, 1)
    def test_falls_back_to_share_when_refused(self):
        for err in (ul.SentinelLinkError("unreachable"), ul.SentinelLinkError("unauthorized", status=401), ul.SentinelLinkError("CALL_PHONE not granted", status=403)):
            self.calls.clear(); core.sentinellink = lambda e=err: FakeClient(dial=e)
            self.assertEqual(core.dial("+10000000000")[:2], (True, "share"))
    def test_timeout_does_not_fall_back(self):
        c = FakeClient(dial=ul.SentinelLinkError("timeout")); core.sentinellink = lambda: c
        ok, how, _ = core.dial("+10000000000"); self.assertEqual((ok, how), (False, "sentinellink")); self.assertEqual(self.calls, [])
    def test_not_configured_uses_share(self):
        core.sentinellink = lambda: None; self.assertEqual(core.dial("+10000000000")[:2], (True, "share"))
    def test_hangup_order(self):
        core.sentinellink = lambda: FakeClient(hang=True); self.assertTrue(core.hangup()); self.assertEqual(self.calls, [])
        core.sentinellink = lambda: FakeClient(hang=ul.SentinelLinkError("unreachable")); self.assertFalse(core.hangup()); self.assertEqual(self.calls, [])   # no adb fallback
    def test_dryrun_never_touches_network(self):
        core.DRYRUN = True; core.sentinellink = lambda: self.fail("should not be consulted")
        self.assertEqual(core.dial("+10000000000")[1], "dryrun")

if __name__ == "__main__": unittest.main()
