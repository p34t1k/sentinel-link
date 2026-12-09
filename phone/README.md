# ultron-phone

Ultron-themed phone console for the laptop: Dialer, Contacts, Messages, Notifications, Files and Setup pages, a phone status header
(battery, media controls, find-my-phone, send clipboard), a caller-name popup for incoming calls, and gated voice intents.
It talks to the phone through KDE Connect (D-Bus) and, optionally, wireless ADB. It does not need Ultron's brain.

## Install
Already in place on this machine:
- `~/.local/bin/ultron-phone` launches `~/src/ultron-phone/ultron-phone`; the menu entry is `~/.local/share/applications/ultron-phone.desktop`.
- Needs: Python 3, PyQt6, `busctl` (systemd), KDE Connect (`kdeconnectd`) with the phone paired. Optional: `adb` for placing calls.
- Helpers: `~/.local/bin/call-to-laptop` (incoming-call popup with contact name), `~/.local/bin/ultron-act` (voice intents `pcall`/`ptext`/`pread`), `~/.local/bin/ultron-phone-adb` (one-time wireless-ADB setup).

## Usage
- `ultron-phone` opens the window. Tabs: Dialer (recents when the box is empty, favourites strip), People (A-Z sections + jump rail, duplicate numbers merged, FAVOURITE button), Messages (thread search, unread badges, group marker, COPY CODE on OTP bubbles; opening a thread clears its badge locally), Notifications (dismiss, inline reply), Files (open phone storage via KDE Connect sftp, send files, send text/link, recent transfers by name), Setup (reject-text templates, SMS toast and phone-state toast switches, start with login, low-battery threshold, default SIM; saved to `~/.config/ultron-phone/settings.json`, mode 600).
- Dialer extras: SIM chip (2+ SIMs), clipboard chip "Dial <number> from clipboard?" (loads only), COPY NUMBER / ADD TO FAVOURITES on recents. Messages extras: quick-reply chips (click inserts, right-click deletes), SAVE AS QUICK REPLY, per-thread drafts (memory only).
- Command palette: Ctrl+K, fuzzy over contacts and actions (`call <name>`, `text <name> <msg>`, open pages, find phone, mirror). Call and text always go through a Yes/No confirm dialog.
- Phone-state toasts: low battery (not charging), phone lost/regained, missed call; no numbers shown or logged.
- Keys: Ctrl+1..6 pages, Ctrl+K palette, Esc clears the dialer / search box, `/` focuses the page's search box, Enter dials or sends, Ctrl+Enter also sends/replies.
- Tray: hex-U tray icon, closing the window hides it to the tray (when a tray exists); a new SMS while hidden shows an Ultron toast with REPLY / DISMISS.
- Share: drop files on the window or press SEND CLIPBOARD to send to the phone via KDE Connect (D-Bus).
- Icons: `ultron-phone --make-icons DIR` regenerates the icon set (already in `icons/`, referenced by the .desktop file).
- Header: link state, battery % and charging, PREV / PLAY-PAUSE / NEXT, now playing, FIND PHONE (rings the real phone only when clicked).
- `ultron-phone --smoke` opens and closes after 1.5 s. `ultron-phone --shot out.png [tab]` renders a tab to a PNG (use `QT_QPA_PLATFORM=offscreen`).
- `ultron-phone --selftest` runs all tests in `tests/` with synthetic data and `ULTRON_PHONE_DRYRUN=1`; exit 0 = pass (92 tests at last run).
- `uphone_cli.py call <number> | text <number> <message> | read` is what an approved voice action runs. Honours `ULTRON_PHONE_DRYRUN=1`.
- Voice (needs Ultron running): "call <name>", "text <name> saying <message>", "read my messages". Calls and texts only propose an action; nothing is placed or sent until you approve the popup / spoken yes.
- Dialing order: UltronLink app (HTTP over the tailnet, client `ultronlink_client.py`, protocol in `~/src/ultronlink/DESIGN.md`; PROTOCOL.md is superseded) -> wireless ADB -> "open the dialer on the phone" via KDE Connect share. Hang up tries UltronLink, then ADB (KEYCODE_ENDCALL).
- Wireless ADB setup: `ultron-phone-adb pair <ip:port> <code>`, then `ultron-phone-adb connect <ip:port>`; the target is saved in `~/.config/ultron-phone/adb-target`.

## Security notes
- Everything runs locally. Nothing is published, and contacts and messages are not written to logs. Messages, contacts, recents and favourites are cached under `~/.cache/ultron-phone` (recents/favourites mode 600).
- ADB: enabling Developer options / Wireless debugging can trigger "security violation" warnings in some banking apps (see ROADMAP.md). Keep it off when not needed, use TLS pairing only, never `adb tcpip`.
- Real calls and SMS cost money and are irreversible: voice-initiated ones always go through the confirm gate. Dial 911 and similar short numbers are deliberately not handled by voice.
- UltronLink uses a bearer token in `~/.config/ultron-phone/ultronlink.json` (must be mode 600; the client refuses otherwise) and accepts tailnet/loopback sources only.

## Known unverified parts
The phone was offline while this was built, so these were tested only with synthetic data (`busctl emit`, fixtures, dry run):
- Live KDE Connect D-Bus names/layouts for notifications, battery, findmyphone and mprisremote; the SMS attachment struct layout.
- Which notification field carries the number in the incoming-call popup (`call-to-laptop`).
- The ADB dial and the share-to-phone fallback; a real call and real message round trip.
- Ringer/DND is not shown (KDE Connect does not expose it).
- Voice intents were tested with the parser and gate in a sandbox; Ultron itself was not started.
- Round 2 additions (recents, favourites, OTP copy, local mark-as-read, tray/toast, drag-drop share, icon rendering in the launcher) were tested with synthetic data and an offscreen Qt only; a live KDE tray, toast placement and a real transfer to the phone are unverified. Mark-as-read is local only (the phone's unread state does not change).
- Round 3 additions (Files page, palette, Setup page, phone-state toasts, clipboard chip, quick replies) were tested with synthetic data and offscreen Qt only; a real sftp mount, real transfers, real autostart on login, the SIM default against the phone's /sims, and the clipboard chip on a live desktop are unverified.
