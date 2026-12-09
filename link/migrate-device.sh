#!/usr/bin/env bash
# After UltronLink is paired with the laptop it has a NEW KDE Connect device id. This repoints everything that hard-codes the old one.
#   bash migrate-device.sh <new-device-id> [--dry-run]      (find it with: kdeconnect-cli -l)
set -e
OLD="<old-device-id>"; NEW="${1:?usage: migrate-device.sh <new-device-id> [--dry-run]}"; DRY="${2:-}"
[[ "$NEW" =~ ^[0-9a-f]{32}$ ]] || { echo "device id should be 32 hex chars"; exit 2; }
FILES=$(grep -rIl "$OLD" ~/.local/bin ~/src/ultron-phone ~/Scripts ~/ultron-core ~/.config/systemd/user 2>/dev/null | grep -v '\.bak\|__pycache__\|\.orig' || true)
echo "files that mention the old id:"; echo "$FILES" | sed 's/^/  /'
[ "$DRY" = "--dry-run" ] && { echo "(dry run: nothing changed)"; exit 0; }
for f in $FILES; do cp -n "$f" "$f.pre-migrate.bak"; sed -i "s/$OLD/$NEW/g" "$f"; done
# keep the Run-command buttons (and other per-device plugin settings) of the old device
K=~/.config/kdeconnect
[ -d "$K/$OLD" ] && [ -d "$K/$NEW" ] && cp -n -r "$K/$OLD/." "$K/$NEW/" 2>/dev/null || true
systemctl --user restart kdeconnectd; echo "migrated $OLD -> $NEW; stock KDE Connect pairing is untouched (unpair it yourself when happy)."
