#!/usr/bin/env bash
# Local CI for ultron-phone: compile, all tests (DRYRUN + offscreen), page renders. Never touches the phone.
cd "$(dirname "$0")" || exit 1
export ULTRON_PHONE_DRYRUN=1 QT_QPA_PLATFORM=offscreen
fail=0; out=/tmp/claude-1000/shots; mkdir -p "$out"
for f in ultron-phone ultron-linkd uphone_*.py sentinellink_client.py; do python3 -m py_compile "$f" 2>&1 || { echo "COMPILE FAIL $f"; fail=1; }; done
for t in tests/test_*.py; do python3 -I "$t" >/tmp/claude-1000/ci-$$.log 2>&1 && echo "ok   $t" || { echo "FAIL $t"; tail -5 /tmp/claude-1000/ci-$$.log; fail=1; }; done
for p in 0 1 2 3 4 5 6 7 8 9; do rm -f "$out/p$p.png"; timeout 30 python3 ultron-phone --shot "$out/p$p.png" $p >/dev/null 2>&1; [ -s "$out/p$p.png" ] && echo "ok   shot page $p" || { echo "FAIL shot page $p"; fail=1; }; done
[ $fail = 0 ] && echo "CI GREEN" || echo "CI RED"; exit $fail
