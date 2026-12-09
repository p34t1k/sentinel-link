"""First-run / re-link wizard: pick the phone, pair it, receive the link token, verify it over the pinned encrypted link, save. No terminal."""
import os, sys
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QLineEdit, QStackedWidget, QWidget
import uphone_security as US          # also puts the ultronlink package on sys.path
try: from ultronlink import setup as SU
except ImportError: SU = None


class Wizard(QDialog):
    def __init__(self, win, Btn):
        super().__init__(win); self.win = win; self.setWindowTitle("Set up Sentinel"); self.setMinimumSize(560, 420); self.cancel = False; self.phone = None
        self.setStyleSheet("QDialog{background:#07121f;} QLabel{color:#dcd9ff;} QLabel#dim{color:#8b88ad;} QListWidget,QLineEdit{background:#0b1c2e;color:#e6f6ff;border:1px solid #1d4d6b;border-radius:6px;padding:6px;} QListWidget::item:selected{background:#1d6f8f;}")
        L = QVBoxLayout(self); self.stk = QStackedWidget(); L.addWidget(self.stk, 1)
        def lab(t, dim=False):
            w = QLabel(t); w.setWordWrap(True); w.setTextFormat(Qt.TextFormat.RichText)
            if dim: w.setObjectName("dim")
            return w
        # 1 choose phone
        p = QWidget(); v = QVBoxLayout(p); v.addWidget(lab("<b>Step 1 of 2: choose your phone</b>")); v.addWidget(lab("It must run the Sentinel app and be reachable (same network or tailnet).", True))
        self.lst = QListWidget(); v.addWidget(self.lst, 1); self.msg1 = lab("", True); v.addWidget(self.msg1)
        r = QHBoxLayout(); self.b_ref = Btn("REFRESH", "ghost", 38); self.b_pair = Btn("PAIR", "go", 38); self.b_next = Btn("NEXT", "go", 38); self.b_ref.clicked.connect(self.refresh); self.b_pair.clicked.connect(self.do_pair); self.b_next.clicked.connect(self.to_link)
        for b in (self.b_ref, self.b_pair): r.addWidget(b)
        r.addStretch(1); r.addWidget(self.b_next); v.addLayout(r); self.stk.addWidget(p)
        self.lst.currentRowChanged.connect(self._sel)
        # 2 link
        p = QWidget(); v = QVBoxLayout(p); v.addWidget(lab("<b>Step 2 of 2: link</b>"))
        v.addWidget(lab("Phone address (tailnet or LAN):")); self.host = QLineEdit(); self.host.setPlaceholderText("100.x.y.z"); v.addWidget(self.host)
        self.how = lab("", True); v.addWidget(self.how); self.msg2 = lab(""); v.addWidget(self.msg2); v.addStretch(1)
        r = QHBoxLayout(); self.b_go = Btn("START", "go", 38); self.b_go.clicked.connect(self.do_link); b_back = Btn("BACK", "ghost", 38); b_back.clicked.connect(lambda: self.stk.setCurrentIndex(0))
        r.addWidget(b_back); r.addStretch(1); r.addWidget(self.b_go); v.addLayout(r); self.stk.addWidget(p)
        self.devs = []; self.refresh()

    def done(self, r): self.cancel = True; super().done(r)

    def refresh(self):
        if SU is None: self.msg1.setText("The Sentinel helper package (ultronlink) was not found."); return
        self.win.offload(SU.list_phones, self._got_phones)

    def _got_phones(self, devs):
        if isinstance(devs, Exception): devs = []
        self.devs = devs; self.lst.clear()
        for d in devs: self.lst.addItem("%s   (%s)" % (d["name"], "paired, online" if d["paired"] and d["reachable"] else "paired, offline" if d["paired"] else "not paired"))
        self.msg1.setText("" if devs else "No devices found. Open KDE Connect on the phone, on the same network, then REFRESH.")
        if devs: self.lst.setCurrentRow(0)
        self._sel(self.lst.currentRow())

    def _sel(self, i):
        d = self.devs[i] if 0 <= i < len(self.devs) else None; self.phone = d
        self.b_pair.setEnabled(bool(d and not d["paired"])); self.b_next.setEnabled(bool(d and d["paired"] and d["reachable"]))

    def do_pair(self):
        d = self.phone; self.msg1.setText("Pairing request sent: accept it on the phone.")
        self.win.offload(lambda: SU.pair(d["id"]), lambda r: QTimer_single(3000, self.refresh))

    def to_link(self):
        d = self.phone; self.host.setText(SU.guess_host(d["host"], d["name"]))
        self.how.setText("Open the <b>Sentinel</b> app on the phone and keep it on screen. A first laptop receives the link token by itself. A second laptop: on the phone open <b>DEVICES</b>, pick this laptop, tap <b>Send link token</b> and use your fingerprint.")
        self.msg2.setText(""); self.b_go.setEnabled(True); self.stk.setCurrentIndex(1)

    def do_link(self):
        d = self.phone; host = self.host.text().strip(); self.cancel = False; self.b_go.setEnabled(False); self.msg2.setText("Waiting for the phone (up to 3 minutes)...")
        def work():
            tok = SU.wait_token(lambda: self.cancel)
            if not tok: return False, "No token arrived. Check the phone is unlocked with Sentinel open, then try again."
            return SU.save(host, d["id"], tok)
        def done(r):
            ok, m = (False, str(r)) if isinstance(r, Exception) else r
            self.msg2.setText(("<span style='color:#4fe3b0'>%s You can close this window.</span>" % m) if ok else "<span style='color:#ff7a6a'>%s</span>" % m); self.b_go.setEnabled(not ok)
            if ok: self.win.say("Phone linked.", True); getattr(self.win, "secure_page", None) and self.win.secure_page.refresh()
        self.win.offload(work, done)


def QTimer_single(ms, fn):
    from PyQt6.QtCore import QTimer; QTimer.singleShot(ms, fn)
