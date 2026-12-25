# Wren

A light, battery-friendly browser for Mac, Windows and Android. These are early test builds.

| Folder | What it is |
|---|---|
| `mac/` | Wren for Mac: Helium's build plus Wren's changes in `mac/patches/wren` and `mac/wren` |
| `windows/` | Wren for Windows: the same, for Windows |
| `android/` | Wren for Android, based on Ardia's app. It uses the phone's own web engine |

## Making the installers

Everything is built by GitHub, on the **Actions** tab: open *Wren for Mac*, *Wren for Windows* or *Wren for Android*
and press **Run workflow**. The finished installer is at the bottom of the run's page.

A desktop build is too long for one GitHub job, which may last six hours. It is done in turns: each turn saves its
progress for the next one and is skipped when the build is finished.

These are test builds (`ci/test_build.gn`): they skip the slowest optimisation step, and nothing is signed with an Apple,
Microsoft or Google licence yet. Automatic updates are off.

## Installing a test build

- **Mac** (Apple chip): open the `.dmg`, drag Wren to Applications and open it. macOS will refuse the first time. Go to
  System Settings › Privacy & Security and press **Open Anyway**.
- **Windows**: run the `-setup.exe`. If a blue "Windows protected your PC" box appears, press **More info**, then **Run anyway**.
- **Android**: open the `.apk` and allow your browser or file app to install apps.

## Credits and licence

Wren is GPL-3.0; see `LICENSE` and `NOTICE`. Anyone who is given a build may also have its source code.
