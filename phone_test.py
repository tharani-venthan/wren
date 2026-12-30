#!/usr/bin/env python3
"""The phone app syncs through the pretend Dropbox. Helpers for one simulated phone.
Run with a Python that has `cryptography`. Needs the test copy of the app and:
  adb shell setprop debug.wren.sync http://10.0.2.2:9700"""
import os, re, subprocess, time, xml.etree.ElementTree as ET
ADB = [os.path.expanduser("~/Library/Android/sdk/platform-tools/adb"), "-s", os.environ.get("PHONE", "emulator-5580")]
APP = "app.wren.browser"
def adb(*a, raw=False):
    r = subprocess.run([*ADB, *a], capture_output=True, timeout=90)
    return r.stdout if raw else r.stdout.decode(errors="replace")
def sh(cmd): return adb("shell", cmd)
def nodes():
    for _ in range(4):
        text = adb("exec-out", "uiautomator dump /dev/tty")
        at = text.find("<?xml"); end = text.find("</hierarchy>")
        if at >= 0 and end > 0: return [n.attrib for n in ET.fromstring(text[at:end + 12]).iter("node")]
        time.sleep(1)
    return []
def label(n): return n.get("text") or n.get("content-desc") or ""
def box(n): return [int(x) for x in re.findall(r"\d+", n.get("bounds"))]
def seen(): return [label(n) for n in nodes() if label(n)]
def find(text, exact=False):
    for n in nodes():
        t = label(n)
        if (t == text if exact else text.lower() in t.lower()): return n
def tap(text, exact=False, wait=1.5, scroll=0):
    for turn in range(scroll + 1):
        n = find(text, exact)
        if n is not None:
            l, t, r, b = box(n); sh(f"input tap {(l + r) // 2} {(t + b) // 2}"); time.sleep(wait); return True
        if turn < scroll: sh("input swipe 540 1700 540 900 250"); time.sleep(0.8)
    return False
def until(what, seconds=20):
    end = time.time() + seconds
    while True:
        r = what()
        if r or time.time() > end: return r
        time.sleep(1)
def shot(path): open(path, "wb").write(adb("exec-out", "screencap", "-p", raw=True))
