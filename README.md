# RaynOS Pro — Update Repository

This repository is the official update source for RaynOS Pro.

RaynOS checks this repo automatically on boot and once per day.
When a new version is detected a notification appears offering to update.

---

## How to push an update

1. Edit the file you want to update in the relevant folder
2. Update the `VERSION` file with the new version number (e.g. `1.0.1`)
3. Add an entry to `CHANGELOG.md` describing what changed
4. Commit and push to GitHub
5. All RaynOS devices will detect the update within 24 hours

---

## Repository structure

```
raynos-updates/
├── VERSION              ← Current version number (e.g. 1.0.1)
├── CHANGELOG.md         ← What changed in each version
├── README.md            ← This file
├── apps/                ← All RaynOS Python app files
│   ├── launcher.py
│   ├── settings.py
│   ├── display_settings.py
│   ├── file_transfer.py
│   ├── ai_assistant.py
│   ├── music.py
│   ├── filemanager.py
│   ├── store.py
│   ├── wizard.py
│   ├── terminal.py
│   ├── appinstaller.py
│   └── alttab.py
├── config/              ← Default config files
│   ├── defaults.json
│   ├── picom.conf
│   └── rofi-theme.rasi
└── system/              ← System daemons and scripts
    ├── usb_daemon.py
    ├── ctrl_daemon.py
    ├── app_watcher.py
    ├── snap_daemon.py
    └── play-startup-sound.sh
```

---

## Version numbering

Use semantic versioning: `MAJOR.MINOR.PATCH`

- PATCH (1.0.1) — small bug fixes, no reboot needed
- MINOR (1.1.0) — new features, no reboot needed
- MAJOR (2.0.0) — breaking changes, reboot recommended

---

Built with ♥ on Debian 12 · ARM64 / x86_64
