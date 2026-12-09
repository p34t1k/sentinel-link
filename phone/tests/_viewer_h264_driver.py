import sys, os, threading, importlib.machinery, importlib.util, http.server, json, subprocess, time
os.environ["QT_QPA_PLATFORM"]="offscreen"
ROOT=os.environ["UP_ROOT"]; sys.path.insert(0, ROOT)
import sentinellink_client as U
EV=[]
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def _j(self,c,o):
        b=json.dumps(o).encode(); self.send_response(c); self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path=="/media": return self._j(200,{"screen":True,"camera":False,"h264":True,"control":True})
        if self.path=="/screen.h264":
            self.send_response(200); self.send_header("Content-Type","video/h264"); self.end_headers()
            p=subprocess.Popen(["ffmpeg","-loglevel","error","-re","-f","lavfi","-i","testsrc=size=320x640:rate=15","-t","5","-c:v","libx264","-preset","ultrafast","-tune","zerolatency","-f","h264","-"],stdout=subprocess.PIPE)
            try:
                while True:
                    d=p.stdout.read(4096)
                    if not d: break
                    self.wfile.write(d); self.wfile.flush()
            except Exception: p.kill()
            return
        self._j(404,{})
    def do_POST(self):
        n=int(self.headers.get("Content-Length",0)); body=self.rfile.read(n)
        if self.path=="/input": EV.append(json.loads(body)); return self._j(200,{"ok":True})
        self._j(200,{"ok":True})
srv=http.server.ThreadingHTTPServer(("127.0.0.1",0),H); threading.Thread(target=srv.serve_forever,daemon=True).start()
U.Client.from_config=classmethod(lambda cls,path=None: cls("127.0.0.1",srv.server_address[1],"tok"))
l=importlib.machinery.SourceFileLoader("v",ROOT+"/ultron-phone-screen"); spec=importlib.util.spec_from_loader("v",l); m=importlib.util.module_from_spec(spec); l.exec_module(m)
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QTimer, QPointF, Qt, QPoint
from PyQt6.QtGui import QMouseEvent
frames=[0]; orig_update=m.Screen.update
def upd(self,*a):
    if getattr(self,"img",None) is not None and not self.img.isNull(): frames[0]+=1
    orig_update(self,*a)
m.Screen.update=upd
oexec=QApplication.exec
def run(self=None):
    def click():
        w=[x for x in QApplication.allWidgets() if x.__class__.__name__=="Screen"][0]
        pos=QPointF(w.width()/2,w.height()/2)
        for t in (QMouseEvent.Type.MouseButtonPress,QMouseEvent.Type.MouseButtonRelease):
            ev=QMouseEvent(t,pos,pos,Qt.MouseButton.LeftButton,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier); QApplication.sendEvent(w,ev)
    QTimer.singleShot(2500, click)
    QTimer.singleShot(4000, lambda: (print("FRAMES=%d EVENTS=%s" % (frames[0], json.dumps(EV))), QApplication.quit()))
    return oexec()
QApplication.exec=staticmethod(run)
print("rc", m.main())
