import os, sys, json, subprocess, time, unittest
os.environ["ULTRON_PHONE_DRYRUN"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import uphone_core as core

class T(unittest.TestCase):
    def test_parse_battery(self):
        self.assertEqual(core.parse_battery(87, True), {"charge": 87, "charging": True})
        self.assertEqual(core.parse_battery(-1, False)["charge"], None)
        self.assertEqual(core.parse_battery("x", None), {"charge": None, "charging": False})
        self.assertEqual(core.battery_text({"charge": 55, "charging": False}), "battery 55%")
        self.assertIn("⚡", core.battery_text({"charge": 55, "charging": True}))
        self.assertEqual(core.battery_text(None), "battery ?")
    def test_battery_line(self):
        mk = lambda m, d: json.dumps({"type": "signal", "interface": core.BIF, "member": m, "payload": {"type": "bi", "data": d}})
        self.assertEqual(core.battery_monitor_line(mk("refreshed", [True, 42])), {"charge": 42, "charging": True})
        self.assertIsNone(core.battery_monitor_line(mk("other", [True, 42])))
        self.assertIsNone(core.battery_monitor_line(mk("refreshed", [True])))
        self.assertIsNone(core.battery_monitor_line("junk"))
    def test_actions_dryrun(self):
        self.assertEqual(core.find_phone()[0], 0)
        for a in core.MEDIA_ACTIONS: self.assertEqual(core.media_action(a)[0], 0)
        self.assertEqual(core.media_action("Explode")[0], 1)
        self.assertIsNone(core.get_battery()); self.assertIsNone(core.get_media())
    def test_busctl_emit_roundtrip(self):
        p = subprocess.Popen(["busctl", "--user", "monitor", "--json=short", "--match", f"type='signal',interface='{core.BIF}'"], stdout=subprocess.PIPE, text=True)
        time.sleep(1)
        subprocess.run(["busctl", "--user", "emit", core.OBJ + "/battery", core.BIF, "refreshed", "bi", "true", "63"], check=True)
        got = None; t0 = time.time()
        while time.time() - t0 < 5 and not got:
            line = p.stdout.readline(); got = core.battery_monitor_line(line) if line else None
        p.terminate(); p.wait(); p.stdout.close(); self.assertEqual(got, {"charge": 63, "charging": True})

if __name__ == "__main__": unittest.main()
