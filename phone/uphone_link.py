"""Link health + call-aware context (laptop, no Qt). Pure state machine + small probes.
Never logs numbers, names or the token. State file: ~/.cache/ultron-phone/link_state.json (atomic)."""
import json, os, subprocess, time

def classify_path(ts_json, ip):
    """tailscale status --json dict + peer tailnet IP -> 'direct' | 'relay' | 'offline' | 'unknown'."""
    try:
        for p in (ts_json.get("Peer") or {}).values():
            if ip in (p.get("TailscaleIPs") or []):
                if not p.get("Online"): return "offline"
                return "direct" if p.get("CurAddr") else ("relay" if p.get("Relay") else "unknown")
    except AttributeError: pass
    return "unknown"

class LinkMachine:
    """feed(sample) -> list of events. sample: {ul: bool, kde: bool, call: str, path: str, ms: float|None}
    events: ('link_up'|'link_down', None) after 2 consecutive samples (debounce), ('call', 'idle->ringing' etc), ('path', new)."""
    def __init__(self): self.up = None; self._pending = None; self._n = 0; self.call = "idle"; self.path = None
    def feed(self, s):
        ev = []; now_up = bool(s.get("ul") or s.get("kde"))
        if self.up is None: self.up = now_up
        elif now_up != self.up:
            if self._pending == now_up: self._n += 1
            else: self._pending, self._n = now_up, 1
            if self._n >= 2: self.up, self._pending, self._n = now_up, None, 0; ev.append(("link_up" if now_up else "link_down", None))
        else: self._pending, self._n = None, 0
        c = s.get("call") if s.get("ul") else None
        if c in ("idle", "ringing", "offhook") and c != self.call: ev.append(("call", f"{self.call}->{c}")); self.call = c
        p = s.get("path")
        if p and p != "unknown" and p != self.path:
            if self.path is not None: ev.append(("path", p))
            self.path = p
        return ev

class Ducker:
    """Pauses only the players that were Playing when a call starts; resumes exactly those when it ends."""
    def __init__(self, list_playing, pause, play): self.lp, self.pause, self.play, self.held = list_playing, pause, play, []
    def on_call(self, old, new):
        if old == "idle" and new in ("ringing", "offhook") and not self.held:
            self.held = list(self.lp()); [self.pause(p) for p in self.held]
        elif new == "idle" and self.held: h, self.held = self.held, []; [self.play(p) for p in h]

def _busctl(*a):
    try: r = subprocess.run(["busctl", "--user", *a], capture_output=True, text=True, timeout=3); return r.returncode, r.stdout
    except (OSError, subprocess.TimeoutExpired): return 1, ""
def mpris_playing():
    rc, o = _busctl("list", "--no-legend"); out = []
    for ln in o.splitlines():
        n = ln.split()[0] if ln.split() else ""
        if n.startswith("org.mpris.MediaPlayer2.") and "kdeconnect" not in n:
            rc, v = _busctl("get-property", n, "/org/mpris/MediaPlayer2", "org.mpris.MediaPlayer2.Player", "PlaybackStatus")
            if rc == 0 and '"Playing"' in v: out.append(n)
    return out
def mpris_do(name, what): _busctl("call", name, "/org/mpris/MediaPlayer2", "org.mpris.MediaPlayer2.Player", what)

def write_state(path, d):
    tmp = path + ".tmp"
    with open(tmp, "w") as f: json.dump(d, f)
    os.replace(tmp, path)

def read_state(path, now=None, max_age=20):
    try: d = json.load(open(path))
    except (OSError, ValueError): return None
    return d if isinstance(d, dict) and (now or time.time()) - d.get("t", 0) <= max_age else None

def chip_for(st):
    """link_state dict (or None when missing/stale) -> (text, level) for the CALLS chip, or None to use the legacy text."""
    if not st: return None
    if not st.get("ul"): return ("CALLS: SENTINEL DOWN", "warn")
    path = {"direct": "DIRECT", "relay": "RELAY"}.get(st.get("path"), "")
    ms = st.get("ms"); extra = " · ".join(x for x in (path, f"{int(ms)}ms" if isinstance(ms, (int, float)) else "") if x)
    return ("CALLS: SENTINEL" + (" · " + extra if extra else ""), "warn" if st.get("path") == "relay" and isinstance(ms, (int, float)) and ms > 400 else "ok")

import re
def event_message(kind, arg=None):
    """(title, body) for a desktop notification, or None for events not worth interrupting for."""
    if kind == "link_down": return ("Phone link lost", "Trying to reconnect. Calls from the laptop may fail until it is back.")
    if kind == "link_up": return ("Phone link restored", "")
    if kind == "path" and arg == "direct": return ("Phone link: direct path", "Faster route over Tailscale.")
    return None

class Throttle:
    def __init__(self, gap=60): self.gap, self.last = gap, {}
    def ok(self, key, now=None):
        now = time.time() if now is None else now
        if now - self.last.get(key, -1e9) < self.gap: return False
        self.last[key] = now; return True

def unknown_caller(notifs, name_of):
    """notifs: iterable of {title,text}; name_of(number)->name|None. True = a ringing call from a number not in contacts,
    False = known caller, None = no number found (withheld/unknown format: do not guess)."""
    for n in reversed(list(notifs)):
        blob = f'{n.get("title", "")} {n.get("text", "")}'
        if not re.search(r"incoming|ringing|calling", blob, re.I): continue
        m = re.search(r"\+?\d[\d ()\-.]{5,}\d", blob)
        if not m: return None
        return not bool(name_of(m.group(0)))
    return None

def greeting(down_secs, hour):
    """Short welcome when the phone link returns after a long gap (>10 min); None otherwise. No names, numbers or private data."""
    if down_secs is None or down_secs < 600 or hour < 5: return None      # quiet hours 00-05
    part = "Good morning" if 5 <= hour < 12 else "Good afternoon" if 12 <= hour < 18 else "Good evening"
    return f"{part}. Your phone is back in range."

def parse_events(text):
    """link_events.log text -> [(epoch, kind, arg)]; bad lines skipped."""
    out = []
    for ln in (text or "").splitlines():
        p = ln.split(" ", 3)
        if len(p) < 3: continue
        try: t = time.mktime(time.strptime(p[0] + " " + p[1], "%Y-%m-%d %H:%M:%S"))
        except ValueError: continue
        out.append((t, p[2], p[3] if len(p) > 3 else ""))
    return out

def history_summary(events, now, window=86400):
    """-> {'uptime_pct': float|None, 'drops': int, 'recent': [str]} over the last `window` seconds. The link is assumed up at the first event."""
    ev = [e for e in events if e[0] <= now]
    if not ev: return {"uptime_pct": None, "drops": 0, "recent": []}
    start = max(ev[0][0], now - window); span = now - start
    up, since, down_total, drops = True, start, 0.0, 0
    for t, k, _ in ev:
        if k not in ("link_down", "link_up"): continue
        if t < start: up = (k == "link_up"); continue
        if k == "link_down" and up: up, since = False, t; drops += 1
        elif k == "link_up" and not up: down_total += t - since; up = True
    if not up: down_total += now - since
    pct = 100.0 if span <= 0 else max(0.0, 100.0 * (1 - down_total / span))
    names = {"link_down": "link lost", "link_up": "link restored", "start": "monitor started", "path": "path"}
    rec = []
    for t, k, a in ev[-5:][::-1]:
        if k == "call": continue
        rec.append(time.strftime("%H:%M", time.localtime(t)) + " " + names.get(k, k) + (" -> " + a if k == "path" and a else ""))
    return {"uptime_pct": round(pct, 1), "drops": drops, "recent": rec}

def history_tooltip(summary):
    if summary["uptime_pct"] is None: return "No link history yet."
    return f"Link, last 24 h: {summary['uptime_pct']}% up, {summary['drops']} drop{'s' if summary['drops'] != 1 else ''}\n" + "\n".join(summary["recent"])
