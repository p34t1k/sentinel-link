import json, os, ssl, subprocess, sys, tempfile, threading, unittest, http.server
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import sentinellink_client as U

def mkcert(d, name):
    subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-keyout", f"{d}/{name}.key", "-out", f"{d}/{name}.crt",
                    "-days", "2", "-subj", f"/CN={name}"], check=True, capture_output=True)
    return open(f"{d}/{name}.crt").read()

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        ok = self.headers.get("Authorization") == "Bearer tok"
        b = json.dumps({"call": "idle"} if ok else {"error": "unauthorized"}).encode()
        self.send_response(200 if ok else 401); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def log_message(self, *a): pass

class TlsClient(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); os.environ["ULTRON_KDE_DIR"] = self.d
        phone_pem = mkcert(self.d, "phone"); laptop_pem = mkcert(self.d, "laptop")
        os.rename(f"{self.d}/laptop.crt", f"{self.d}/certificate.pem"); os.rename(f"{self.d}/laptop.key", f"{self.d}/privateKey.pem")
        open(f"{self.d}/trusted_devices", "w").write("[phonedev]\ncertificate=" + phone_pem.replace("\n", "\\n") + "\nname=p\n")
        self.laptop_der = ssl.PEM_cert_to_DER_cert(laptop_pem)
        sctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); sctx.load_cert_chain(f"{self.d}/phone.crt", f"{self.d}/phone.key")
        sctx.verify_mode = ssl.CERT_REQUIRED; sctx.load_verify_locations(cadata=laptop_pem)       # only the paired laptop's certificate
        self.srv = http.server.HTTPServer(("127.0.0.1", 0), H); self.srv.socket = sctx.wrap_socket(self.srv.socket, server_side=True)
        self.port = self.srv.server_address[1]; threading.Thread(target=self.srv.serve_forever, daemon=True).start()
    def tearDown(self): self.srv.shutdown(); os.environ.pop("ULTRON_KDE_DIR", None)
    def test_mutual_tls_and_pin_ok(self):
        c = U.Client("127.0.0.1", self.port, "tok", tls=True, dev="phonedev"); self.assertEqual(c.call_state(), "idle")
    def test_wrong_token_is_still_refused(self):
        with self.assertRaises(U.SentinelLinkError) as e: U.Client("127.0.0.1", self.port, "bad", tls=True, dev="phonedev").status()
        self.assertEqual(e.exception.status, 401)
    def test_wrong_pin_refused(self):
        other = mkcert(self.d, "other"); open(f"{self.d}/trusted_devices", "w").write("[phonedev]\ncertificate=" + other.replace("\n", "\\n") + "\n")
        with self.assertRaises(U.SentinelLinkError) as e: U.Client("127.0.0.1", self.port, "tok", tls=True, dev="phonedev").status()
        self.assertEqual(e.exception.code, "pin_mismatch")
    def test_no_client_certificate_is_refused_by_server(self):
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
        import http.client
        with self.assertRaises((ssl.SSLError, OSError)):
            c = http.client.HTTPSConnection("127.0.0.1", self.port, context=ctx, timeout=3); c.request("GET", "/status"); c.getresponse().read()
    def test_plain_http_to_tls_port_fails(self):
        with self.assertRaises(U.SentinelLinkError): U.Client("127.0.0.1", self.port, "tok", tls=False).status()
if __name__ == "__main__": unittest.main()
