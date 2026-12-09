#!/usr/bin/env bash
# Builds the (non-debuggable) APK and signs it with the PRIVATE key (~/.ultronlink-signing, mode 700, never in git/OneDrive).
# The signing lineage (debug key -> private key) lets Android install it as an UPDATE over the old debug-signed app (keeps pairing/data).
set -euo pipefail
K="$HOME/.ultronlink-signing"; BT="$HOME/Android/Sdk/build-tools/37.0.0"; export JAVA_HOME="$HOME/Android/jdk17" PATH="$HOME/Android/jdk17/bin:$PATH"
bash "$HOME/src/ultronlink/build.sh" >/dev/null
IN="$HOME/src/ultronlink/kdeconnect-android/build/outputs/apk/debug/kdeconnect-android-debug.apk"; OUT="$HOME/src/ultronlink/out/UltronLink-signed.apk"
"$BT/apksigner" sign --ks "$HOME/src/ultronlink/kdeconnect-android/debug.keystore" --ks-pass pass:android --next-signer --ks "$K/release.jks" --ks-pass "file:$K/pass" --lineage "$K/lineage" --out "$OUT" "$IN"   # v1/v2 need the oldest signer (minSdk 23); Android 9+ uses the v3 block = new key
"$BT/apksigner" verify --print-certs -v "$OUT" | grep -E "Verifies|v3|Signer #1 certificate SHA-256"
echo "$OUT"
