#!/usr/bin/env python3
"""uphone_cli: non-interactive phone actions. Thin caller of the uphone_commands registry.
  call <number> | text <number> <message> | read | run <command> [key=value ...] | list
call/text/run of a gated command are only ever run AFTER the user approved the gate popup (see ultron-act ptext/pcall), so they pass approved=True.
Honours ULTRON_PHONE_DRYRUN=1."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import uphone_commands as K

def main(a):
    if a[:1] == ["call"] and len(a) == 2: ok, m = K.run("dial", approved=True, number=a[1])
    elif a[:1] == ["text"] and len(a) == 3 and a[2].strip(): ok, m = K.run("text", approved=True, number=a[1], message=a[2])
    elif a[:1] == ["read"]: ok, m = K.run("read")
    elif a[:1] == ["list"]: print("\n".join(f"{c['name']:10} {c['risk']:8} {c['label']}" for c in map(K.REG.get, K.names()))); return 0
    elif a[:1] == ["run"] and len(a) >= 2:
        kv = dict(x.split("=", 1) for x in a[2:] if "=" in x)
        ok, m = K.run(a[1], approved=os.environ.get("ULTRON_APPROVED") == "1", **kv)
    else: print("usage: uphone_cli.py call <number> | text <number> <message> | read | list | run <command> [key=value ...]"); return 2
    print(m); return 0 if ok else 1

if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
