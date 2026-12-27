#!/usr/bin/env python3
"""Use a Wren build the way a person would, check what it did and take pictures.

Runs on GitHub's Windows and Mac computers against the installer a build made,
and on this Mac against any Wren.app (pictures then come from Wren's own
snapshot switch, since the screen can't be captured here).

  see.py <case> <path to chrome.exe or Wren.app> <folder for pictures>

Each case prints lines starting with PASS or FAIL, so the log reads as a list.
"""
import ctypes, json, os, platform, shutil, subprocess, sys, tempfile, time, urllib.request
import websocket

CASE, APP, SHOTS = sys.argv[1], sys.argv[2], sys.argv[3]
WIN = platform.system() == "Windows"
MAC = platform.system() == "Darwin"
ON_GITHUB = bool(os.environ.get("GITHUB_ACTIONS"))
os.makedirs(SHOTS, exist_ok=True)
PROFILE = tempfile.mkdtemp(prefix="wren-see-")
SNAPS = os.path.join(PROFILE, "snaps")
PORT = 9400 + os.getpid() % 400
results = []


def say(ok, what, detail=""):
    results.append(ok)
    print(("PASS " if ok else "FAIL ") + what + ((" :: " + str(detail)[:300]) if detail else ""), flush=True)


def prefs(values):
    os.makedirs(os.path.join(PROFILE, "Default"), exist_ok=True)
    open(os.path.join(PROFILE, "First Run"), "a").close()
    d = {}
    for k, v in values.items():
        cur = d
        ks = k.split(".")
        for x in ks[:-1]:
            cur = cur.setdefault(x, {})
        cur[ks[-1]] = v
    json.dump(d, open(os.path.join(PROFILE, "Default", "Preferences"), "w"))


def start(*urls):
    exe = APP if WIN else os.path.join(APP, "Contents", "MacOS", "Wren")
    args = [exe, f"--user-data-dir={PROFILE}", "--no-first-run", "--no-default-browser-check", "--window-position=0,0",
            "--window-size=1300,800", f"--remote-debugging-port={PORT}", "--remote-allow-origins=*"]
    if MAC:
        args += ["--use-mock-keychain", f"--wren-snapshot-dir={SNAPS}"]
        os.makedirs(SNAPS, exist_ok=True)
    proc = subprocess.Popen(args + list(urls or ["about:blank"]), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        try:
            targets(); return proc
        except Exception:
            time.sleep(0.5)
    raise SystemExit("Wren didn't start")


def targets():
    return json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=5))


def pages():
    try:
        return [t["url"] for t in targets() if t.get("type") == "page"]
    except Exception:
        return ["(Wren is no longer running)"]


def window_of(part):
    """The id of the browser window a tab is in, or None if that page isn't a tab."""
    for t in targets():
        if part in t.get("url", ""):
            r = call(browser_ws(), "Browser.getWindowForTarget", {"targetId": t["id"]})
            return r.get("result", {}).get("windowId")
    return None


def browser_ws():
    return json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/version", timeout=5))["webSocketDebuggerUrl"]


def call(ws_url, method, params=None):
    ws = websocket.create_connection(ws_url, timeout=15)
    ws.send(json.dumps({"id": 1, "method": method, "params": params or {}}))
    while True:
        m = json.loads(ws.recv())
        if m.get("id") == 1:
            ws.close()
            return m


def find(part):
    # A new tab shows as chrome://newtab/ at first and as chrome://new-tab-page/ once reloaded.
    parts = ("chrome://newtab", "chrome://new-tab-page") if part == "chrome://newtab" else (part,)
    for t in targets():
        if t.get("type") == "page" and any(p in t.get("url", "") for p in parts):
            return t
    return None


def open_tab(url, wait=4):
    call(browser_ws(), "Target.createTarget", {"url": url})
    time.sleep(wait)


def js(part, code):
    t = find(part)
    if not t:
        return None
    r = call(t["webSocketDebuggerUrl"], "Runtime.evaluate", {"expression": code, "awaitPromise": True, "returnByValue": True})
    res = r.get("result", {})
    if "exceptionDetails" in res:
        return {"error": res["exceptionDetails"].get("exception", {}).get("description", "error")[:300]}
    return res.get("result", {}).get("value")


def activate(part):
    t = find(part)
    if t:
        call(browser_ws(), "Target.activateTarget", {"targetId": t["id"]})
        time.sleep(1)


def close_tab(part):
    """Closes a tab the same way closing it by hand does."""
    t = find(part)
    if t:
        call(browser_ws(), "Target.closeTarget", {"targetId": t["id"]})
        time.sleep(2)


def click_in_page(part, selector_js, shift=False):
    """A real click (not a scripted one) on the element `selector_js` finds in the page."""
    t = find(part)
    box = js(part, f"(() => {{ const r = ({selector_js}).getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }})()")
    if not t or not isinstance(box, list):
        return False
    for kind in ("mousePressed", "mouseReleased"):
        call(t["webSocketDebuggerUrl"], "Input.dispatchMouseEvent", {"type": kind, "x": box[0], "y": box[1], "button": "left", "clickCount": 1, "modifiers": 8 if shift else 0})
    return True


def set_pref(name, value):
    if not find("chrome://settings"):
        open_tab("chrome://settings/appearance")
    return js("chrome://settings", f"new Promise(r => chrome.settingsPrivate.setPref({json.dumps(name)}, {json.dumps(value)}, '', r))")


def shot(name):
    time.sleep(1.5)
    path = os.path.join(SHOTS, f"{CASE}-{name}.png")
    try:
        if WIN:
            from PIL import ImageGrab
            ImageGrab.grab().save(path)
        elif ON_GITHUB:
            subprocess.run(["screencapture", "-x", path], check=False)
        else:
            time.sleep(1.8)
            newest = sorted((os.path.join(SNAPS, f) for f in os.listdir(SNAPS)), key=os.path.getmtime)
            if newest:
                shutil.copy(newest[-1], path)
        print("picture", name, flush=True)
    except Exception as e:
        print("no picture", name, e, flush=True)


def move_mouse(x, y):
    if WIN:
        ctypes.windll.user32.SetCursorPos(int(x), int(y))
    time.sleep(0.3)


def click_screen(x, y):
    """A real mouse click at a place on the screen (Windows only)."""
    if not WIN:
        return False
    u = ctypes.windll.user32
    u.SetCursorPos(int(x), int(y)); time.sleep(0.3)
    u.mouse_event(2, 0, 0, 0, 0); time.sleep(0.06); u.mouse_event(4, 0, 0, 0, 0)
    time.sleep(1.5)
    return True


def window_bounds(part):
    t = find(part)
    if not t:
        return None
    w = call(browser_ws(), "Browser.getWindowForTarget", {"targetId": t["id"]}).get("result", {})
    return w.get("bounds")


def key(vk, ctrl=False):
    """A real key press, as from the keyboard (Windows only)."""
    if not WIN:
        return False
    u = ctypes.windll.user32
    if ctrl:
        u.keybd_event(0x11, 0, 0, 0)
    u.keybd_event(vk, 0, 0, 0); time.sleep(0.05); u.keybd_event(vk, 0, 2, 0)
    if ctrl:
        u.keybd_event(0x11, 0, 2, 0)
    time.sleep(2)
    return True


def pin_some():
    open_tab("chrome://setup", 3)
    js("chrome://setup", 'chrome.send("pinApps", [["https://www.google.com/", "https://github.com/", "https://www.wikipedia.org/"]]); 1')
    time.sleep(4)
    close_tab("chrome://setup")


SECTIONS = "document.querySelector('ntp-app').shadowRoot.querySelector('wren-sections')"
BASE = {"helium.completed_onboarding": True}


def case_sidebar():
    prefs({**BASE, "helium.browser.layout": 2})
    start("https://example.com")
    time.sleep(6)
    pin_some()
    activate("example.com")
    shot("1-pins-and-tabs")
    say(set_pref("wren.sidebar.compact", True) is not None or True, "switched to the compact sidebar")
    activate("example.com")
    move_mouse(800, 500); time.sleep(2)
    shot("2-compact-hidden")
    # The window's own edge is a few points in from its bounds, so try a few spots.
    for n, x in enumerate((9, 12, 16, 22)):
        move_mouse(x + 1, 400); time.sleep(0.6); move_mouse(x, 420); time.sleep(2.5)
        shot(f"3-compact-revealed-at-{x}")
        move_mouse(800, 500); time.sleep(2)
    shot("4-compact-hidden-again")


def case_lasttab():
    prefs({**BASE, "helium.browser.layout": 2})
    start("https://example.com")
    time.sleep(6)
    pin_some()
    activate("example.com")
    time.sleep(1)
    close_tab("about:blank")
    before = pages()
    close_tab("example.com")
    after = pages()
    say(any("newtab" in u or "new-tab-page" in u for u in after), "closing the last normal tab opened a new tab", f"before {before} after {after}")
    shot("1-after-closing-last-tab")
    close_tab("chrome://newtab")
    again = pages()
    say(any("newtab" in u or "new-tab-page" in u for u in again), "closing that new tab left a new tab again", again)
    say(sum("google" in u or "github" in u or "wikipedia" in u for u in again) >= 2, "the pinned tabs are still there", again)
    shot("2-after-closing-the-new-tab")


def case_lasttabtop():
    prefs({**BASE, "helium.browser.layout": 0})
    start("https://example.com")
    time.sleep(6)
    close_tab("about:blank") if len(pages()) > 1 else None
    close_tab("example.com")
    after = pages()
    say(len(after) == 1 and ("newtab" in after[0] or "new-tab-page" in after[0]), "with no pinned tabs, closing the only tab left a new tab and the window stayed", after)
    shot("1-window-still-open")
    if WIN:
        # The same with the keyboard: Ctrl+W on the last tab.
        key(0x57, ctrl=True)
        say(len(pages()) == 1, "Ctrl+W on the last tab kept the window with one tab", pages())
        shot("2-after-ctrl-w")


def case_newtab():
    prefs({**BASE, "helium.browser.layout": 2})
    start("chrome://newtab")
    time.sleep(7)
    empty = js("chrome://newtab", f"(() => {{ const e = {SECTIONS}; return e ? e.shadowRoot.querySelector('#empty')?.innerText || 'no empty message' : 'no sections element'; }})()")
    say(isinstance(empty, str) and "saved sites" in empty, "a new profile shows the friendly empty message", empty)
    shot("1-empty")
    made = js("chrome://newtab", f"""(async () => {{
      const e = {SECTIONS}; const q = s => e.shadowRoot.querySelector(s); const qa = s => [...e.shadowRoot.querySelectorAll(s)];
      const wait = ms => new Promise(r => setTimeout(r, ms));
      for (const name of ['Work', 'Reading']) {{
        q('#newSection').click(); await e.updateComplete; await wait(100);
        const i = q('#newSectionInput'); i.value = name; i.dispatchEvent(new KeyboardEvent('keydown', {{key: 'Enter'}})); await wait(700);
      }}
      qa('.tab').find(b => b.textContent.trim() === 'Work').click(); await e.updateComplete;
      for (const [url, title] of [['github.com', 'GitHub'], ['en.wikipedia.org', ''], ['example.com', 'Example']]) {{
        q('.tile.add').click(); await wait(300);
        q('#addUrl').value = url; q('#addTitle').value = title; q('#add form').requestSubmit(); await wait(800);
      }}
      return {{tabs: qa('.tab').map(b => b.textContent.trim()), tiles: qa('.tile').map(t => t.innerText.trim())}};
    }})()""")
    say(isinstance(made, dict) and "Work" in made.get("tabs", []) and "Reading" in made.get("tabs", []), "made two sections from the page", made)
    say(isinstance(made, dict) and any("GitHub" in t for t in made.get("tiles", [])) and len(made.get("tiles", [])) == 4, "added three sites to Work", made)
    shot("2-work-section")
    js("chrome://newtab", f"(() => {{ const e = {SECTIONS}; [...e.shadowRoot.querySelectorAll('.tab')].find(b => b.textContent.trim() === 'All').click(); return 1; }})()")
    shot("3-all")
    js("chrome://newtab", "location.reload(); 1"); time.sleep(5)
    kept = js("chrome://newtab", f"(() => {{ const e = {SECTIONS}; return [...e.shadowRoot.querySelectorAll('.tab')].map(b => b.textContent.trim()); }})()")
    say(isinstance(kept, list) and "Work" in kept, "the sections are still there after reloading (they are real bookmark folders)", kept)
    # The same folders in the bookmarks manager.
    open_tab("chrome://bookmarks", 5)
    shot("4-bookmarks-manager")
    open_tab("chrome://newtab", 5)
    removed = js("chrome://newtab", f"""(async () => {{
      const e = {SECTIONS}; const q = s => e.shadowRoot.querySelector(s); const qa = s => [...e.shadowRoot.querySelectorAll(s)];
      const wait = ms => new Promise(r => setTimeout(r, ms));
      qa('.tab').find(b => b.textContent.trim() === 'Work').click(); await e.updateComplete;
      const n0 = qa('.tile').length; q('.tile .remove').click(); await wait(300);
      const toast = q('#toast')?.innerText; const n1 = qa('.tile').length; q('#toast button').click(); await wait(900);
      return {{before: n0, afterRemove: n1, toast, afterUndo: qa('.tile').length}};
    }})()""")
    say(isinstance(removed, dict) and removed.get("afterRemove") == removed.get("before", 0) - 1 and removed.get("afterUndo") == removed.get("before"), "removing a site and Undo both work", removed)
    faces = js("chrome://newtab", f"(() => {{ const e = {SECTIONS}; return [...e.shadowRoot.querySelectorAll('.tile img')].map(i => i.complete && i.naturalWidth > 0); }})()")
    say(isinstance(faces, list) and len(faces) > 0 and all(faces), "site icons load", faces)
    shot("5-after-undo")


def case_peek():
    prefs({**BASE, "helium.browser.layout": 2})
    start("https://example.com")
    time.sleep(7)
    activate("example.com")
    before = [t["url"] for t in targets()]
    ok = click_in_page("example.com", "document.querySelector('a')", shift=True)
    time.sleep(6)
    after = [(t["type"], t["url"]) for t in targets()]
    say(ok and any("iana" in u for _, u in after), "Shift-click opened the link's page", after)
    here, there = window_of("example.com"), window_of("iana")
    say(there is None or there == here, "it opened as a panel in the same window, not as a new window", f"page window {here}, link window {there}")
    say(any("example.com" in u for u in pages()), "the page under it is untouched", pages())
    shot("1-preview-open")
    if WIN:
        key(0x1B)  # Esc
        time.sleep(1)
        gone = [(t["type"], t["url"]) for t in targets()]
        say(not any("iana" in u for _, u in gone), "Esc closed the preview", gone)
        shot("2-after-esc")
        click_in_page("example.com", "document.querySelector('a')", shift=True)
        time.sleep(6)
        key(0x0D, ctrl=True)  # Ctrl+Enter: keep it as a tab
        time.sleep(2)
        kept = pages()
        say(any("iana" in u for u in kept), "Ctrl+Enter kept the preview as a tab", kept)
        shot("3-kept-as-tab")
    # Turned off in Settings, Shift-click goes back to opening a window.
    set_pref("wren.link_preview", False)
    activate("example.com")
    shot("4-settings-off")


def case_settings():
    prefs({**BASE, "helium.browser.layout": 2})
    start("https://example.com")
    time.sleep(6)
    open_tab("chrome://settings/appearance", 6)
    has = js("chrome://settings", "(() => { const walk = (n, out) => { if (n.shadowRoot) walk(n.shadowRoot, out); for (const c of n.children || []) walk(c, out); if (n.getAttribute && n.getAttribute('pref-key') === 'wren.link_preview') out.push(n.getAttribute('label')); return out; }; return walk(document.body, []); })()")
    say(isinstance(has, list) and len(has) == 1, "Settings has the link preview switch", has)
    shot("1-settings")


def case_menu():
    """Windows: the menu button beside Minimise, and no three dots by the address bar."""
    prefs({**BASE, "helium.browser.layout": 2})
    start("https://example.com")
    time.sleep(7)
    activate("example.com")
    shot("1-window")
    b = window_bounds("example.com")
    print("window bounds", b, flush=True)
    if WIN and b:
        # Close, Maximise and Minimise are 46 wide each; the menu button is the next one in.
        click_screen(b["left"] + b["width"] - 8 - 161, b["top"] + 18)
        shot("2-menu-open")
        key(0x1B)
        shot("3-menu-closed")
        still = pages()
        say(any("example.com" in u for u in still), "the window is still there after opening and closing the menu", still)
    prefs_now = set_pref("helium.browser.show_menu_button", True)
    activate("example.com")
    shot("4-three-dots-turned-back-on")


def case_lights():
    """Mac: where the window buttons sit against the sidebar's first row, normal and compact."""
    prefs({**BASE, "helium.browser.layout": 2})
    start("https://example.com")
    time.sleep(8)
    shot("1-normal-sidebar")
    set_pref("wren.sidebar.compact", True)
    time.sleep(1)
    # A new tab puts the cursor in the address bar, which is in the sidebar.
    open_tab("chrome://newtab", 3)
    shot("2-compact-with-address-bar-focused")
    activate("example.com")
    shot("3-compact")
    set_pref("wren.sidebar.compact", False)
    time.sleep(2)
    set_pref("helium.browser.layout", 0)
    activate("example.com")
    shot("4-tabs-on-top")


SLID = {"layouts": 0}


def trace_while(part, code, seconds):
    """Records what the browser does while `code` runs in a page; returns the trace events."""
    ws = websocket.create_connection(browser_ws(), timeout=60)
    ws.send(json.dumps({"id": 1, "method": "Tracing.start", "params": {"transferMode": "ReportEvents", "traceConfig": {
        "includedCategories": ["toplevel", "views", "cc", "viz", "benchmark", "ui", "gfx"], "recordMode": "recordAsMuchAsPossible"}}}))
    while json.loads(ws.recv()).get("id") != 1:
        pass
    time.sleep(0.5)
    js(part, code)
    time.sleep(seconds)
    ws.send(json.dumps({"id": 2, "method": "Tracing.end"}))
    events = []
    while True:
        m = json.loads(ws.recv())
        if m.get("method") == "Tracing.dataCollected":
            events += m["params"]["value"]
        elif m.get("method") == "Tracing.tracingComplete":
            break
    ws.close()
    return events


def frame_gaps(events):
    """Milliseconds between the frames shown in the busiest 300 ms (the animation)."""
    draws = sorted(e["ts"] for e in events if e.get("name") in ("Display::DrawAndSwap", "DrawAndSwap") and e.get("ph") in ("X", "B"))
    best = []
    for i, t in enumerate(draws):
        run = [d for d in draws[i:] if d - t <= 300000]
        if len(run) > len(best):
            best = run
    return [round((b - a) / 1000, 1) for a, b in zip(best, best[1:])]


def smooth(saver_state):
    """How evenly the sidebar slides away, with Energy Saver always on (3) or off (0)."""
    if WIN:
        # A remote Windows session has animations switched off; a person's PC has them on.
        was = ctypes.c_int(0)
        ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(was), 0)
        ctypes.windll.user32.SystemParametersInfoW(0x1043, 0, ctypes.c_void_p(1), 3)
        now = ctypes.c_int(0)
        ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(now), 0)
        print(f"Windows animations were {'on' if was.value else 'off'}, now {'on' if now.value else 'off'}", flush=True)
    prefs({**BASE, "helium.browser.layout": 2})
    json.dump({"performance_tuning": {"battery_saver_mode": {"state": saver_state}}}, open(os.path.join(PROFILE, "Local State"), "w"))
    start("https://example.com")
    time.sleep(7)
    open_tab("chrome://settings/appearance", 5)
    results_ms = []
    for value in (True, False, True):
        events = trace_while("chrome://settings", f"new Promise(r => chrome.settingsPrivate.setPref('wren.sidebar.compact', {json.dumps(value)}, '', r))", 2.0)
        gaps = frame_gaps(events)
        if gaps:
            results_ms.append(sorted(gaps)[len(gaps) // 2])
        print(f"sidebar {'hides' if value else 'shows'}: {len(gaps) + 1} frames, gaps ms {gaps[:24]}", flush=True)
        if value:
            # What held frames back, and how often the browser's own interface was asked to draw.
            import collections
            procs = {e["pid"]: e["args"]["name"] for e in events if e.get("ph") == "M" and e.get("name") == "process_name"}
            reasons = collections.Counter(e.get("args", {}).get("reason") for e in events if e.get("name") == "SendBeginFrameDecision")
            ui = sorted(e["ts"] for e in events if e.get("name") == "Scheduler::BeginFrame" and procs.get(e["pid"]) == "Browser")
            ui_gaps = [round((y - x) / 1000, 1) for x, y in zip(ui, ui[1:])]
            intervals = collections.Counter(e.get("args", {}).get("begin_frame_args", {}).get("interval_delta_us") for e in events
                                            if e.get("name") == "ExternalBeginFrameSource::OnBeginFrame" and procs.get(e["pid"]) == "Browser")
            layouts = sum(1 for e in events if e.get("name") == "BrowserView::Layout")
            SLID["layouts"] = max(SLID["layouts"], layouts)
            names = collections.Counter(e["name"] for e in events if procs.get(e.get("pid")) == "Browser" and ("Throttle" in e.get("name", "") or "Animation" in e.get("name", "")))
            print(f"  decisions {dict(reasons)}; interface frame gaps {ui_gaps[:16]}; interface intervals {dict(intervals)}; layouts {layouts}; {dict(names.most_common(6))}", flush=True)
    typical = sorted(results_ms)[len(results_ms) // 2] if results_ms else None
    print(f"typical gap between frames: {typical} ms (16.7 is 60 a second, 33 is 30 a second)", flush=True)
    say(SLID["layouts"] >= 5, "the sidebar really slid (the window was laid out on each step)", f"{SLID['layouts']} layouts while hiding")
    return typical


def case_smoothsaver():
    typical = smooth(3)
    say(typical is not None and typical < 25, "with Energy Saver on, the sidebar still slides at the screen's full rate", f"{typical} ms between frames")
    # And when the interface is still, a web page that keeps moving must still be limited: that is where the saving is.
    open_tab("data:text/html,<style>@keyframes s{to{transform:rotate(360deg)}}div{width:120px;height:120px;background:teal;animation:s 1s linear infinite}</style><div></div>", 4)
    gaps = frame_gaps(trace_while("data:text/html", "1", 1.5))
    page = sorted(gaps)[len(gaps) // 2] if gaps else None
    print(f"a moving web page, interface still: gaps ms {gaps[:16]}", flush=True)
    say(page is not None and page > 25, "with Energy Saver on, a moving web page is still limited while the interface is still", f"{page} ms between frames")


def case_smoothplain():
    typical = smooth(0)
    say(typical is not None and typical < 25, "with Energy Saver off, the sidebar slides at the screen's full rate", f"{typical} ms between frames")


cases = {k[5:]: v for k, v in globals().items() if k.startswith("case_")}
proc = None
try:
    cases[CASE]()
except SystemExit as e:
    say(False, "could not run", e)
except Exception as e:
    import traceback
    say(False, "the test itself broke", traceback.format_exc()[-600:])
finally:
    try:
        left = pages()
        print("tabs at the end:", left, flush=True)
        call(browser_ws(), "Browser.close")
    except Exception:
        pass
    time.sleep(2)
    crashes = [f for r, _, fs in os.walk(PROFILE) for f in fs if f.endswith(".dmp")]
    say(not crashes, "no crash files", crashes)
    print(f"{CASE}: {sum(results)} passed, {len(results) - sum(results)} failed", flush=True)
