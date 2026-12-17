# EZAide native app (Capacitor)

This folder turns the **App Store build** (`dist/store/`) into a real iPhone/iPad app with
[Capacitor](https://capacitorjs.com). It does not change the web app: the family version and the tester copy
at ezaide.app/app never use anything in here.

| Piece | What it is |
| --- | --- |
| `capacitor.config.json` | App ID `app.ezaide` (permanent once the app is in the App Store), name, web folder; `presentationOptions: []` so iOS shows no notification banner while the app is open (the in-app chime and pop-up do that) |
| `package.json` | Capacitor 9 and the two plugins the app uses: Filesystem (safe storage) and Local Notifications (reminders) |
| `ios/` | The Xcode project made by `cap add ios` (Swift Package Manager, iOS 16+) |
| `icon.svg` | The EZAide logo agreed on 2026-11-15 (green check, dark gap), drawn square; the source of `AppIcon-1024.png` (1024×1024, no transparency; iOS rounds the corners). It matches the web app's `icon-512.png` |
| `www/` | Copy of `dist/store/`, made by `tools/native.py`; not committed |

## Updating the app inside the native project

```
cd native && npm install          # once; needs Node 24+
cd .. && python3 tools/native.py  # build both versions, copy the App Store build into native/www, cap sync ios
```

`cap sync` also makes `ios/App/CapApp-SPM/symlinks/capacitor-ios`, a link into `node_modules` that Xcode needs. It is not committed (it broke the GitHub Pages build in 1.29), so run the two commands above before opening the project in Xcode or a cloud build.

## How the web page knows it is the native app

`index.html` sets `NAT` only when it is the App Store edition (`ED.store`) **and** Capacitor's native bridge
is present. Everything native (the shadow copy of the data, scheduled reminders) checks `NAT` first and does
nothing without it, so Safari and the family build take exactly the path they always have.

## Building and installing

Building needs Xcode, which only runs on a Mac. Without a Mac, use a cloud build service (for example Capawesome
Cloud, Codemagic or a GitHub Actions macOS runner) with an Apple Developer account, then install through
TestFlight. Not set up yet.
