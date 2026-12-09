# calltests
Genuine-call traces are analysed automatically (call-trace -> one-shot `claude -p`, account A, Read/Write only). One report per call: `<time>-report.md`.
Traces (numbers only, no audio/numbers/names) live in ~/.local/state/ultronlink/calls/. Known facts as of 2026-11-26: dial/hangup/status verified on the real phone;
answer (`acceptRingingCall`) NOT yet verified on a real ring; echo cancel measured ~37 dB on a dialled call to 198; earbuds path uses the raw mic (no EC).
Synthetic traces (`"synthetic": true`) come from fake-server tests: say so in the report and do not treat them as real calls.
