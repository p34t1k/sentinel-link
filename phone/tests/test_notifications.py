import os, sys, json, subprocess, time, unittest
os.environ["ULTRON_PHONE_DRYRUN"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import uphone_core as core

PROPS = {"type": "a{sv}", "data": [{"internalId": {"type": "s", "data": "n1"}, "appName": {"type": "s", "data": "Chat"},
         "title": {"type": "s", "data": "Hi"}, "text": {"type": "s", "data": "body"}, "dismissable": {"type": "b", "data": True},
         "replyId": {"type": "s", "data": "r-1"}}]}

class T(unittest.TestCase):
    def test_parse_variants(self):
        n = core.parse_notification(PROPS["data"], "x")
        self.assertEqual((n["id"], n["app"], n["title"], n["text"], n["reply_id"], n["dismissable"]), ("n1", "Chat", "Hi", "body", "r-1", True))
    def test_parse_plain_and_missing(self):
        n = core.parse_notification({"appName": "A"}, "z"); self.assertEqual((n["id"], n["app"], n["title"], n["reply_id"]), ("z", "A", "", ""))
        self.assertEqual(core.parse_notification(None, "q")["id"], "q")
    def test_signal_lines(self):
        mk = lambda m, d: json.dumps({"type": "signal", "interface": core.NIF, "member": m, "payload": {"type": "s", "data": d}})
        self.assertEqual(core.notification_monitor_line(mk("notificationPosted", ["abc"])), ("notificationPosted", "abc"))
        self.assertEqual(core.notification_monitor_line(mk("notificationRemoved", ["abc"])), ("notificationRemoved", "abc"))
        self.assertEqual(core.notification_monitor_line(mk("allNotificationsRemoved", [])), ("allNotificationsRemoved", None))
        self.assertIsNone(core.notification_monitor_line(mk("other", [])))
        self.assertIsNone(core.notification_monitor_line("not json"))
    def test_dryrun_actions(self):
        self.assertEqual(core.dismiss_notification("a")[0], 0); self.assertEqual(core.reply_notification("r", "t")[0], 0)
        self.assertEqual(core.active_notifications(), [])
    def test_busctl_emit_roundtrip(self):
        p = subprocess.Popen(["busctl", "--user", "monitor", "--json=short", "--match", f"type='signal',interface='{core.NIF}'"], stdout=subprocess.PIPE, text=True)
        time.sleep(1)
        subprocess.run(["busctl", "--user", "emit", core.NOBJ, core.NIF, "notificationPosted", "s", "synthetic-1"], check=True)
        got = None; t0 = time.time()
        while time.time() - t0 < 5 and not got:
            line = p.stdout.readline(); got = core.notification_monitor_line(line) if line else None
        p.terminate(); p.wait(); p.stdout.close(); self.assertEqual(got, ("notificationPosted", "synthetic-1"))

if __name__ == "__main__": unittest.main()
