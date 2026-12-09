"""SECURITY page of the Sentinel app: lock-screen phone unlock (fingerprint) + the 8-digit rotating code.
Logic lives in ultronlink.secure (no GUI); this file is only widgets. Nothing secret is displayed here."""
import os, sys
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QMessageBox, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QCheckBox, QScrollArea, QFrame

_HERE = os.path.dirname(os.path.realpath(__file__))
for _p in (os.environ.get("ULTRON_LINK_DIR"), os.path.join(_HERE, "..", "ultron-link"), os.path.expanduser("~/src/ultron-link"), "/usr/share/ultron-link"):
    if _p and os.path.isdir(os.path.join(_p, "ultronlink")): sys.path.insert(0, _p); break
try: from ultronlink import secure as S, client as C
except ImportError: S = None


class SecurityPage(QWidget):
    def __init__(self, win, Panel, Btn, CY, GR, RD, AM):
        super().__init__(); self.win, self.S = win, S; self.col = dict(cy=CY, gr=GR, rd=RD, am=AM); self.enr = None; self.cancel = False
        outer = QVBoxLayout(self); outer.setContentsMargins(0, 0, 0, 0)
        from PyQt6.QtWidgets import QStackedWidget
        def lab(t, dim=True):
            w = QLabel(t); w.setWordWrap(True); w.setTextFormat(Qt.TextFormat.RichText)
            if dim: w.setObjectName("dim")
            return w
        def row(*btns):
            r = QHBoxLayout()
            for b in btns: r.addWidget(b)
            r.addStretch(1); return r
        def btn(t, kind, fn, h=38): b = Btn(t, kind, h); b.clicked.connect(fn); return b
        def page():
            sc = QScrollArea(); sc.setWidgetResizable(True); sc.setFrameShape(QFrame.Shape.NoFrame); host = QWidget(); L = QVBoxLayout(host); L.setSpacing(14); L.setContentsMargins(0, 0, 8, 0); sc.setWidget(host); return sc, L
        self.st = {}
        # sub-tab bar
        bar = QHBoxLayout(); self.tabs_b = []; self.stk = QStackedWidget()
        for i, name in enumerate(("PHONE UNLOCK", "CODES", "LINK", "WATCH + REMOTE")):
            b = Btn(name, "go" if i == 0 else "ghost", 38); b.clicked.connect(lambda _, i=i: self.show_tab(i)); bar.addWidget(b); self.tabs_b.append(b)
        bar.addStretch(1); outer.addLayout(bar); outer.addWidget(self.stk, 1)
        # --- tab 1: phone unlock
        sc, L = page(); self.stk.addWidget(sc)
        self.need = lab("", False); L.addWidget(self.need)
        p = Panel("PAIR THE PHONE'S KEY", GR); self.enr_txt = lab(""); p.lay.addWidget(self.enr_txt)
        self.sas = QLabel(""); self.sas.setAlignment(Qt.AlignmentFlag.AlignCenter); self.sas.setStyleSheet(f"color:{CY};font:700 34px 'Orbitron';padding:14px;border:1px solid {CY};border-radius:8px;"); self.sas.setVisible(False); p.lay.addWidget(self.sas)
        self.b_enr = btn("START ENROLLMENT", "go", self.do_enroll); self.b_match = btn("THEY MATCH: TRUST THIS KEY", "go", self.do_match); self.b_diff = btn("THEY DIFFER", "end", self.do_differ)
        self.b_match.setVisible(False); self.b_diff.setVisible(False); p.lay.addLayout(row(self.b_enr, self.b_match, self.b_diff)); L.addWidget(p)
        p = Panel("TEST (UNLOCKS NOTHING)", CY); self.test_txt = lab("Asks your phone for a fingerprint and checks the answer on this laptop."); p.lay.addWidget(self.test_txt)
        self.b_test = btn("RUN TEST", "go", self.do_test); self.b_rev = btn("REMOVE TRUSTED KEY", "end", self.do_revoke); p.lay.addLayout(row(self.b_test, self.b_rev)); L.addWidget(p)
        p = Panel("ON THE LOCK SCREEN: TYPE  phone", GR); p.lay.addWidget(lab("Type the word <b>phone</b> at the lock screen and confirm with your fingerprint. Password and 8-digit code keep working. The installer tests on a scratch setup first and restores the old one on any failure."))
        self.b_word = btn("ENABLE “phone” WORD", "go", self.do_word); self.b_word_off = btn("DISABLE", "end", self.do_word_off); p.lay.addLayout(row(self.b_word, self.b_word_off))
        self.cb_offer = QCheckBox("Also offer an unlock to my phone every time the screen locks"); self.cb_offer.toggled.connect(self.do_offer); p.lay.addWidget(self.cb_offer); L.addWidget(p); L.addStretch(1)
        # --- tab 2: 8-digit code
        sc, L = page(); self.stk.addWidget(sc)
        p = Panel("LOCK-SCREEN CODE (8 DIGITS, CHANGES EVERY 10 MIN)", CY); p.lay.addWidget(lab("A code in the phone app that changes every 10 minutes. The lock screen accepts it or your normal password. The secret is sent over the encrypted, pinned link; then tap ACCEPT in Sentinel > CODES on the phone (within 10 minutes)."))
        self.code_st = lab("", False); p.lay.addWidget(self.code_st)
        self.b_tsend = btn("CREATE SECRET AND SEND", "go", lambda: self.do_totp(False)); self.b_tnew = btn("NEW SECRET AND SEND", "ghost", lambda: self.do_totp(True)); self.b_ton = btn("ENABLE ON LOCK SCREEN", "go", self.do_totp_lock)
        self.b_toff = btn("DISABLE ON LOCK SCREEN", "end", self.do_totp_off); self.b_tdel = btn("DELETE SECRET", "end", self.do_totp_del)
        p.lay.addLayout(row(self.b_tsend, self.b_tnew)); p.lay.addLayout(row(self.b_ton, self.b_toff, self.b_tdel)); L.addWidget(p); L.addStretch(1)
        # --- tab 3: link health + setup
        sc, L = page(); self.stk.addWidget(sc)
        self._Btn = Btn
        p = Panel("LINK HEALTH", CY); self.health = lab("Checking...", False); p.lay.addWidget(self.health); p.lay.addLayout(row(btn("RECHECK", "ghost", self.refresh), btn("SET UP / RE-LINK PHONE", "go", self.open_wizard))); L.addWidget(p)
        p = Panel("RECENT UNLOCK ACTIVITY", CY); self.events = lab("Nothing yet.", True); p.lay.addWidget(self.events); L.addWidget(p)
        p = Panel("SET UP THIS LAPTOP", GR); p.lay.addWidget(lab("1 installs a few small programs owned by root (password prompt). 2 starts the background service that asks your phone to confirm."))
        self.b_help = btn("1  INSTALL HELPERS", "go", self.do_helpers); self.b_serv = btn("2  START SERVICE", "go", self.do_service); self.b_sstop = btn("STOP SERVICE", "end", self.do_sstop); p.lay.addLayout(row(self.b_help, self.b_serv, self.b_sstop)); L.addWidget(p); L.addStretch(1)
        # --- tab 4: watch the laptop on the phone
        sc, L = page(); self.stk.addWidget(sc)
        p = Panel("WATCH THIS LAPTOP ON YOUR PHONE", CY)
        p.lay.addWidget(lab("Shows the laptop camera on the phone, live. It is OFF until you allow it here. Every start needs your <b>fingerprint on the phone</b>, the laptop shows a notification while it runs, and it stops by itself after 10 minutes. Pictures go over the encrypted phone link and are never saved."))
        self.cb_view = QCheckBox("Allow viewing from the phone"); self.cb_view.toggled.connect(self.do_view_allow); p.lay.addWidget(self.cb_view)
        self.view_st = lab("", False); p.lay.addWidget(self.view_st)
        self.b_vstart = btn("START CAMERA ON PHONE", "go", self.do_view_start); self.b_vstop = btn("STOP", "end", self.do_view_stop); p.lay.addLayout(row(self.b_vstart, self.b_vstop)); L.addWidget(p)
        p = Panel("REMOTE DESKTOP (REPLACES ANYDESK)", GR)
        p.lay.addWidget(lab("Your phone sees this laptop's screen and controls the mouse and keyboard, from anywhere on your tailnet. Start it on the phone: Sentinel &gt; <b>REMOTE DESKTOP</b>. "
                            "Every session needs your <b>fingerprint on the phone</b>, this laptop shows a notice with a Stop button while it runs, and it ends after 60 min (15 min idle). "
                            "It cannot reach the login screen after a reboot: someone must be logged in."))
        self.cb_desk = QCheckBox("Allow remote desktop from the phone"); self.cb_desk.toggled.connect(self.do_desk_allow); p.lay.addWidget(self.cb_desk)
        self.cb_dlock = QCheckBox("Lock this laptop if a remote session drops (1 min to reconnect)"); self.cb_dlock.toggled.connect(self.do_desk_droplock); p.lay.addWidget(self.cb_dlock)
        self.desk_st = lab("", False); p.lay.addWidget(self.desk_st)
        self.b_dstop = btn("END SESSION", "end", self.do_desk_stop); self.b_dreset = btn("FORGET SCREEN PERMISSION", "ghost", self.do_desk_reset)
        p.lay.addLayout(row(self.b_dstop, self.b_dreset)); L.addWidget(p); L.addStretch(1)
        self._dtimer = QTimer(self); self._dtimer.timeout.connect(lambda: self.stk.currentIndex() == 3 and self.isVisible() and self._desk_refresh()); self._dtimer.start(3000)
        QTimer.singleShot(0, self.refresh); self.show_tab(int(os.environ.get("ULTRON_SEC_TAB", "0")))

    def show_tab(self, i):
        self.stk.setCurrentIndex(i)
        for k, b in enumerate(self.tabs_b): b.kind = "go" if k == i else "ghost"; b.update()

    # ----- helpers
    def _say(self, ok, m): self.win.say((m or "").strip().splitlines()[-1][:160] if m else ("Done." if ok else "Cancelled."), ok)
    def _is(self, k): return self.st.get(k)

    def refresh(self):
        if S is None: self.health.setText("The Sentinel helper package (ultronlink) was not found (set ULTRON_LINK_DIR to the ultron-link folder)."); return
        self.win.offload(S.status, self._got)

    def _got(self, st):
        if isinstance(st, Exception): self.health.setText("Could not read status: %s" % st); return
        self.st = st
        self.b_help.setEnabled(not st["helpers"]); self.b_serv.setEnabled(st["helpers"] and not st["service"])
        self.b_enr.setEnabled(st["helpers"] and st["service"] and self.enr is None); self.b_test.setEnabled(bool(st["key"])); self.b_rev.setEnabled(bool(st["key"]))
        self.b_word.setEnabled(bool(st["key"]) and st["pam_totp"] and not st["pam_unlock"]); self.b_ton.setEnabled(st["helpers"] and st["totp"] and not st["pam_totp"]); self.b_tnew.setEnabled(st["totp"])
        self.b_word_off.setEnabled(st["pam_unlock"]); self.b_toff.setEnabled(st["pam_totp"]); self.b_tdel.setEnabled(st["totp"] and not st["pam_totp"]); self.b_sstop.setEnabled(st["service"])
        self.b_tsend.setText("SEND SECRET AGAIN" if st["totp"] else "CREATE SECRET AND SEND")
        self.code_st.setText("Secret on this laptop: <b>%s</b> &nbsp; Lock screen: <b>%s</b>" % ("yes" if st["totp"] else "no", "on" if st["pam_totp"] else "off"))
        todo = [t for ok, t in ((st["helpers"], "install the helpers"), (st["service"], "start the service")) if not ok]
        self.need.setText(("<span style='color:%s'>Before enrolling: %s (LINK tab).</span>" % (self.col["am"], " and ".join(todo))) if todo else "")
        self.cb_offer.blockSignals(True); self.cb_offer.setChecked(st["offer"]); self.cb_offer.blockSignals(False)
        if self.enr is None: self.enr_txt.setText(("A phone key is trusted (%s). You can enroll again to replace it." % st["key"]) if st["key"] else "No key is trusted yet. Press START ENROLLMENT, then tap ACCEPT in Sentinel > CODES on the phone.")
        self._view_refresh(); self._desk_refresh()
        self.win.offload(self._health_work, self._health, key="sec-health")
        self.win.offload(S.recent_events, self._events, key="sec-events")

    def _health_work(self):
        rows = S.link_health()
        try:
            import re, uphone_devices as DV
            risky = [v["name"] for v in DV.rc_load().values() if re.search(r"unlock|approve|guest", v["name"] + " " + v["command"], re.I)]
            if risky: rows.append(("Old unlock commands the phone can run", "warn", "%s. The phone app asks for a fingerprint first, but they skip the signed-unlock check on this laptop." % ", ".join(risky[:4])))
        except Exception: pass
        return rows

    def _events(self, ev):
        if isinstance(ev, Exception) or not ev: self.events.setText("Nothing yet. Lock the screen or run the test and it shows up here."); return
        self.events.setText("<br>".join("<span style='opacity:.7'>%s</span> &nbsp; %s" % (t[5:], m.replace("<", "&lt;")) for t, m in ev))

    def _health(self, rows):
        if isinstance(rows, Exception): self.health.setText("Check failed: %s" % rows); return
        c = {"ok": self.col["gr"], "warn": self.col["am"], "bad": self.col["rd"]}; g = {"ok": "●", "warn": "○", "bad": "✖"}
        self.health.setText("<br>".join("<span style='color:%s'>%s</span> <b>%s</b> &nbsp; <span style='opacity:.8'>%s</span>" % (c[l], g[l], n, d) for n, l, d in rows))

    def do_helpers(self): self.win.say("Approve the password prompt...", True); self.win.offload(S.install_helpers, lambda r: (self._say(*r) if not isinstance(r, Exception) else self.win.say(str(r), False), self.refresh()))
    def do_service(self): self.win.offload(S.start_service, lambda r: (self._say(*r) if not isinstance(r, Exception) else self.win.say(str(r), False), self.refresh()))

    # ----- enrolment: no typing YES in a terminal
    def do_enroll(self):
        self.cancel = False; self.enr = {}; self.b_enr.setEnabled(False); self.enr_txt.setText("Waiting: on the phone open Sentinel > CODES and tap ACCEPT (5 minutes)...")
        def work():
            cl, me = S.enroll_request(); return S.enroll_wait(cl, me, lambda: self.cancel)
        def done(r):
            if isinstance(r, Exception): self.enr = None; self.enr_txt.setText(str(r)); self.refresh(); return
            self.enr = r; self.sas.setText(r["sas"]); self.sas.setVisible(True); self.b_match.setVisible(True); self.b_diff.setVisible(True)
            self.enr_txt.setText("The phone shows the same three groups. Do they match <b>exactly</b>? (key kept in: %s)" % r["hw"])
        self.win.offload(work, done)

    def _end_enroll(self, msg): self.enr = None; self.sas.setVisible(False); self.b_match.setVisible(False); self.b_diff.setVisible(False); self.enr_txt.setText(msg); self.refresh()
    def do_match(self):
        e = self.enr; self.b_match.setEnabled(False); self.enr_txt.setText("Approve the password prompt...")
        self.win.offload(lambda: S.enroll_install(e), lambda r: (self._end_enroll("Key trusted. Run the test next." if (not isinstance(r, Exception) and r[0]) else "The password step did not complete. Nothing was changed."), self.b_match.setEnabled(True)))
    def do_differ(self): self._end_enroll("Not trusted. Nothing was installed. If the groups really differed, tell the developer: that should never happen.")

    def do_test(self):
        self.test_txt.setText("Check your phone and confirm with your fingerprint (35 s)..."); self.b_test.setEnabled(False)
        def done(r):
            ok, m = (False, str(r)) if isinstance(r, Exception) else r
            self.test_txt.setText(f"<span style='color:{self.col['gr'] if ok else self.col['rd']}'>{m}</span>"); self.refresh()
        self.win.offload(S.run_test, done)

    def do_revoke(self): self.win.offload(S.revoke, lambda r: (self._say(*r) if not isinstance(r, Exception) else None, self.refresh()))
    def do_word(self): self.win.say("Approve the password prompt...", True); self.win.offload(S.enable_lock_word, lambda r: (self._say(*r) if not isinstance(r, Exception) else self.win.say(str(r), False), self.refresh()))
    def open_wizard(self):
        import uphone_wizard as W
        self.wiz = W.Wizard(self.win, self._Btn); self.wiz.show()

    def _view_refresh(self):
        try: from ultronlink import view as V
        except ImportError: return
        on, live = V.enabled(), bool(V.worker_pid())
        self.cb_view.blockSignals(True); self.cb_view.setChecked(on); self.cb_view.blockSignals(False)
        self.b_vstart.setEnabled(on and not live and bool(self.st.get("key"))); self.b_vstop.setEnabled(live)
        self.view_st.setText("<span style='color:%s'>%s</span>" % (self.col["rd"] if live else self.col["gr"] if on else self.col["am"],
            "LIVE: the phone is watching the laptop camera." if live else ("Allowed. Press START and confirm with your fingerprint on the phone." if on else "Off.")) + ("" if self.st.get("key") else "  Enroll the phone key first (PHONE UNLOCK)."))

    def _desk_refresh(self):
        try: from ultronlink import desk as DK, desk_portal as DP
        except ImportError: self.desk_st.setText("Remote desktop module not found."); return
        on, live = DK.enabled(), bool(DK.worker_pid()); tok = os.path.exists(DP.TOKEN_FILE)
        self.cb_desk.blockSignals(True); self.cb_desk.setChecked(on); self.cb_desk.blockSignals(False)
        self.cb_dlock.blockSignals(True); self.cb_dlock.setChecked(DK.lock_on_drop()); self.cb_dlock.setEnabled(on); self.cb_dlock.blockSignals(False)
        self.b_dstop.setEnabled(live); self.b_dreset.setEnabled(tok and not live)
        last = ""
        try:
            ev = [l.split("\t", 1) for l in open(DK.EVENTS).read().splitlines()[-200:] if "\tdesk: " in l]
            if ev: last = "<br><span style='opacity:.7'>Last: %s &nbsp; %s</span>" % (ev[-1][0][5:16], ev[-1][1][6:].replace("<", "&lt;"))
        except OSError: pass
        txt = ("LIVE: your phone is controlling this laptop." if live else ("Allowed." + ("" if tok else " The first session asks once at this laptop: tick remember and click Allow.")) if on else "Off.")
        self.desk_st.setText("<span style='color:%s'>%s</span>%s" % (self.col["rd"] if live else self.col["gr"] if on else self.col["am"], txt, last))

    def do_desk_allow(self, on):
        from ultronlink import desk as DK
        DK.set_enabled(on); self._desk_refresh(); self.win.say("Remote desktop " + ("allowed." if on else "switched off."), True)

    def do_desk_droplock(self, on):
        from ultronlink import desk as DK
        DK.set_lock_on_drop(on); self._desk_refresh(); self.win.say("Lock on drop " + ("on." if on else "off."), True)

    def do_desk_stop(self):
        from ultronlink import desk as DK
        DK.stop(); QTimer.singleShot(1200, self._desk_refresh); self.win.say("Remote session ended.", True)

    def do_desk_reset(self):
        from ultronlink import desk_portal as DP
        if not self._ask("Forget the screen permission?", "The next remote session will ask again at this laptop (someone must click Allow there). Use this if you want to choose a different screen or revoke access."): return
        try: os.remove(DP.TOKEN_FILE)
        except OSError: pass
        self._desk_refresh(); self.win.say("Permission forgotten.", True)

    def do_view_allow(self, on):
        from ultronlink import view as V
        V.set_enabled(on); self._view_refresh()

    def do_view_start(self):
        from ultronlink import view as V
        self.view_st.setText("Open the phone: confirm with your fingerprint (35 s)..."); self.b_vstart.setEnabled(False)
        def done(r):
            ok, m = (False, str(r)) if isinstance(r, Exception) else r
            self.win.say(m, ok); self._view_refresh()
            QTimer.singleShot(2500, self._view_refresh)
        self.win.offload(lambda: V.start("camera"), done)

    def do_view_stop(self):
        from ultronlink import view as V
        V.stop(); QTimer.singleShot(800, self._view_refresh); self.win.say("Stopped.", True)

    def _ask(self, title, text): return QMessageBox.question(self, title, text) == QMessageBox.StandardButton.Yes
    def _after(self, r): (self._say(*r) if not isinstance(r, Exception) else self.win.say(str(r), False)); self.refresh()
    def do_word_off(self):
        if self._ask("Turn off the “phone” word?", "The lock screen goes back to password and 8-digit code."): self.win.say("Approve the password prompt...", True); self.win.offload(S.disable_lock_word, self._after)
    def do_totp_off(self):
        extra = "\n\nThe “phone” word is turned off first (the stock lock-screen file is restored)." if self.st.get("pam_unlock") else ""
        if self._ask("Turn off the 8-digit code?", "The lock screen goes back to your password only." + extra): self.win.say("Approve the password prompt...", True); self.win.offload(S.disable_totp_lock, self._after)
    def do_totp_del(self):
        if self._ask("Delete the secret?", "The code in the phone app stops working. The password is unaffected."): self.win.offload(S.delete_totp_secret, self._after)
    def do_sstop(self):
        if self._ask("Stop the unlock service?", "The “phone” word will refuse until it is started again."): self.win.offload(S.stop_service, self._after)
    def do_offer(self, on): S.set_offer(on); self.refresh()
    def do_totp(self, rotate): self.win.offload(lambda: S.send_totp(rotate), lambda r: (self._say(*r) if not isinstance(r, Exception) else self.win.say(str(r), False), self.refresh()))
    def do_totp_lock(self): self.win.say("Approve the password prompt...", True); self.win.offload(S.enable_totp_lock, lambda r: (self._say(*r) if not isinstance(r, Exception) else self.win.say(str(r), False), self.refresh()))
