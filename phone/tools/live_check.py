#!/usr/bin/env python3
"""Sentinel live feature check against the REAL paired phone. Read-only by default.
  --mild : also ping, push clipboard and share a short text (all tagged 'Sentinel test').
Never rings, dials, texts, locks or unpairs. Prints PASS / FAIL / SKIP per feature."""
import json, os, subprocess, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import uphone_core as C
MILD = "--mild" in sys.argv
res = []
def rec(name, ok, detail=""): res.append((name, ok, detail)); print(f"{'PASS' if ok is True else ('SKIP' if ok is None else 'FAIL')}  {name:26s} {detail}"[:160])
def bus_prop(path, iface, prop):
    rc, o = C.sh(["busctl", "--user", "--json=short", "get-property", "org.kde.kdeconnect", C.OBJ + path, iface, prop], 4)
    return json.loads(o)["data"] if rc == 0 else None
def chk(name, fn):
    try: fn()
    except Exception as e: rec(name, False, f"{type(e).__name__}: {e}")

# ---------- KDE Connect side ----------
chk("phone reachable", lambda: rec("phone reachable", C.reachable(), C.DEV))
loaded = bus_prop("", "org.kde.kdeconnect.device", "loadedPlugins") or []   # not a property on all versions; fall back below
if not loaded:
    rc, o = C.sh(["qdbus6", "org.kde.kdeconnect", C.OBJ, "org.kde.kdeconnect.device.loadedPlugins"], 4); loaded = o.split() if rc == 0 else []
need = ["battery", "clipboard", "connectivity_report", "findmyphone", "mprisremote", "mpriscontrol", "notifications", "ping", "remotekeyboard",
        "remotecontrol", "mousepad", "presenter", "runcommand", "sftp", "share", "sms", "contacts", "systemvolume", "telephony", "digitizer"]
miss = [n for n in need if "kdeconnect_" + n not in loaded]
rec("laptop plugins loaded", not miss, f"{len(loaded)} loaded" + (f", missing {miss}" if miss else ""))
def _bat():
    b = C.get_battery(); rec("battery", bool(b) and b.get("charge", -1) >= 0, C.battery_text(b) if b else "no data")
chk("battery", _bat)
def _conn():
    c = C.get_connectivity(); rec("connectivity (signal)", c is not None, str(c))
chk("connectivity (signal)", _conn)
def _notif():
    n = C.active_notifications(); rec("notifications list", isinstance(n, list), f"{len(n)} active")
chk("notifications list", _notif)
def _sms():
    rc, o = C.request_threads(); rec("SMS threads request", rc == 0, o.strip()[:60])
chk("SMS threads request", _sms)
def _contacts():
    vc = C.VCARDS; n = len([f for f in os.listdir(vc) if f.endswith(".vcf")]) if os.path.isdir(vc) else 0; rec("contacts synced", n > 0, f"{n} vcards")
chk("contacts synced", _contacts)
def _media():
    pl = bus_prop("/mprisremote", C.MIF, "playerList"); rec("media players (phone)", pl is not None, f"players={pl}")
chk("media players (phone)", _media)
def _kbd():
    st = bus_prop("/remotekeyboard", "org.kde.kdeconnect.device.remotekeyboard", "remoteState"); rec("remote keyboard ready", st is True, f"remoteState={st}")
chk("remote keyboard ready", _kbd)
def _sftp():
    st = C.storage_state(); rec("phone storage (sftp)", st is not None, str(st)[:80])
chk("phone storage (sftp)", _sftp)
def _rc():
    cmds = json.loads(open(os.path.expanduser(f"~/.config/kdeconnect/{C.DEV}/kdeconnect_runcommand/config")).read().split("commands=", 1)[1].strip().strip('"').replace('\\"', '"')) if False else None
    rc, o = C.sh(["grep", "-c", "command", os.path.expanduser(f"~/.config/kdeconnect/{C.DEV}/kdeconnect_runcommand/config")], 3)
    rec("run commands offered", rc == 0, "config present")
chk("run commands offered", _rc)
vol = bus_prop("/systemvolume", "org.kde.kdeconnect.device.systemvolume", "sinks") if False else None
rec("find phone (ring)", None, "skipped at night: press FIND PHONE yourself")

# ---------- Sentinel link (token API) ----------
cl = C.sentinellink()
if not cl: rec("Sentinel link configured", False, "no ~/.config/ultron-phone/ultronlink.json")
else:
    def _caps(): c = cl.caps(); rec("link /caps", bool(c.get("endpoints")), f"v{c.get('v')}, {len(c.get('endpoints') or [])} endpoints, build {c.get('build', '?')}")
    chk("link /caps", _caps)
    def _status(): s = cl.status(); rec("link /status", isinstance(s, dict), f"call={s.get('call')}")
    chk("link /status", _status)
    def _sims(): s = cl.sims(); s = s[0] if isinstance(s, tuple) else s; rec("dual SIM list", isinstance(s, list) and len(s) > 0, f"{len(s)} sims")
    chk("dual SIM list", _sims)
    def _calls(): c = cl.calls(3); rec("call log read", isinstance(c, list), f"{len(c)} recent")
    chk("call log read", _calls)
    def _ring(): r = cl.ringer(); rec("ringer mode read", r is not None, str(r)[:60])
    chk("ringer mode read", _ring)
    def _pol(): p = cl.policy(); rec("phone policy read", isinstance(p, dict), f"master={p.get('master')}")
    chk("phone policy read", _pol)
    def _sec(): s = cl.security(); rec("security status", isinstance(s, dict), json.dumps({k: s.get(k) for k in list(s)[:4]})[:90])
    chk("security status", _sec)
    def _loc(): l = cl.location(); fx = (l or {}).get("fix") or {}; rec("location", "lat" in fx, f"{fx.get('prov')} acc {round(fx.get('acc') or 0)} m, age {l.get('age_s')} s")
    chk("location", _loc)
    def _med(): m = cl.media(); rec("screen/camera share state", isinstance(m, dict), json.dumps(m)[:80])
    chk("screen/camera share state", _med)
    rec("lock phone", None, "not run (would lock; device admin is off on the phone)")
    rec("dial / SMS send", None, "never run by the checker")

# ---------- laptop services ----------
for u in ("sentinel-linkd", "sentinel-share-watch", "knight-lock-watch", "bt-call-relay"):
    rc, o = C.sh(["systemctl", "--user", "is-active", u], 3); rec(f"service {u}", o.strip() == "active", o.strip())

if MILD:
    chk("ping", lambda: rec("ping", *C.ping("Sentinel test ping (you can ignore this)")))
    def _clip():
        rc, o = C.sh(["kdeconnect-cli", "-d", C.DEV, "--send-clipboard"], 6); rec("clipboard push", rc == 0, o.strip()[:60])
    chk("clipboard push", _clip)
    def _txt():
        r = C.share_text("Sentinel test: shared text"); rec("share text", bool(r[0]) if isinstance(r, tuple) else bool(r), str(r)[:60])
    chk("share text", _txt)

f = [r for r in res if r[1] is False]; print(f"\n{sum(1 for r in res if r[1] is True)} pass, {len(f)} fail, {sum(1 for r in res if r[1] is None)} skipped")
sys.exit(1 if f else 0)
