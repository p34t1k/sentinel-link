#!/usr/bin/env python3
"""bt-call-relay: keep a phone call that runs on the laptop routed correctly, whatever happens during the call.

The phone's call audio appears on the laptop only while a call is live (HFP/SCO): a downlink stream
`bluez_input.<phone>.0` and an uplink sink `bluez_output.<phone>.1`.  Instead of wiring once and hoping, this
RECONCILES every 0.5 s: it computes where the call SHOULD go from what exists right now, and fixes whatever differs.

  earbuds connected (A2DP sink) : caller -> earbuds,            you -> laptop mic (raw, earbuds = no echo)
  no earbuds / earbuds vanished : caller -> echo-cancel -> speaker,  you -> echo-cancelled mic
  earbuds come back mid-call    : moves back to them automatically

(The earbuds' own mic is NOT used: on the AX211 the buds' SCO link fails while the phone's SCO link is up.)
A per-call trace for debugging is kept in ~/.local/state/bt-call-relay-trace.log; the service log has state changes.
"""
import json, os, re, subprocess, sys, time

PHONE = os.environ.get("ULTRON_RELAY_PHONE", "44_4A_4C_9F_A0_10")
SPK = "alsa_output.pci-0000_80_1f.3-platform-skl_hda_dsp_generic.HiFi__Speaker__sink"
MIC = "alsa_input.pci-0000_80_1f.3-platform-skl_hda_dsp_generic.HiFi__Mic1__source"
EC_SRC, EC_SINK = "ec_call_mic", "ec_call_spk"
UP = "bluez_output.%s.1" % PHONE
DL = "bluez_input.%s" % PHONE
MIC_LEVEL, DL_BOOST, SPK_FLOOR = "85%", "150%", 55
TRACE = os.path.expanduser("~/.local/state/bt-call-relay-trace.log")
TICK = 0.5


def log(*a):
    print("[bt-call-relay]", *a, flush=True)


def sh(*cmd, t=5):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=t).stdout
    except Exception:
        return ""


def pj(kind):
    try:
        return json.loads(sh("pactl", "--format=json", "list", kind) or "[]")
    except ValueError:
        return []


def pw_links():
    """{output port: set(input ports)} from `pw-link -l`."""
    out, cur = {}, None
    for ln in sh("pw-link", "-l").splitlines():
        if not ln.startswith(" "):
            cur = ln.strip()
            out.setdefault(cur, set())
        elif "|->" in ln and cur:
            out[cur].add(ln.split("|->", 1)[1].strip())
    return out


def ports(flag):
    return [p for p in sh("pw-link", flag).splitlines() if p]


class Relay:
    def __init__(self):
        self.in_call = False
        self.last_si = None
        self.last_route = None
        self.warned_ec = False
        self.n = 0
        self.last_prof_fix = 0.0
        self.sco0 = 0

    # ---- facts about the world
    def sco_errors(self):
        return len(re.findall("corrupted SCO", sh("dmesg")))

    def earbuds(self, sinks, cards):
        """A2DP earbud sink (name), or None.  Forces buds out of headset mode: HFP buds = silent call."""
        for s in sinks:
            n = s["name"]
            if not n.startswith("bluez_output.") or PHONE in n.replace(":", "_"):
                continue
            mac = re.sub(r"\.\d+$", "", n[len("bluez_output."):]).replace(":", "_")
            card = next((c for c in cards if c["name"] == "bluez_card." + mac), None)
            prof = (card or {}).get("active_profile", "a2dp-sink")
            if prof.startswith("headset") or prof == "off":
                if time.time() - self.last_prof_fix > 5:
                    self.last_prof_fix = time.time()
                    log("earbuds were in %s -> back to a2dp-sink" % prof)
                    sh("pactl", "set-card-profile", "bluez_card." + mac, "a2dp-sink")
                return None
            return n
        return None

    # ---- the call
    def begin(self):
        self.in_call, self.last_si, self.last_route, self.warned_ec, self.n = True, None, None, False, 0
        self.sco0 = self.sco_errors()
        os.makedirs(os.path.dirname(TRACE), exist_ok=True)
        open(TRACE, "w").write("# call started %s\n" % time.strftime("%F %T"))
        sh("pactl", "set-source-mute", MIC, "0")
        sh("pactl", "set-source-volume", MIC, MIC_LEVEL)
        log("call started")

    def end(self):
        self.in_call = False
        log("call ended (SCO errors during call: %d)" % (self.sco_errors() - self.sco0))

    def reconcile(self):
        sinks, cards, sis = pj("sinks"), pj("cards"), pj("sink-inputs")
        byidx = {s["index"]: s["name"] for s in sinks}
        names = {s["name"] for s in sinks}
        eb = self.earbuds(sinks, cards)
        have_ec = EC_SINK in names
        out = eb or (EC_SINK if have_ec else SPK)
        up = MIC if eb else (EC_SRC if any(p.startswith(EC_SRC + ":") for p in ports("-o")) else None)
        route = (out, up)
        if route != self.last_route:
            log("route: downlink -> %s, uplink <- %s%s" % (out, up or "NOTHING (muted)", "" if eb else "  [no earbuds]"))
            self.last_route = route
            if out in (EC_SINK, SPK):
                sh("pactl", "set-sink-mute", SPK, "0")
                v = re.search(r"(\d+)%", sh("pactl", "get-sink-volume", SPK))
                if v and int(v.group(1)) < SPK_FLOOR:
                    sh("pactl", "set-sink-volume", SPK, "%d%%" % SPK_FLOOR)
            if up is None and not self.warned_ec:
                self.warned_ec = True
                sh("notify-send", "-a", "Call to laptop", "-u", "critical", "Echo canceller not running",
                   "Mic muted to avoid echo. Use earbuds, or: systemctl --user restart pipewire")
        # downlink stream
        si = next((s for s in sis if (s.get("properties", {}).get("node.name", "")).startswith(DL)), None)
        cur = None
        if si:
            cur = byidx.get(si["sink"])
            if si["index"] != self.last_si:
                self.last_si = si["index"]
                sh("pactl", "set-sink-input-mute", str(si["index"]), "0")
                sh("pactl", "set-sink-input-volume", str(si["index"]), DL_BOOST)
                log("downlink stream #%d found" % si["index"])
            if cur != out:
                if cur is not None:
                    log("downlink on %s -> moving to %s" % (cur, out))
                sh("pactl", "move-sink-input", str(si["index"]), out)
        # uplink links: exactly the planned source, nothing else
        links = pw_links()
        feeders = {o: {i for i in ins if i.startswith(UP + ":")} for o, ins in links.items()}
        feeders = {o: i for o, i in feeders.items() if i}
        wanted = {o for o in feeders if up and o.startswith(up + ":")}
        for o, ins in feeders.items():
            if o not in wanted:
                for i in ins:
                    sh("pw-link", "-d", o, i)
        if up and not wanted:
            ups = [p for p in ports("-i") if p.startswith(UP + ":")]
            for o in [p for p in ports("-o") if p.startswith(up + ":")]:
                for i in ups:
                    sh("pw-link", o, i)
        if self.n % 6 == 0:
            sh("pactl", "set-source-mute", MIC, "0")
        # trace
        if self.n % 6 == 0:
            st = {s["name"]: s["state"] for s in sinks if s["name"] in (out, SPK, EC_SINK)}
            with open(TRACE, "a") as f:
                f.write("%s t=%d out=%s cur=%s up=%s linked=%s si=%s corked=%s states=%s sco_err=%d\n" % (
                    time.strftime("%T"), self.n, out, cur, up, sorted(feeders), bool(si),
                    si.get("corked") if si else None, st, self.sco_errors() - self.sco0))
        self.n += 1

    def tick(self):
        up_present = any(p.startswith(UP + ":") for p in ports("-i"))
        if up_present and not self.in_call:
            self.begin()
        elif not up_present and self.in_call:
            self.end()
        if self.in_call:
            self.reconcile()


def main():
    log("watching for iQOO calls...")
    r = Relay()
    while True:
        try:
            r.tick()
        except Exception as e:  # never die mid-call
            log("error (continuing):", repr(e))
        time.sleep(TICK)


if __name__ == "__main__":
    main()
