import json, os, subprocess, sys, tempfile, unittest
os.environ["ULTRON_PHONE_DRYRUN"] = "1"
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..")
sys.path.insert(0, ROOT)
import uphone_core as core
INTENT = os.path.expanduser("~/ultron-core"); ACT = os.path.expanduser("~/.local/bin/ultron-act")

def book():
    b = core.Book.__new__(core.Book)
    b.set([{"name": "Test Person", "numbers": ["+919876543210"]}, {"name": "Sam Alpha", "numbers": ["+14155550101"]}, {"name": "Sam Beta", "numbers": ["+14155550102"]}]); return b

class Core(unittest.TestCase):
    def test_resolve(self):
        b = book()
        self.assertEqual(core.resolve_contact(b, "test person"), ("ok", "Test Person", "+919876543210"))
        self.assertEqual(core.resolve_contact(b, "test")[0], "ok")
        self.assertEqual(core.resolve_contact(b, "sam")[0], "many")
        self.assertEqual(core.resolve_contact(b, "nobody")[0], "none")
        self.assertEqual(core.resolve_contact(b, "98765 43210")[:2], ("ok", "Test Person"))
    def test_read_summary(self):
        self.assertIn("No notifications", core.read_summary([]))
        r = core.read_summary([{"title": "Test Person", "text": "hello", "app": "Messages"}])
        self.assertIn("1 notification ", r); self.assertIn("hello", r)

class Intent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, INTENT)
        import ultron_intent; cls.p = staticmethod(ultron_intent.parse)
    def test_call(self):
        self.assertEqual(self.p("call test person"), ("act", "pcall test person"))
        self.assertEqual(self.p("call 98765 43210"), ("act", "pcall 98765 43210"))
        for t in ("call me back", "call the laptop", "call take", "call release", "call the police"): self.assertIsNone(self.p(t), t)
        self.assertEqual(self.p("take the call"), ("act", "call take"))        # existing intent untouched
    def test_text(self):
        self.assertEqual(self.p("text sam saying running late"), ("act", "ptext sam | running late"))
        self.assertEqual(self.p("send a text to test person saying hi there"), ("act", "ptext test person | hi there"))
        self.assertEqual(self.p("message sam: on my way"), ("act", "ptext sam | on my way"))
        self.assertIsNone(self.p("text sam")); self.assertIsNone(self.p("text me saying hi"))
    def test_read(self):
        for t in ("read my messages", "any new messages", "do i have new texts"): self.assertEqual(self.p(t), ("act", "pread"))

class Gate(unittest.TestCase):
    """ptext/pcall must only PROPOSE (write the pending file), never send; run in a sandbox HOME so nothing real is touched"""
    def run_act(self, *args):
        with tempfile.TemporaryDirectory() as h:
            env = dict(os.environ, HOME=h, ULTRON_PHONE_DRYRUN="1")
            os.makedirs(f"{h}/src"); os.symlink(os.path.abspath(ROOT), f"{h}/src/sentinel-phone")
            os.makedirs(f"{h}/.cache"); os.makedirs(f"{h}/.config")
            r = subprocess.run([sys.executable, ACT, *args], env=env, capture_output=True, text=True, timeout=20)
            pf = f"{h}/.local/share/sentinel/state/pending-action.json"
            return r, (json.load(open(pf)) if os.path.exists(pf) else None)
    def test_unknown_contact_proposes_nothing(self):
        r, p = self.run_act("ptext", "nobodyxyz", "|", "hi"); self.assertIsNone(p); self.assertIn("no contact", r.stdout)
    def test_text_needs_message(self):
        r, p = self.run_act("ptext", "sam"); self.assertIsNone(p); self.assertIn("usage", r.stdout)
    def test_number_text_proposes(self):
        r, p = self.run_act("ptext", "+14155550199", "|", "it's $(touch x) fine")
        self.assertIn("PROPOSED", r.stdout); self.assertEqual(p["kind"], "shell")
        self.assertIn("uphone_cli.py text", p["payload"]); self.assertIn("it's $(touch x) fine", p["desc"])
        self.assertIn("'\"'\"'", p["payload"])                                   # shell-quoted, no injection
    def test_call_proposes(self):
        r, p = self.run_act("pcall", "+14155550199"); self.assertIn("PROPOSED", r.stdout); self.assertIn("uphone_cli.py call", p["payload"])

class Cli(unittest.TestCase):
    def test_dryrun(self):
        e = dict(os.environ, ULTRON_PHONE_DRYRUN="1")
        for a, want in ((["text", "+14155550199", "hi"], "Message sent"), (["call", "+14155550199"], "dry run"), (["read"], "No notifications")):
            r = subprocess.run([sys.executable, os.path.join(ROOT, "uphone_cli.py"), *a], env=e, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0); self.assertIn(want, r.stdout)
        self.assertEqual(subprocess.run([sys.executable, os.path.join(ROOT, "uphone_cli.py"), "text", "x", " "], env=e, capture_output=True).returncode, 2)
if __name__ == "__main__": unittest.main()
