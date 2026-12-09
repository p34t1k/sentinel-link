import os, sys, time, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import uphone_link as L
IP = "100.1.1.1"
class T(unittest.TestCase):
    def test_path(self):
        mk = lambda **k: {"Peer": {"x": dict({"TailscaleIPs": [IP], "Online": True}, **k)}}
        self.assertEqual(L.classify_path(mk(CurAddr="1.2.3.4:5"), IP), "direct")
        self.assertEqual(L.classify_path(mk(CurAddr="", Relay="bom"), IP), "relay")
        self.assertEqual(L.classify_path(mk(Online=False), IP), "offline")
        self.assertEqual(L.classify_path({}, IP), "unknown"); self.assertEqual(L.classify_path(None, IP), "unknown")
    def test_debounce(self):
        m = L.LinkMachine(); up = {"ul": True, "kde": True, "call": "idle", "path": "relay"}; dn = {"ul": False, "kde": False}
        self.assertEqual(m.feed(up), []); self.assertEqual(m.feed(dn), []); self.assertEqual(m.feed(up), [])  # blip ignored
        self.assertEqual(m.feed(dn), []); self.assertEqual(m.feed(dn), [("link_down", None)]); self.assertEqual(m.feed(up), []); self.assertEqual(m.feed(up), [("link_up", None)])
    def test_call_and_path(self):
        m = L.LinkMachine(); m.feed({"ul": True, "call": "idle", "path": "relay"})
        self.assertEqual(m.feed({"ul": True, "call": "ringing", "path": "direct"}), [("call", "idle->ringing"), ("path", "direct")])
        self.assertEqual(m.feed({"ul": False, "kde": True, "call": "idle"}), [])  # no call info when SentinelLink down
    def test_ducker(self):
        log = []; d = L.Ducker(lambda: ["a", "b"], lambda p: log.append(("p", p)), lambda p: log.append(("r", p)))
        d.on_call("idle", "ringing"); d.on_call("ringing", "offhook"); d.on_call("offhook", "idle")
        self.assertEqual(log, [("p", "a"), ("p", "b"), ("r", "a"), ("r", "b")]); d.on_call("offhook", "idle"); self.assertEqual(len(log), 4)
    def test_ducker_nothing_playing(self):
        log = []; d = L.Ducker(lambda: [], log.append, log.append); d.on_call("idle", "ringing"); d.on_call("ringing", "idle"); self.assertEqual(log, [])
class Chip(unittest.TestCase):
    def test_chip(self):
        self.assertIsNone(L.chip_for(None))
        self.assertEqual(L.chip_for({"ul": False}), ("CALLS: SENTINEL DOWN", "warn"))
        self.assertEqual(L.chip_for({"ul": True, "path": "direct", "ms": 12.4}), ("CALLS: SENTINEL · DIRECT · 12ms", "ok"))
        self.assertEqual(L.chip_for({"ul": True, "path": "relay", "ms": 500})[1], "warn")
        self.assertEqual(L.chip_for({"ul": True}), ("CALLS: SENTINEL", "ok"))
    def test_stale(self):
        import tempfile, json as j
        f = tempfile.mktemp(); j.dump({"t": 100, "ul": True}, open(f, "w"))
        self.assertIsNone(L.read_state(f, now=200)); self.assertIsNotNone(L.read_state(f, now=110)); self.assertIsNone(L.read_state("/nonexistent"))
class Ev(unittest.TestCase):
    def test_msgs(self):
        self.assertEqual(L.event_message("link_down")[0], "Phone link lost"); self.assertIsNone(L.event_message("path", "relay")); self.assertIsNone(L.event_message("call", "idle->ringing"))
    def test_throttle(self):
        t = L.Throttle(60); self.assertTrue(t.ok("a", 0)); self.assertFalse(t.ok("a", 30)); self.assertTrue(t.ok("b", 30)); self.assertTrue(t.ok("a", 61))
    def test_unknown(self):
        known = lambda n: "Mom" if n.replace(" ", "").endswith("5550101") else None
        mk = lambda t: [{"title": "Incoming call", "text": t}]
        self.assertFalse(L.unknown_caller(mk("+1 415 555 0101"), known)); self.assertTrue(L.unknown_caller(mk("+1 415 555 0199"), known))
        self.assertIsNone(L.unknown_caller(mk("Private number"), known)); self.assertIsNone(L.unknown_caller([{"title": "Meeting", "text": "5550199"}], known)); self.assertIsNone(L.unknown_caller([], known))
class Greet(unittest.TestCase):
    def test_greeting(self):
        self.assertIsNone(L.greeting(None, 9)); self.assertIsNone(L.greeting(599, 9))
        self.assertTrue(L.greeting(600, 9).startswith("Good morning")); self.assertTrue(L.greeting(9999, 14).startswith("Good afternoon")); self.assertTrue(L.greeting(9999, 23).startswith("Good evening")); self.assertIsNone(L.greeting(9999, 2))
class Hist(unittest.TestCase):
    LOG = ("2026-11-27 10:00:00 start\n2026-11-27 10:30:00 link_down\n2026-11-27 10:36:00 link_up\n2026-11-27 10:40:00 call idle->ringing\n2026-11-27 11:00:00 path direct\ngarbage\n")
    def test_parse_and_summary(self):
        ev = L.parse_events(self.LOG); self.assertEqual(len(ev), 5)
        now = time.mktime(time.strptime("2026-11-27 12:00:00", "%Y-%m-%d %H:%M:%S")); s = L.history_summary(ev, now)
        self.assertEqual(s["drops"], 1); self.assertEqual(s["uptime_pct"], 95.0)    # 6 min down of 120
        self.assertEqual(len(s["recent"]), 4); self.assertTrue(s["recent"][0].endswith("path -> direct")); self.assertNotIn("call", " ".join(s["recent"]))
        self.assertIn("95.0% up, 1 drop", L.history_tooltip(s))
    def test_still_down_and_empty(self):
        now = time.mktime(time.strptime("2026-11-27 11:00:00", "%Y-%m-%d %H:%M:%S")); s = L.history_summary(L.parse_events("2026-11-27 10:00:00 start\n2026-11-27 10:30:00 link_down\n"), now)
        self.assertEqual(s["uptime_pct"], 50.0); self.assertEqual(L.history_tooltip(L.history_summary([], now)), "No link history yet.")
if __name__ == "__main__": unittest.main()
