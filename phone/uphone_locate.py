"""Live-location helpers (anti-theft): the phone's fix over the secure link, and the laptop's own position
(nearby Wi-Fi networks + IP, sent to the free BeaconDB geolocation service: the user approved this on 2026-12-01).
No account data is sent; generic User-Agent. Pure helpers, no GUI."""
import json, subprocess, time, urllib.request

BEACONDB = "https://api.beacondb.net/v1/geolocate"

def wifi_aps(timeout=8):
    """[{macAddress, signalStrength}] from the last NetworkManager scan (no rescan: works without extra rights)."""
    try: out = subprocess.run(["nmcli", "-t", "-f", "BSSID,SIGNAL", "dev", "wifi", "list", "--rescan", "no"], capture_output=True, text=True, timeout=timeout).stdout
    except Exception: return []
    aps = []
    for ln in out.splitlines():
        parts = ln.replace("\\:", "\x00").split(":")
        if len(parts) != 2: continue
        mac, sig = parts[0].replace("\x00", ":"), parts[1]
        if len(mac) == 17 and sig.isdigit(): aps.append({"macAddress": mac.lower(), "signalStrength": int(sig) // 2 - 100})
    return aps[:20]

def laptop_fix(timeout=10):
    """-> {"lat","lon","acc","src"} or None. Wi-Fi when >=2 networks are visible, otherwise the IP address alone."""
    aps = wifi_aps(); body = {"considerIp": True}
    if len(aps) >= 2: body["wifiAccessPoints"] = aps
    try:
        req = urllib.request.Request(BEACONDB, json.dumps(body).encode(), {"Content-Type": "application/json", "User-Agent": "ultron-locate/1"})
        j = json.load(urllib.request.urlopen(req, timeout=timeout))
        loc = j["location"]; return {"lat": float(loc["lat"]), "lon": float(loc["lng"]), "acc": float(j.get("accuracy", 0)), "src": "wifi" if ("wifiAccessPoints" in body and float(j.get("accuracy", 1e9)) < 2000) else "ip"}
    except Exception: return None

def map_url(lat, lon): return "https://www.openstreetmap.org/?mlat=%.6f&mlon=%.6f#map=17/%.6f/%.6f" % (lat, lon, lat, lon)

def phone_fix(client):
    """-> dict from the phone: fix (or None), age_s, lost, battery, background"""
    return client.location()

def age_text(s):
    if s is None or s < 0: return "no fix yet"
    return "%ds ago" % s if s < 90 else "%dm ago" % (s // 60) if s < 5400 else "%dh ago" % (s // 3600)

import os
TRAIL_FILE = os.path.expanduser("~/.local/share/ultron/phone-trail.jsonl")

def sync_trail(client):
    """Pull new trail points from the phone and append them to a laptop copy (so a trail survives even if the phone is wiped). -> number of new points"""
    last = 0
    try:
        with open(TRAIL_FILE) as f:
            for ln in f: last = max(last, json.loads(ln).get("t", 0))
    except (OSError, ValueError): pass
    pts = client.trail(last)
    if not pts: return 0
    os.makedirs(os.path.dirname(TRAIL_FILE), exist_ok=True)
    fd = os.open(TRAIL_FILE, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    with os.fdopen(fd, "a") as f:
        for p in pts: f.write(json.dumps(p) + "\n")
    return len(pts)

def on_link_up(client, notify):
    """Run in a thread when the phone appears: push our position; if the phone is in Lost mode, save its trail and tell the user where it is."""
    try:
        f = laptop_fix()
        if f: client.push_peer_location(f["lat"], f["lon"], f["acc"], f["src"])
    except Exception: pass
    try:
        r = client.location(); fx = r.get("fix")
        if r.get("lost"):
            n = sync_trail(client)
            if fx: notify("Phone is in LOST MODE and online", "%s (+-%dm, %s)  battery %s%%  %d new trail points" % (map_url(fx["lat"], fx["lon"]), fx["acc"], age_text(r.get("age_s")), r.get("battery"), n))
    except Exception: pass
