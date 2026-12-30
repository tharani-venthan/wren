#!/usr/bin/env python3
"""Two copies of Wren sync through a pretend Dropbox, the way a person would do it.
  sync_test.py <chrome.exe or Wren.app> <folder for pictures>"""
import json, os, platform, subprocess, sys, tempfile, time, urllib.request
import websocket
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pretend_dropbox import PretendDropbox, unlock

APP, SHOTS = sys.argv[1], sys.argv[2]
WIN = platform.system() == "Windows"
os.makedirs(SHOTS, exist_ok=True)
failed = []


def say(ok, what, detail=""):
    if not ok: failed.append(what)
    print(("PASS " if ok else "FAIL ") + what + (f" :: {str(detail)[:400]}" if detail != "" else ""), flush=True)


class Wren:
    def __init__(self, name, port):
        self.name, self.port, self.profile = name, port, tempfile.mkdtemp(prefix=f"wren-{name}-")
        os.makedirs(self.profile + "/Default"); open(self.profile + "/First Run", "w").close()
        prefs = {"helium": {"completed_onboarding": True}}
        # 0.22.7.3 closes when it reads the interface size. Settings that the theme's versions name are skipped,
        # so this lets the rest be tried on it.
        if os.environ.get("SKIP_DENSITY"): prefs["wren"] = {"theme": {"versions": json.dumps({k: {"helium.browser.ui_density": 0} for k in ("light", "dark")})}}
        json.dump(prefs, open(self.profile + "/Default/Preferences", "w"))

    def start(self, server, *urls):
        exe = APP if WIN else APP + "/Contents/MacOS/Wren"
        self.proc = subprocess.Popen([exe, f"--user-data-dir={self.profile}", "--no-first-run", "--no-default-browser-check", "--window-size=1200,760",
            f"--remote-debugging-port={self.port}", "--remote-allow-origins=*", "--enable-logging", "--log-level=1", f"--wren-sync-test-server=http://127.0.0.1:{server.port}",
            *([] if WIN else ["--use-mock-keychain"]), *([u for u in urls if not u.startswith("chrome:")] or ["about:blank"])], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if not until(lambda: self.ask("/json/version"), 40): raise SystemExit(f"{self.name} didn't start")
        # Wren doesn't open its own pages from the command line, like every Chromium.
        for u in urls:
            if u.startswith("chrome:"): self.open(u)

    def stop(self):
        try: self.call(self.ask("/json/version")["webSocketDebuggerUrl"], "Browser.close")
        except Exception: pass
        try: self.proc.wait(20)
        except Exception: self.proc.kill()

    def ask(self, path):
        try: return json.load(urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=5))
        except Exception: return None

    def call(self, ws, method, params=None):
        c = websocket.create_connection(ws, timeout=20); c.send(json.dumps({"id": 1, "method": method, "params": params or {}}))
        while True:
            m = json.loads(c.recv())
            if m.get("id") == 1: c.close(); return m.get("result", m)

    def tab(self, part): return next((t for t in self.ask("/json") or [] if t.get("type") == "page" and part in t["url"]), None)
    def urls(self): return [t["url"] for t in self.ask("/json") or [] if t.get("type") == "page"]

    def open(self, url, part=None):
        self.call(self.ask("/json/version")["webSocketDebuggerUrl"], "Target.createTarget", {"url": url})
        until(lambda: self.tab(part or url)); time.sleep(1)

    def js(self, part, code):
        t = self.tab(part)
        if not t: return None
        r = self.call(t["webSocketDebuggerUrl"], "Runtime.evaluate", {"expression": code, "awaitPromise": True, "returnByValue": True})
        return {"error": r["exceptionDetails"]["exception"].get("description", "?")[:300]} if "exceptionDetails" in r else r.get("result", {}).get("value")

    # The "Sync & devices" page.
    FIND = """(() => { const deep = r => { for (const e of r.querySelectorAll('*')) { if (e.localName === 'wren-devices-page') return e; if (e.shadowRoot) { const f = deep(e.shadowRoot); if (f) return f; } } }; return deep(document); })()"""
    def page(self, code): return self.js("chrome://settings", f"(() => {{ const page = {self.FIND}; if (!page) return null; const root = page.shadowRoot; {code} }})()")
    def click(self, selector): return self.page(f"const b = root.querySelector({json.dumps(selector)}); if (!b) return false; b.click(); return true;")
    def text(self): return self.page("return root.textContent.replace(/\\s+/g, ' ').trim();") or ""
    def state(self): return self.js("chrome://settings", "import('chrome://resources/js/cr.js').then(m => m.sendWithPromise('wrenSyncGetState'))") or {}
    def stage(self): return self.state().get("stage")
    def sync(self):
        before = self.state().get("lastSync") or 0
        self.click("#syncNow")
        return until(lambda: (lambda s: not s.get("busy") and (s.get("lastSync") or 0) > before)(self.state()), 25)

    def marks(self):
        tree = self.js("chrome://bookmarks", "new Promise(r => chrome.bookmarks.getTree(r))"); found = {}
        def walk(node, path):
            for c in node.get("children", []):
                here = path + "/" + c["title"]
                if node["id"] != "0": found.setdefault(here, []).append(c.get("url", "folder"))
                walk(c, here)
        if isinstance(tree, list): walk(tree[0], "")
        return found
    def mark(self, code): return self.js("chrome://bookmarks", f"(async () => {{ const b = chrome.bookmarks, bar = '1', one = async t => (await b.search({{title: t}}))[0]; {code} }})()")
    def pref(self, name): return self.js("chrome://settings", f"new Promise(r => chrome.settingsPrivate.getPref({json.dumps(name)}, p => r(p.value)))")
    def set(self, name, value): return self.js("chrome://settings", f"new Promise(r => chrome.settingsPrivate.setPref({json.dumps(name)}, {json.dumps(value)}, '', r))")

    def shot(self, name):
        t = self.tab("chrome://settings")
        if not t: return
        import base64
        self.call(self.ask("/json/version")["webSocketDebuggerUrl"], "Target.activateTarget", {"targetId": t["id"]}); time.sleep(1)
        data = self.call(t["webSocketDebuggerUrl"], "Page.captureScreenshot").get("data")
        if data: open(f"{SHOTS}/sync-{self.name}-{name}.png", "wb").write(base64.b64decode(data))


def crashes():
    """What went wrong inside Wren, if it closed by itself."""
    import re, shutil
    for w in (a, b):
        for folder, _, files in os.walk(w.profile):
            for f in files:
                if f == "chrome_debug.log":
                    lines = [l for l in open(os.path.join(folder, f), encoding="utf-8", errors="replace").read().splitlines() if re.search(r":(FATAL|ERROR):|Check failed|wren_", l)]
                    print(f"LOG {w.name}", *lines[-25:], sep="\n   ")
                if f.endswith(".dmp"): failed.append("crash"); print("FAIL a crash file from", w.name, f, os.path.getsize(os.path.join(folder, f))); shutil.copy(os.path.join(folder, f), f"{SHOTS}/{w.name}-{f}")


def until(what, seconds=20):
    end = time.time() + seconds
    while True:
        r = what()
        if r or time.time() > end: return r
        time.sleep(0.4)


box = PretendDropbox()
a, b = Wren("A", 9601), Wren("B", 9602)
try:
    a.start(box, "chrome://bookmarks/"); b.start(box, "chrome://bookmarks/", "data:text/html,<title>x</title>")
    for w in (a, b): w.open("chrome://settings/devices", "chrome://settings")
    time.sleep(2)
    a.mark("const f = await b.create({parentId: bar, title: 'Recipes'}); await b.create({parentId: f.id, title: 'Soup', url: 'https://example.com/soup'}); await b.create({parentId: bar, title: 'Both', url: 'https://example.org/both'});")
    b.mark("await b.create({parentId: bar, title: 'Both', url: 'https://example.org/both'}); await b.create({parentId: bar, title: 'Only on B', url: 'https://example.net/b'});")
    print("A has", a.marks()); print("B has", b.marks())
    say("Connect Dropbox" in a.text(), "the page offers to connect Dropbox", a.text()[:120]); a.shot("1-off")

    # The first device.
    a.click("#connect")
    say(until(lambda: a.stage() == "new_words"), "signing in leads to the 12 words", a.state())
    words = a.state().get("words") or []
    say(len(words) == 12, "there are 12 words", len(words))
    say(not any("47613" in u or "oauth2" in u for u in a.urls()), "the Dropbox tab closed by itself", a.urls())
    a.shot("2-words"); a.click("#wordsKept")
    say(until(lambda: a.stage() == "on" and a.state().get("lastSync")), "the first device is on", a.state()); a.shot("3-on")
    if not a.ask("/json/version"): raise SystemExit("Wren closed by itself")

    # What left the computer, read with a decoder that isn't Wren's.
    names = [n for n in box.files if n.endswith(".wren")]
    raw = b"".join(v[0] for v in box.files.values())
    say(names and not any(s in raw for s in (b"Soup", b"example", b"Recipes", b"chrome", b"items")), "nothing readable reaches Dropbox", names)
    for n in names:
        name = n.removeprefix("/v1/").removesuffix(".wren")
        try: content = json.loads(unlock(words, name, box.files[n][0])); ok = content.get("v") == 1
        except Exception as e: content, ok = repr(e), False
        say(ok, f"the 12 words open {name.split('/')[0]}", json.dumps(content)[:200])
        if name.startswith("bookmarks") and ok: say("Soup" in json.dumps(content), "the bookmarks are in it")

    # The second device.
    b.click("#connect")
    say(until(lambda: b.stage() == "needs_words"), "the second device asks for the words", b.state())
    b.shot("4-type-words")
    say(b.js("chrome://settings", "import('chrome://resources/js/cr.js').then(m => m.sendWithPromise('wrenSyncUseWords', 'wrong words here'))") is False, "wrong words are refused")
    swapped = [words[1], words[0], *words[2:]]
    if swapped != words: say(b.js("chrome://settings", f"import('chrome://resources/js/cr.js').then(m => m.sendWithPromise('wrenSyncUseWords', {json.dumps(' '.join(swapped))}))") is False, "the right words in the wrong order are refused")
    b.page(f"page.typedWords_ = {json.dumps('  ' + ' '.join(words).upper() + ' ')}; return 1;"); time.sleep(0.5); b.click("#useWords")
    say(until(lambda: b.stage() == "on" and b.state().get("lastSync")), "the right words turn it on, in capitals too", b.state())
    mine = until(lambda: (lambda m: m if any("Soup" in k for k in m) else None)(b.marks())) or b.marks()
    say(any(k.endswith("/Recipes/Soup") for k in mine), "the first device's bookmarks arrive, in their folder", mine)
    say(sum(len(v) for k, v in mine.items() if k.endswith("/Both")) == 1, "a bookmark both had isn't doubled")
    say(any(k.endswith("/Only on B") for k in mine), "its own bookmark is still there")
    a.sync(); say(any(k.endswith("/Only on B") for k in a.marks()), "and reaches the first device", a.marks())
    b.shot("5-on")

    # Changes, sent by themselves a few seconds later.
    a.mark("await b.update((await one('Soup')).id, {title: 'Tomato soup'}); await b.remove((await one('Both')).id); await b.move((await one('Only on B')).id, {parentId: bar, index: 0});")
    sent = box.revision
    say(until(lambda: box.revision > sent, 25), "a change is sent without pressing anything"); time.sleep(2); b.sync(); mine = b.marks()
    say(any(k.endswith("/Recipes/Tomato soup") for k in mine) and not any(k.endswith("/Soup") for k in mine), "a new name arrives", mine)
    say(not any(k.endswith("/Both") for k in mine), "a removed bookmark goes away")
    order = b.mark("return (await b.getChildren(bar)).map(x => x.title);")
    say(order == a.mark("return (await b.getChildren(bar)).map(x => x.title);") and order and order[0] == "Only on B", "the order is the same on both", order)

    # Settings and pinned tabs.
    before = b.pref("wren.link_preview"); a.set("wren.link_preview", not before); a.sync(); b.sync()
    say(b.pref("wren.link_preview") == (not before), "a setting changed on one changes on the other", (before, b.pref("wren.link_preview")))
    a.open("chrome://setup/", "chrome://setup"); a.js("chrome://setup", "chrome.send('pinApps', [['https://example.com/pinned']]); 1"); time.sleep(4)
    a.sync(); b.sync(); time.sleep(3)
    pins = [n for n in box.files if n.startswith("/v1/pins/")]
    say(any("example.com/pinned" in u for u in b.urls()), "a pinned tab shows up on the other device", (pins, b.urls()))

    # Open tabs of the other device.
    a.open("https://example.com/?left=open", "left=open"); a.sync(); b.sync()
    say("left=open" in json.dumps(b.state()["devices"]), "tabs open on one show on the other", json.dumps(b.state()["devices"])[:300])
    b.page("[...root.querySelectorAll('cr-button')].find(x => /Show tabs/.test(x.textContent))?.click(); return 1;"); time.sleep(1); b.shot("6-tabs")
    b.page("root.querySelector('.tab')?.click(); return 1;")
    say(until(lambda: any("left=open" in u for u in b.urls()), 10), "a click opens such a tab here")

    # Names.
    other = next((d["id"] for d in a.state()["devices"] if not d["isThis"]), None)
    a.js("chrome://settings", f"chrome.send('wrenSyncRename', [{json.dumps(other)}, 'Kitchen laptop']); 1"); time.sleep(3); b.sync()
    say(any(d["isThis"] and d["name"] == "Kitchen laptop" for d in b.state()["devices"]), "a new name for a device reaches it", b.state()["devices"])
    say(all(d.get("lastSync", 0) > 1.7e12 for d in b.state()["devices"]), "every device says when it last synced")

    # Dropbox stops halfway: the first file arrives, the next doesn't.
    a.mark("await b.create({parentId: bar, title: 'Halfway', url: 'https://example.com/halfway'});"); a.set("wren.link_preview", before); time.sleep(1); a.sync()
    box.trouble.append(["/2/files/download", 1, 400]); b.click("#syncNow"); time.sleep(4)
    say(not box.trouble, "Dropbox failed once in the middle", b.state().get("problem"))
    b.sync(); say(any(k.endswith("/Halfway") for k in b.marks()) and b.pref("wren.link_preview") == before, "everything still arrives afterwards", (b.pref("wren.link_preview"), before, b.marks()))

    # No connection.
    box.down(); a.mark("await b.create({parentId: bar, title: 'While offline', url: 'https://example.com/offline'});"); a.click("#syncNow")
    say(until(lambda: a.state().get("problem") == "offline", 25), "it says when Dropbox can't be reached", a.state().get("problem")); a.shot("7-offline")
    box.up(); a.sync(); b.sync(); say(any(k.endswith("/While offline") for k in b.marks()), "what changed meanwhile arrives later")

    # The files were deleted in Dropbox by hand.
    box.files.clear(); a.sync(); b.sync(); a.sync()
    say("/v1/vault.json" in box.files and len(box.files) > 5 and len(a.marks()) == len(b.marks()) > 3, "emptying the Dropbox folder loses nothing", sorted(box.files))

    # Opened again.
    count = len(a.marks()); a.stop(); a.start(box, "chrome://bookmarks/"); a.open("chrome://settings/devices", "chrome://settings")
    say(until(lambda: a.stage() == "on", 20), "it stays connected after a restart", a.stage()); a.sync(); say(len(a.marks()) == count, "with the same bookmarks", (count, a.marks()))

    # Taken off the list.
    count = len(b.marks()); a.js("chrome://settings", f"chrome.send('wrenSyncRemove', [{json.dumps(other)}]); 1"); time.sleep(4); b.click("#syncNow")
    say(until(lambda: b.stage() == "off"), "a removed device stops syncing", b.state()); b.shot("8-removed")
    say(len(b.marks()) == count, "and keeps its bookmarks"); time.sleep(3); a.sync(); a.sync()
    say(not any(other in n for n in box.files), "its files are gone from Dropbox", sorted(box.files))
    say(len(a.state()["devices"]) == 1, "and it isn't in the list", a.state()["devices"])

    # Stopping.
    a.click("#disconnect"); time.sleep(0.5); a.click("#disconnect")
    say(until(lambda: a.stage() == "off"), "stopping works"); time.sleep(3)
    say("/2/auth/token/revoke" in box.asked and not box.tokens, "Dropbox forgets the sign-in", box.tokens)
    say(any(k.endswith("/While offline") for k in a.marks()), "and the bookmarks stay")
finally:
    for w in (a, b):
        try: w.stop()
        except Exception as e: print("closing", w.name, e)
    crashes()
print(f"RESULT {len(failed)} failed", failed, flush=True)
sys.exit(bool(failed))
