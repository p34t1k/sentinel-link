# Sentinel Link

A standalone phone↔laptop link: a Linux desktop companion app plus an Android link app,
with no dependency on any AI/assistant backend.

GitHub: https://github.com/p34t1k/sentinel-link

## Layout

- `phone/` — the Linux desktop companion app: calls (answer/decline/reroute to laptop),
  SMS (read/send/quick replies), phone notifications mirrored to a themed desktop popup,
  locate phone, battery/SIM status.
- `link/` — the Android app, a fork of [KDE Connect](https://kdeconnect.kde.org/) providing
  the phone-side transport and pairing. Licensed GPL-3.0, see `link/COPYING` and
  `link/LICENSES`.
- `bin/` — supporting scripts: Bluetooth call/media routing between phone and laptop,
  the call and notification popup UIs.
- `systemd/` — matching user-level systemd units.

## Popup styling

The call/notification popups are plain Qt widgets (`FramelessWindowHint` +
`WindowDoesNotAcceptFocus` + `WA_ShowWithoutActivating`, self-positioned top-right). On
Wayland/KWin, a window's own position/focus hints alone aren't always honoured — pair them
with a KWin window rule matched on window title, forcing position, `acceptfocus=false`, and
`fsplevel=4` (extreme focus-steal prevention), reloaded with `qdbus6 org.kde.KWin /KWin reconfigure`.

## Not included

This is the standalone subset only — no AI brain, no voice assistant, no remote-unlock or
lock-screen integration. A fuller, AI-integrated version of this same link exists as a
separate private project.
