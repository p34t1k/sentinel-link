"""uphone_extras: phone photos (over the KDE Connect SFTP mount) and open-a-link-on-the-phone. No ADB / scrcpy anywhere (security decision 2026-11-27).
Honours ULTRON_PHONE_DRYRUN=1. Never logs file names, numbers or tokens."""
import time, os, re, shutil, subprocess, time, glob
import uphone_core as C

PKG_RE = re.compile(r"^[A-Za-z][\w]*(\.[\w]+)+$")
IMG_EXT = (".jpg", ".jpeg", ".png", ".webp", ".heic", ".gif")

# ---------------- photos ----------------
def mount_point():
    """mount the phone (SFTP) if needed and return the mount point, else None. -> (path|None, message)"""
    if C.DRYRUN: return None, "dry run"
    st = C.storage_state()
    if st == "offline": return None, "Phone is offline or its file-sharing plugin is off."
    if st == "unmounted":
        rc, o = C.sh(["busctl", "--user", "call", "org.kde.kdeconnect", f"{C.OBJ}/sftp", C.SFTP, "mountAndWait"], 30)
        if rc != 0 or C.parse_busctl_value(o) is not True: return None, "Could not mount the phone storage. Check the file permission on the phone."
    rc, o = C.sh(["busctl", "--user", "call", "org.kde.kdeconnect", f"{C.OBJ}/sftp", C.SFTP, "mountPoint"], 5)
    mp = C.parse_busctl_value(o) if rc == 0 else None
    return (mp, "ok") if mp and os.path.isdir(mp) else (None, "Mounted, but the mount point is not ready yet.")

def find_dcim(root, depth=3):
    """locate DCIM/Camera (or DCIM) under a mount root, searching a few levels deep"""
    best = None
    for d in range(depth + 1):
        for p in glob.glob(os.path.join(root, *(["*"] * d), "DCIM")):
            if os.path.isdir(p): best = best or p
            cam = os.path.join(p, "Camera")
            if os.path.isdir(cam): return cam
        if best: return best
    return best

def list_photos(folder, limit=60):
    """-> [{'path','name','mtime'}] newest first, images only; symlinks and non-files skipped"""
    out = []
    try:
        for e in os.scandir(folder):
            try:
                if e.is_file(follow_symlinks=False) and e.name.lower().endswith(IMG_EXT) and not e.name.startswith("."):
                    out.append({"path": e.path, "name": e.name, "mtime": e.stat(follow_symlinks=False).st_mtime})
            except OSError: continue
    except OSError: return []
    return sorted(out, key=lambda x: -x["mtime"])[:limit]

def photos():
    """-> (ok, [photos] | message)"""
    mp, msg = mount_point()
    if not mp: return False, msg
    d = find_dcim(mp)
    for _ in range(4):                       # a freshly made mount lists its folders a moment later
        if d: break
        time.sleep(1.0); d = find_dcim(mp)
    if not d: return False, "No DCIM folder found on the phone storage (is the phone unlocked and storage permission granted?)."
    return True, list_photos(d)

PHOTO_DIR = os.path.expanduser("~/Pictures/Phone")
def photo_save(path, dest=None):
    """copy a phone photo to the laptop (never overwrites). path must be an existing image file."""
    dest = dest or PHOTO_DIR
    if not path or not os.path.isfile(path) or not path.lower().endswith(IMG_EXT): return False, "Not a photo."
    os.makedirs(dest, exist_ok=True); base = re.sub(r"[^\w.\- ]", "_", os.path.basename(path)); out = os.path.join(dest, base); n = 1
    while os.path.exists(out): root, ext = os.path.splitext(base); out = os.path.join(dest, f"{root}-{n}{ext}"); n += 1
    shutil.copy2(path, out); return True, "Saved to " + out.replace(os.path.expanduser("~"), "~")

# ---------------- open a link on the phone ----------------
def valid_url(url):
    u = (url or "").strip()
    return u if re.fullmatch(r"https?://[^\s<>\"'`\\]{3,2000}", u) else None

def open_url(url):
    u = valid_url(url)
    if not u: return False, "Only http(s) links can be opened on the phone."
    if C.DRYRUN: print("DRYRUN open-url"); return True, "dry run"
    rc, o = C.sh(["kdeconnect-cli", "-d", C.DEV, "--share", u], 8)
    return (True, "Opened on the phone.") if rc == 0 else (False, "Could not send the link: " + o.strip()[:100])


# ---------------- screen view + phone camera (Sentinel APK, MJPEG over the tailnet; no ADB) ----------------
def v4l2_device(sysfs="/sys/class/video4linux"):
    """first v4l2loopback device (name contains 'loopback' or 'Sentinel'), else None"""
    try: names = sorted(os.listdir(sysfs))
    except OSError: return None
    for n in names:
        try: label = open(os.path.join(sysfs, n, "name")).read()
        except OSError: continue
        if re.search(r"loopback|sentinel|dummy", label, re.I): return "/dev/" + n
    return None

def _client_with(kind):
    cl = C.sentinellink()
    if not cl: return None, "Sentinel is not configured."
    try:
        if not cl.supports(kind): return None, "The installed Sentinel app is too old for this. Install the new build."
    except Exception: return None, "The phone is not reachable over Sentinel."
    return cl, ""

def _spawn(script, *args):
    path = os.path.join(os.path.dirname(os.path.realpath(__file__)), script)
    try: subprocess.Popen([path, *args], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError as e: return False, str(e)[:80]
    return True, ""

def screen_view():
    if C.DRYRUN: print("DRYRUN screen-view"); return True, "dry run"
    cl, why = _client_with("screen")
    if not cl: return False, why
    ok, m = _spawn("ultron-phone-screen")
    return (True, "Screen window opening. On the phone, tap the notification and press Start now.") if ok else (False, m)

def webcam_start(facing="front"):
    if C.DRYRUN: print("DRYRUN webcam-start"); return True, "dry run"
    if facing not in ("front", "back"): return False, "Bad camera."
    cl, why = _client_with("camera")
    if not cl: return False, why
    dev = v4l2_device()
    if not dev: return False, "No virtual camera device. One-time setup: sudo apt install v4l2loopback-dkms, then sudo modprobe v4l2loopback exclusive_caps=1 card_label=SentinelPhoneCam"
    ok, m = _spawn("ultron-phone-camera", dev, facing)
    return (True, f"Starting the phone camera as {dev}. On the phone, tap the notification to allow it.") if ok else (False, m)

def webcam_stop():
    cl = C.sentinellink()
    r = subprocess.run(["pkill", "-f", "^[^ ]*python[^ ]* [^ ]*ultron-phone-camera"], capture_output=True).returncode == 0
    try:
        if cl: cl.stop_media("camera")
    except Exception: pass
    return (True, "Phone camera stopped.") if r or cl else (False, "The phone camera is not running.")


# ---------------- fast photo thumbnails ----------------
# The phone link moves only ~0.3 MB/s (SFTP over the Tailscale relay), so reading whole 2-3 MB photos just to draw a 150 px thumbnail
# took minutes. Camera JPEGs carry a small EXIF thumbnail near the start of the file: read only the first 128 KB and use that.
def exif_thumbnail(head):
    """JPEG bytes (the first part of a file) -> the embedded EXIF thumbnail JPEG bytes, or None. Never reads past `head`."""
    import struct
    try:
        if head[:2] != b"\xff\xd8": return None
        i = 2
        while i + 4 <= len(head):
            if head[i] != 0xFF: return None
            marker = head[i + 1]; seglen = struct.unpack(">H", head[i + 2:i + 4])[0]
            if marker == 0xE1 and head[i + 4:i + 10] == b"Exif\x00\x00":
                t = head[i + 10:i + 2 + seglen]                       # the TIFF block
                bo = "<" if t[:2] == b"II" else ">" if t[:2] == b"MM" else None
                if not bo: return None
                def u16(o): return struct.unpack(bo + "H", t[o:o + 2])[0]
                def u32(o): return struct.unpack(bo + "I", t[o:o + 4])[0]
                ifd0 = u32(4); n = u16(ifd0); ifd1 = u32(ifd0 + 2 + 12 * n)
                if not ifd1: return None
                off = ln = None
                for k in range(u16(ifd1)):
                    e = ifd1 + 2 + 12 * k; tag = u16(e)
                    if tag == 0x0201: off = u32(e + 8)
                    elif tag == 0x0202: ln = u32(e + 8)
                if off is None or not ln or ln > 200000 or off + ln > len(t): return None
                th = t[off:off + ln]
                return th if th[:2] == b"\xff\xd8" else None
            if marker == 0xDA: return None                              # start of scan: no EXIF before the picture
            i += 2 + seglen
    except (struct.error, IndexError): return None
    return None

def read_head(path, n=131072, timeout=8):
    """first n bytes of a (phone) file through a child process with a timeout, so a stalled phone link can never freeze this process"""
    try: return subprocess.run(["timeout", str(timeout), "head", "-c", str(n), path], capture_output=True, timeout=timeout + 2).stdout
    except Exception: return b""

