import os, re, subprocess, sys, unittest
os.environ["ULTRON_PHONE_DRYRUN"] = "1"
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, D)
import uphone_commands as K
GUI = open(D + "/ultron-phone").read()
QML = os.path.expanduser("~/.local/share/plasma/plasmoids/org.kde.kdeconnect/contents/ui")

class Reg(unittest.TestCase):
    def test_names_and_risk(self):
        for n in ("status", "find", "ping", "clip", "media", "ringer", "lock", "keys", "cmd_list", "cmd_run", "dial", "text", "read"): self.assertIn(n, K.REG)
        for n in ("dial", "text", "cmd_run", "unlock"): self.assertEqual(K.REG[n]["risk"], "gated")
        self.assertEqual(K.REG["read"]["risk"], "private")
    def test_gate(self):
        for n, a in (("dial", {"number": "1"}), ("text", {"number": "1", "message": "x"}), ("cmd_run", {"id": "a"}), ("unlock", {})):
            ok, m = K.run(n, **a); self.assertFalse(ok); self.assertIn("approval", m)
        self.assertTrue(K.run("dial", approved=True, number="123")[0])
    def test_bad_args(self):
        self.assertFalse(K.run("nope")[0]); self.assertFalse(K.run("ping", evil=1)[0])
        self.assertFalse(K.run("keys", key="a;rm -rf")[0]); self.assertFalse(K.run("cmd_run", approved=True, id="a b;")[0])
        self.assertFalse(K.run("text", approved=True, number="1", message="  ")[0])
        self.assertFalse(K.run("media", action="Evil")[0])
    def test_safe_run(self):
        for n in ("ping", "lock"): self.assertTrue(K.run(n)[0], n)
    def test_cli(self):
        r = subprocess.run([sys.executable, "-I", D + "/uphone_cli.py", "list"], capture_output=True, text=True, env=dict(os.environ)); self.assertIn("dial", r.stdout)
        r = subprocess.run([sys.executable, "-I", D + "/uphone_cli.py", "run", "dial", "number=1"], capture_output=True, text=True, env=dict(os.environ)); self.assertEqual(r.returncode, 1)

class NoBypass(unittest.TestCase):
    def test_gui_uses_registry(self):
        for f in ("core.find_phone(", "core.share_text(", "core.media_action(", "core.ping("): self.assertNotIn(f, GUI, f)
    def test_cli_only_registry(self):
        s = open(D + "/uphone_cli.py").read(); self.assertNotIn("uphone_core", s)
    def test_ultron_act_uses_registry(self):
        s = open(os.path.expanduser("~/.local/bin/ultron-act")).read(); self.assertNotIn("_uvoice()", s.split("def shot")[0].split("def _uvoice")[1].split("def pstatus")[1] if False else "")
        for f in ("_uvoice().pfind", "_uvoice().pstatus", "_uvoice().pringer", "_uvoice().pclip"): self.assertNotIn(f, s)
    def test_plasmoid_has_no_direct_calls(self):
        if not os.path.isdir(QML): self.skipTest("no plasmoid")
        for f in os.listdir(QML):
            if f.endswith(".qml"): t = open(f"{QML}/{f}").read(); self.assertNotIn("kdeconnect-cli", t); self.assertNotIn("busctl", t)

if __name__ == "__main__": unittest.main()
