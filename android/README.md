# Wren for Android

A private browser for Android phones and tablets: Android's own WebView for pages, a Kotlin and Compose interface, and
a shared Rust core for tabs, history, search and blocking.

It is based on [Ardia](https://github.com/ardia-browser/ardia) 0.2.53, copyright 2026 Mantra Patel. Ardia's own source
files are Apache-2.0 (`LICENSE.Apache-2.0`); the app as distributed is GPL-3.0 (`LICENSE`). `NOTICE` has the full
credits. If you give someone the app, they are entitled to its source code as well.

## What was changed

- Name, app id (`app.wren.browser`), icon, logo, colours, wording and `wren://` links are Wren's.
- Four colours are Wren's palettes: Eurasian (the default), Fairy, Cactus and Dusk.
- Removed: usage statistics, the self-updater, links to Ardia's site and downloads, and the other app icons.
- Switched off and hidden: sync with a computer, Send to Mac, the Mac tabs widget, Google Drive, synced passwords, and
  Talk to Me (its voice engine is not included).
- Bookmarks are saved on the phone. In Ardia they were only saved through a synced computer.
- The code was cut down to what the Android app builds. Internal names (`com.ardia.*`, `ardia-*`) were left alone.

## Building

GitHub builds it: the **Android** workflow (`.github/workflows/android.yml`) makes `Wren-<version>-android.apk` for
64-bit ARM phones, Android 10 or later. By hand, from `apps/android`:

    ./gradlew :app:assembleRelease -Pardia.core.abis=arm64-v8a

It needs Java 17, Rust (through rustup), and the Android SDK with NDK 29.0.14206865.

## Signing

`apps/android/wren-test.keystore` is a throwaway test key with Android's public debug passwords, so test builds install
over each other. Anyone with this folder can sign with it. Make a private key before a public release; people on a test
build will then have to uninstall it first.
