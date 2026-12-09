import os, sys, json, unittest
os.environ["ULTRON_PHONE_DRYRUN"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import uphone_core as core

# synthetic fixtures only (fake numbers)
BASE = [0, "hello", [["+15550001"]], 1700000000000, 1, 0, 7, 100, 1]
def mk(**kw):
    m = list(BASE) + [[]]
    for k, v in kw.items(): m[{"body": 1, "addrs": 2, "type": 4, "read": 5, "tid": 6, "uid": 7, "atts": 9}[k]] = v
    return m

class T(unittest.TestCase):
    def test_basic(self):
        m = core.parse_message(mk())
        self.assertEqual((m["body"], m["addresses"], m["thread"], m["uid"], m["group"]), ("hello", ["+15550001"], 7, 100, False))
    def test_layouts(self):
        for data in (mk(), {"data": mk()}, [mk()], BASE, {"data": BASE}, mk(addrs=["+15550001"]), mk(addrs=[{"address": "+15550001"}]), mk(addrs=[[["+15550001"]]])):
            self.assertEqual(core.parse_message(data)["addresses"], ["+15550001"], data)
    def test_bad(self):
        for bad in (None, [], [1, 2, 3], "x", {"data": None}, {}):
            with self.assertRaises(ValueError): core.parse_message(bad)
    def test_none_fields(self):
        m = core.parse_message(mk(body=None, addrs=None, read=None))
        self.assertEqual((m["body"], m["addresses"], m["read"]), ("", [], 1))
    def test_group(self):
        m = core.parse_message(mk(addrs=[["+15550001"], ["+15550002"], ["+15550001"]]))
        self.assertTrue(m["group"]); self.assertEqual(len(m["addresses"]), 3)
    def test_attachments(self):
        a = core.parse_message(mk(body="", atts=[[1, "image/jpeg", "BASE64BLOB", "uid1"], (2, "video/mp4", "", "clip.mp4")]))
        self.assertEqual([x["mime"] for x in a["attachments"]], ["image/jpeg", "video/mp4"])
        self.assertNotIn("BASE64BLOB", json.dumps(a["attachments"]))
        self.assertEqual(core.display_body(a), "[2 photos]")
        one = core.parse_message(mk(body="look", atts=[{"mime": "image/png", "file": "p.png"}]))
        self.assertEqual(core.display_body(one), "look  [photo]")
        self.assertEqual(core.display_body(core.parse_message(mk())), "hello")
        self.assertEqual(core.parse_attachments("junk"), []); self.assertEqual(core.parse_attachments([5, None]), [])
    def test_unread(self):
        ms = [core.parse_message(mk(uid=i, read=r, type=t)) for i, (r, t) in enumerate([(0, 1), (0, 1), (1, 1), (0, 2)])]
        self.assertEqual(core.thread_unread(ms), 2)
        self.assertEqual(core.unread_total({1: {"msgs": {m["uid"]: m for m in ms}}, 2: {"msgs": {}}}), 2)
    def test_monitor_lines(self):
        mkl = lambda m, d: json.dumps({"type": "signal", "interface": "org.kde.kdeconnect.device.conversations", "member": m, "payload": {"type": "x", "data": d}})
        r = core.monitor_line_to_message(mkl("conversationUpdated", [mk()]))
        self.assertEqual(r[0], "conversationUpdated"); self.assertEqual(r[1]["thread"], 7)
        self.assertEqual(core.monitor_line_to_message(mkl("conversationCreated", [{"data": mk()}]))[1]["uid"], 100)
        self.assertEqual(core.monitor_line_to_message(mkl("conversationLoaded", [7, 3]))[1], {"thread": 7, "count": 3})
        self.assertEqual(core.monitor_line_to_message(mkl("conversationUpdated", [[1, 2]])), ("conversationUpdated", None))
        self.assertEqual(core.monitor_line_to_message(mkl("conversationUpdated", [])), ("conversationUpdated", None))
        self.assertIsNone(core.monitor_line_to_message("junk"))
        self.assertIsNone(core.monitor_line_to_message(json.dumps({"type": "signal", "interface": "x", "member": "m"})))

if __name__ == "__main__": unittest.main()
