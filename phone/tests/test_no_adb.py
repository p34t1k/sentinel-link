"""SECURITY GUARD (2026-11-27): no feature may use ADB / wireless debugging / scrcpy. Keeping wireless debugging on is a security risk,
so every feature goes through SentinelLink (token over the tailnet) or KDE Connect. This fails if an adb/scrcpy call or helper sneaks back in."""
import os, re, unittest
ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
FILES = ["ultron-phone", "ultron-linkd", "ultron-phone-screen", "ultron-phone-camera", "sentinellink_client.py"] + sorted(f for f in os.listdir(ROOT) if f.startswith("uphone_") and f.endswith(".py"))
BAD = re.compile(r'''(["']adb["']|["']scrcpy["']|\badb_serial\b|\badb_target\b|\badb_connect\b|\badb_setup\b|\bset_adb\b|\bshutil\.which\(["']scrcpy)''')
class T(unittest.TestCase):
    def test_no_adb_in_code(self):
        hits = []
        for f in FILES:
            p = os.path.join(ROOT, f)
            if not os.path.exists(p): continue
            for n, ln in enumerate(open(p, errors="replace"), 1):
                if BAD.search(ln): hits.append("%s:%d: %s" % (f, n, ln.strip()[:100]))
        self.assertEqual(hits, [], "ADB/scrcpy must not be used:\n" + "\n".join(hits))
    def test_no_adb_commands_registered(self):
        os.environ["ULTRON_PHONE_DRYRUN"] = "1"
        import sys; sys.path.insert(0, ROOT); import uphone_commands as K
        for n in ("adb_setup", "apps_list", "app_launch"): self.assertNotIn(n, K.REG)
if __name__ == "__main__": unittest.main()
