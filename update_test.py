#!/usr/bin/env python3
"""Wren updates itself, from a list and a file served on this computer.
  update_test.py <chrome.exe or /Applications/Wren.app> <folder for pictures> <folder with the lists and files> <old version> <new version>
The list and its signature are made with release/lists.mjs, for http://127.0.0.1:9750/."""
import base64, functools, json, os, platform, plistlib, shutil, subprocess, sys, tempfile, threading, time, urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import websocket
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

APP, SHOTS, READY, OLD, NEW = sys.argv[1:6]
WIN = platform.system() == "Windows"
PORT, DEBUG = 9750, 9651
os.makedirs(SHOTS, exist_ok=True)
failed, asked = [], []


def say(ok, what, detail=""):
    if not ok: failed.append(what)
    print(("PASS " if ok else "FAIL ") + what + (f" :: {str(detail)[:400]}" if detail != "" else ""), flush=True)


def until(what, seconds):
    end = time.time() + seconds
    while True:
        try: r = what()
        except Exception: r = None
        if r or time.time() > end: return r
        time.sleep(1)


class Files(SimpleHTTPRequestHandler):
    folder = READY
    def translate_path(self, path): return os.path.join(Files.folder, *urllib.request.url2pathname(path.split("?")[0]).strip("/\\").replace("\\", "/").split("/"))
    def do_GET(self): asked.append(self.path); super().do_GET()
    def log_message(self, *a): pass


def installed():
    if WIN:  # Each version has its own folder, next to the program.
        found = [n for n in os.listdir(os.path.dirname(APP)) if n[0].isdigit() and os.path.exists(os.path.join(os.path.dirname(APP), n, "chrome.dll"))]
        return " and ".join(sorted(found, key=lambda n: [int(x) for x in n.split(".")]))
    return plistlib.load(open(APP + "/Contents/Info.plist", "rb"))["CFBundleShortVersionString"]


# An early try before the next version exists: the file holds the same version, offered as if it were newer.
EARLY = os.environ.get("EARLY") == "1"


def ask(path): return json.load(urllib.request.urlopen(f"http://127.0.0.1:{DEBUG}{path}", timeout=5))
def call(ws, method, params=None):
    c = websocket.create_connection(ws, timeout=20); c.send(json.dumps({"id": 1, "method": method, "params": params or {}}))
    while True:
        m = json.loads(c.recv())
        if m.get("id") == 1: c.close(); return m.get("result", m)
def about(): return next((t for t in ask("/json") if t.get("type") == "page" and "chrome://settings" in t["url"]), None)
ABOUT = """(() => { const deep = r => { for (const e of r.querySelectorAll('*')) { if (e.localName === 'settings-about-page') return e; if (e.shadowRoot) { const f = deep(e.shadowRoot); if (f) return f; } } }; return deep(document)?.shadowRoot; })()"""
def page(code):
    r = call(about()["webSocketDebuggerUrl"], "Runtime.evaluate", {"expression": f"(() => {{ const root = {ABOUT}; if (!root) return null; {code} }})()", "returnByValue": True})
    return r.get("result", {}).get("value")
def says():
    if not about(): return None
    return page("return root.querySelector('#updateStatusMessage')?.textContent.trim() + ' | ' + root.querySelector('#relaunch')?.hidden")
def shot(name):
    t = about(); call(ask("/json/version")["webSocketDebuggerUrl"], "Target.activateTarget", {"targetId": t["id"]}); time.sleep(1)
    open(f"{SHOTS}/update-{name}.png", "wb").write(base64.b64decode(call(t["webSocketDebuggerUrl"], "Page.captureScreenshot")["data"]))


profile = tempfile.mkdtemp(prefix="wren-update-")
os.makedirs(profile + "/Default"); open(profile + "/First Run", "w").close()
json.dump({"helium": {"completed_onboarding": True, "services": {"enabled": True, "user_consented": True, "browser_updates": True}}}, open(profile + "/Default/Preferences", "w"))


def start(*urls):
    exe = APP if WIN else APP + "/Contents/MacOS/Wren"
    subprocess.Popen([exe, f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check", f"--remote-debugging-port={DEBUG}", "--remote-allow-origins=*", "--enable-logging", "--log-level=1",
        "--window-size=1200,760", f"--custom-update-server-url=http://127.0.0.1:{PORT}/", *([] if WIN else ["--use-mock-keychain"]), *(urls or ["about:blank"])], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not until(lambda: ask("/json/version"), 60): raise SystemExit("Wren didn't start")


def log(when):
    import re
    for path in (profile + "/chrome_debug.log",):
        if os.path.exists(path):
            lines = [l[:300] for l in open(path, encoding="utf-8", errors="replace").read().splitlines() if re.search("parkle|update|FATAL|Check failed", l)]
            print(f"LOG {when}", *lines[-15:], sep="\n   ", flush=True)
    print("crash files:", [f for r, _, fs in os.walk(profile) for f in fs if f.endswith(".dmp")], flush=True)


def close():
    try: call(ask("/json/version")["webSocketDebuggerUrl"], "Browser.close")
    except Exception as e: print("closing", e)
    time.sleep(6)


threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", PORT), Files).serve_forever, daemon=True).start()
name = next(n for n in os.listdir(READY) if n.endswith("-update.exe" if WIN else ".dmg"))
say(installed() == OLD, f"{OLD} is installed", installed())

# The same list, with a file that somebody changed on the way.
bad = tempfile.mkdtemp(prefix="wren-bad-"); shutil.copytree(READY, bad, dirs_exist_ok=True)
with open(f"{bad}/{name}", "r+b") as f: f.seek(-2000, 2); b = f.read(1); f.seek(-2000, 2); f.write(bytes([b[0] ^ 1]))
Files.folder = bad; start("chrome://settings/help")
say(until(lambda: any(name in a for a in asked), 120), "Wren downloads the update", asked)
until(lambda: "true" not in (says() or "true") or "rror" in says() or "ailed" in says(), 90); time.sleep(5)
print("tabs:", [t["url"] for t in ask("/json")] if until(lambda: ask("/json/version"), 5) else "Wren is not open", flush=True)
log("after the changed file"); state = says()
if about(): shot("1-changed-file")
say("| true" in str(state) and installed() == OLD, "a changed file is refused", (state, installed())); close()

# The right file. Nobody opens the About page first: Wren looks by itself.
Files.folder = READY; asked.clear(); start()
say(until(lambda: any("appcast" in a for a in asked), 150), "Wren looks for updates by itself", asked)
call(ask("/json/version")["webSocketDebuggerUrl"], "Target.createTarget", {"url": "chrome://settings/help"})
say(until(lambda: "| false" in (says() or ""), 240), "the About page offers to restart", says()); log("after the right file"); shot("2-ready")
page("root.querySelector('#relaunch').click(); return 1;")
if EARLY:
    print("installed after the restart:", installed(), "| Wren open again by itself:", bool(until(lambda: ask("/json/version"), 60)), flush=True)
    try: about() or call(ask("/json/version")["webSocketDebuggerUrl"], "Target.createTarget", {"url": "chrome://settings/help"}); time.sleep(6); shot("3-after")
    except Exception as e: print("looking after", e)
    print(f"RESULT {len(failed)} failed", failed, flush=True); sys.exit(bool(failed))
say(until(lambda: installed().endswith(NEW), 120), f"after the restart it is {NEW}", installed())
print("Wren open again by itself:", bool(until(lambda: ask("/json/version"), 40)), flush=True)
try: close()
except Exception: pass
start("chrome://settings/help")
text = until(lambda: (lambda t: t if t and NEW in t else None)(page("return root.textContent.replace(/\\s+/g, ' ')")), 40)
say(bool(text), "the new version runs and says its number", (text or "")[:160]); time.sleep(8)
say("| true" in str(says()), "and finds nothing newer", says()); shot("3-new-version"); close()
print(f"RESULT {len(failed)} failed", failed, flush=True)
sys.exit(bool(failed))
