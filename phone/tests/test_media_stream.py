"""Screen/camera MJPEG client against a fake phone server (no phone, no ADB)."""
import http.server, io, json, os, subprocess, sys, threading, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import sentinellink_client as U

JPG = b"\xff\xd8\xff\xe0" + b"x" * 100 + b"\xff\xd9"
TOKEN = "t0k"
class H(http.server.BaseHTTPRequestHandler):
    started = {"screen": False}
    def log_message(self, *a): pass
    def _ok(self): return self.headers.get("Authorization") == "Bearer " + TOKEN
    def _j(self, code, o):
        b = json.dumps(o).encode(); self.send_response(code); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if not self._ok(): return self._j(401, {"error": "unauthorized"})
        if self.path == "/media": return self._j(200, {"screen": H.started["screen"], "camera": False})
        if self.path == "/screen.mjpeg":
            if not H.started["screen"]: return self._j(409, {"error": "not_started"})
            self.send_response(200); self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=ulf"); self.end_headers()
            for i in range(3):
                self.wfile.write(b"--ulf\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\nX-Rotation: 90\r\nX-Mirror: 1\r\n\r\n" % len(JPG) + JPG + b"\r\n"); self.wfile.flush()
            return
        self._j(404, {"error": "nf"})
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0)); self.rfile.read(n)
        if not self._ok(): return self._j(401, {"error": "unauthorized"})
        if self.path == "/screen/start": H.started["screen"] = True; return self._j(200, {"ok": True})
        if self.path == "/screen/stop": H.started["screen"] = False; return self._j(200, {"ok": True})
        self._j(404, {"error": "nf"})

class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.cl = U.Client("127.0.0.1", cls.srv.server_address[1], TOKEN)
    @classmethod
    def tearDownClass(cls): cls.srv.shutdown()
    def test_flow(self):
        H.started["screen"] = False
        with self.assertRaises(U.SentinelLinkError) as e: self.cl.open_stream("screen")
        self.assertEqual(e.exception.code, "not_started")
        self.cl.start_media("screen"); self.assertTrue(self.cl.media()["screen"])
        conn, resp = self.cl.open_stream("screen")
        try: got = list(U.frames(resp))
        finally: conn.close()
        self.assertEqual(len(got), 3); self.assertEqual(got[0][0], JPG); self.assertEqual(got[0][1], {"rotation": 90, "mirror": True})
        self.assertTrue(self.cl.stop_media("screen")); self.assertFalse(self.cl.media()["screen"])
    def test_wrong_token(self):
        with self.assertRaises(U.SentinelLinkError): U.Client("127.0.0.1", self.srv.server_address[1], "bad").media()
    def test_bad_kind(self):
        with self.assertRaises(U.SentinelLinkError): self.cl.start_media("../x")
if __name__ == "__main__": unittest.main()

class SplitJpegs(unittest.TestCase):
    def test_split(self):
        a, b = b"\xff\xd8AAA\xff\xd9", b"\xff\xd8BB\xff\xd9"
        out, rest = U.split_jpegs(b"junk" + a + b + b"\xff\xd8partial"); self.assertEqual(out, [a, b]); self.assertEqual(rest, b"\xff\xd8partial")
if __name__ == "__main__": unittest.main()

class CameraBridgeArgs(unittest.TestCase):
    def test_device_arg_validation(self):
        r = subprocess.run([os.path.join(os.path.dirname(__file__), "..", "ultron-phone-camera"), "/etc/passwd", "front"], capture_output=True, text=True, timeout=10)
        self.assertEqual(r.returncode, 2); self.assertIn("usage", r.stderr)
        # a valid device must get past argument validation (it then needs the phone, so it exits 1/2 for another reason, not "usage")
        r = subprocess.run([os.path.join(os.path.dirname(__file__), "..", "ultron-phone-camera"), "/dev/video10", "front"], capture_output=True, text=True, timeout=30, env=dict(os.environ, HOME="/nonexistent"))
        self.assertNotIn("usage", r.stderr)
