"""A phone finds a newer Wren, refuses a changed file, and installs the right one.
  update_phone.py <older.apk> <newer.apk> <folder for pictures>      (both signed with the same key)"""
import hashlib, http.server, json, os, subprocess, sys, threading, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from phone_test import *
OLDER, NEWER, SHOTS = sys.argv[1:4]; PORT = 9760; os.makedirs(SHOTS, exist_ok=True); asked, failed = [], []
def say(ok, what, detail=""):
    if not ok: failed.append(what)
    print(("PASS " if ok else "FAIL ") + what + (f" :: {str(detail)[:300]}" if detail != "" else ""), flush=True)
def picture(name): shot(f"{SHOTS}/{name}.png")
data = open(NEWER, "rb").read(); changed = bytearray(data); changed[len(data) // 2] ^= 1
tools = sorted(os.listdir(os.path.expanduser("~/Library/Android/sdk/build-tools")))[-1]
info = lambda f: dict(p.split("=") for p in subprocess.run([os.path.expanduser(f"~/Library/Android/sdk/build-tools/{tools}/aapt2"), "dump", "badging", f], capture_output=True, text=True).stdout.splitlines()[0].replace("'", "").split() if "=" in p)
new, old = info(NEWER), info(OLDER); serve = {"file": bytes(changed)}
class Web(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        asked.append(self.path)
        out = serve["file"] if self.path == "/Wren.apk" else json.dumps({"version": new["versionName"], "code": int(new["versionCode"]), "url": f"http://10.0.2.2:{PORT}/Wren.apk", "sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
    def log_message(self, *a): pass
threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Web).serve_forever, daemon=True).start()
installed = lambda: next((l.split("versionCode=")[1].split()[0] for l in sh(f"dumpsys package {APP}").splitlines() if "versionCode=" in l), None)
launch = lambda: sh(f"am start -n {APP}/$(cmd package resolve-activity --brief {APP} | tail -1 | cut -d/ -f2)")
def about(): tap("Page Menu", exact=True, wait=1.5); tap("Settings", exact=True, wait=2, scroll=3)
sh(f"setprop debug.wren.updates http://10.0.2.2:{PORT}"); sh(f"pm uninstall {APP}")
for left in ("com.android.settings", "com.google.android.packageinstaller", "com.android.packageinstaller"): sh(f"am force-stop {left}")  # pages from an earlier try
print("install:", adb("install", OLDER).strip().splitlines()[-1])
say(installed() == old["versionCode"], f"the older one is installed ({old['versionName']})", installed())
launch(); time.sleep(5)
notice = f"Wren {new['versionName']} is out"; told = bool(find(notice))
for word in ("Get Started", "Continue", "Maybe Later", "Start Browsing"): tap(word, wait=2); told = told or bool(find(notice))
sh(f"am start -a android.intent.action.VIEW -d https://example.com -p {APP}"); time.sleep(5); told = told or bool(find(notice)); picture("1-start")
say("/latest.json" in asked, "Wren looks for updates by itself", asked); print("seen the note about it:", told, "|", seen()[:20])
if os.environ.get("STOP") == "1": sys.exit()
# Setup hides the note, so look again as somebody who has used Wren for a while: forget the last look, then open it.
sh(f"am force-stop {APP}"); print("forget:", sh(f"run-as {APP} rm -f shared_prefs/wren-updates.xml").strip()); launch()
note = until(lambda: find(notice), 25); picture("1b-note"); say(note is not None, "the note about it shows when Wren opens", label(note) if note else seen()[:12])
about(); picture("2-settings"); say(find("Update Wren") is not None, "Settings shows Update Wren at the top", seen()[:8])
tap("Update Wren", wait=2); picture("3-about"); say(find("Download the Update") is not None, "About offers the download", seen()[:10])
tap("Download the Update", wait=3); s = until(lambda: find("didn’t download"), 40); picture("4-changed-file")
say(s is not None and installed() == old["versionCode"], "a changed file is refused", seen()[:10])
serve["file"] = data; tap("Download the Update", wait=3); r = until(lambda: find("Ready to install"), 60); picture("5-ready"); say(r is not None, "the right file downloads", seen()[:10])
tap("Install", exact=True, wait=3); picture("6-android-asks"); print("Android says:", seen()[:10])
if tap("Settings", exact=True, wait=3):
    picture("7-allow"); tap("Allow from this source", wait=2)
    for _ in range(4):  # Android's own page sometimes swallows the first "back".
        if find("Install unknown apps") is None: break
        sh("input keyevent 4"); time.sleep(2)
    print("back at:", seen()[:10])
picture("8-update"); tap("Update", exact=True, wait=4) or tap("Install", exact=True, wait=4); ok = until(lambda: installed() == new["versionCode"], 60); picture("9-after")
say(bool(ok), f"Android installs {new['versionName']}", (installed(), seen()[:6]))
launch(); time.sleep(6); picture("10-new"); say(find("Get Started") is None and any("xample" in t for t in seen()), "it opens with the same tabs", seen()[:12])
print(f"RESULT {len(failed)} failed", failed)
