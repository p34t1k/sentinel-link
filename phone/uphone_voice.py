"""Voice-action helpers for ultron-act (text in, text out; never print numbers/tokens)."""
import json, os
import uphone_core as C, uphone_link as L

def pstatus():
    if not C.reachable(): return "The phone is not reachable."
    parts = []; b = C.get_battery()
    if b: parts.append(C.battery_text(b).replace("%", " percent").lower())
    st = L.read_state(os.path.join(C.CACHE, "link_state.json"), max_age=30) or {}
    if st.get("call") in ("ringing", "offhook"): parts.append("a call is " + ("ringing" if st["call"] == "ringing" else "in progress"))
    if st.get("path") == "relay": parts.append("the link is going through a relay")
    return "The phone is connected" + (": " + ", ".join(parts) if parts else "") + "."

def pringer(mode):
    mode = {"mute": "silent", "silence": "silent", "silent": "silent", "vibrate": "vibrate", "normal": "normal", "ring": "normal", "loud": "normal"}.get(mode)
    if not mode: return "I did not catch which ringer mode."
    cl = C.sentinellink()
    if not cl: return "Sentinel is not configured."
    try:
        if not cl.supports("ringer"): return "The installed Sentinel app is too old for ringer control. Install the new build."
        cl.set_ringer(mode); return {"silent": "The phone is silent.", "vibrate": "The phone is on vibrate.", "normal": "The phone ringer is on."}[mode]
    except Exception as e: return "I could not change the ringer: " + getattr(e, "code", "error").replace("_", " ")

def pfind():
    if not C.reachable(): return "The phone is not reachable."
    C.find_phone(); return "Ringing your phone."

def pclip(text):
    text = (text or "").strip()
    if not text: return "The clipboard is empty."
    if not C.reachable(): return "The phone is not reachable."
    C.share_text(text); return "Sent the clipboard to your phone."
