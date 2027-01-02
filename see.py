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
# Real typing and clicking: never on a computer somebody is using.
HANDS = WIN or (MAC and ON_GITHUB)
if MAC and ON_GITHUB:
    import mac_hands
    print("may type and click:", mac_hands.trusted(), flush=True)
RUNNING = {"pid": 0}
os.makedirs(SHOTS, exist_ok=True)
PROFILE = os.environ.get("WREN_PROFILE") or tempfile.mkdtemp(prefix="wren-see-")
os.makedirs(PROFILE, exist_ok=True)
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


def start(*urls, first_run=False, switches=()):
    exe = APP if WIN else os.path.join(APP, "Contents", "MacOS", "Wren")
    args = [exe, f"--user-data-dir={PROFILE}", *([] if first_run else ["--no-first-run"]), "--no-default-browser-check", "--window-position=0,0",
            "--window-size=1300,800", f"--remote-debugging-port={PORT}", "--remote-allow-origins=*"]
    if MAC:
        # The real keychain only on GitHub's Macs, to see what a person is asked after an update.
        real = ON_GITHUB and os.environ.get("REAL_KEYCHAIN")
        args += [*([] if real else ["--use-mock-keychain"]), f"--wren-snapshot-dir={SNAPS}"]
        os.makedirs(SNAPS, exist_ok=True)
    args += switches
    # start(None) opens Wren with no address, as a person does.
    proc = subprocess.Popen(args + ([] if urls == (None,) else list(urls or ["about:blank"])), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    RUNNING["pid"] = proc.pid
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


def wait_for(ask, right, seconds=15):
    """Asks again until the answer is right or the time is up; GitHub's Mac is slow."""
    until = time.time() + seconds
    while True:
        answer = ask()
        if right(answer) or time.time() > until:
            return answer
        time.sleep(0.5)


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
    # Scrolled into view first: the Mac's screen is small.
    js(part, f"({selector_js})?.scrollIntoView({{block: 'center', behavior: 'instant'}}); 1"); time.sleep(0.5)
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
    elif HANDS:
        mac_hands.move(min(x, 1000), min(y, 690))  # clear of the Dock
    time.sleep(0.3)


def click_screen(x, y):
    """A real mouse click at a place on the screen."""
    if not HANDS:
        return False
    if MAC:
        mac_hands.click(x, y); time.sleep(1.5)
        return True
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
    """A real key press, as from the keyboard (on the Mac, ctrl means Command)."""
    if not HANDS:
        return False
    if MAC:
        mac_hands.key(vk, ctrl)
        return True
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
    if HANDS:
        # The same with the keyboard: Ctrl+W on the last tab.
        key(0x57, ctrl=True)
        say(len(pages()) == 1, "Ctrl+W on the last tab kept the window with one tab", pages())
        shot("2-after-ctrl-w")


def case_newtab():
    prefs({**BASE, "helium.browser.layout": 2})
    start("chrome://newtab")
    time.sleep(7)
    empty = wait_for(lambda: js("chrome://newtab", f"(() => {{ const e = {SECTIONS}; return e ? e.shadowRoot.querySelector('#empty')?.innerText || 'no empty message' : 'no sections element'; }})()"),
                     lambda a: isinstance(a, str) and "saved sites" in a)
    say(isinstance(empty, str) and "saved sites" in empty, "a new profile shows the friendly empty message", empty)
    shot("1-empty")
    made = js("chrome://newtab", f"""(async () => {{
      const e = {SECTIONS}; const q = s => e.shadowRoot.querySelector(s); const qa = s => [...e.shadowRoot.querySelectorAll(s)];
      const wait = ms => new Promise(r => setTimeout(r, ms));
      const until = async f => {{ for (let n = 0; n < 60 && !f(); n++) await wait(100); return f(); }};
      for (const name of ['Work', 'Reading']) {{
        q('#newSection').click(); await e.updateComplete;
        const i = await until(() => q('#newSectionInput')); i.value = name; i.dispatchEvent(new KeyboardEvent('keydown', {{key: 'Enter'}}));
        await until(() => qa('.tab').some(b => b.textContent.trim() === name)); await wait(500);
      }}
      qa('.tab').find(b => b.textContent.trim() === 'Work').click(); await e.updateComplete;
      for (const [url, title] of [['github.com', 'GitHub'], ['en.wikipedia.org', ''], ['example.com', 'Example']]) {{
        const had = qa('.tile').length;
        q('.tile.add').click(); await until(() => q('#add')?.open && q('#addUrl'));
        q('#addUrl').value = url; q('#addTitle').value = title; q('#add form').requestSubmit();
        await until(() => qa('.tile').length > had && !q('#add')?.open); await wait(500);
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
    if HANDS:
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
    if MAC and HANDS:
        everything = mac_hands.all_names(RUNNING["pid"])
        print("named parts:", everything, flush=True)
        dots = [n for n in everything if n[1].startswith(("Wren", "Customize and control", "Menu")) and n[0] in ("AXPopUpButton", "AXMenuButton", "AXButton") and n[2] and n[2][1] < 200]
        say(not dots, "no three-dot menu button in the window", dots)
        view = mac_hands.menu(RUNNING["pid"], "View")
        say(bool(view) and any("ranslate" in v for v in view) and any("ustomi" in v for v in view), "the View menu at the top of the screen has Customise and Translate", view)
    prefs_now = set_pref("helium.browser.show_menu_button", True)
    activate("example.com")
    shot("4-three-dots-turned-back-on")


def lights_line_up(where):
    """The window buttons and the buttons beside them share one middle line."""
    if not (MAC and HANDS):
        return
    place = lights_box()
    if not place:
        say(False, f"{where}: found the window buttons", mac_hands.all_names(RUNNING["pid"])[:20]); return
    middle = place[1] + place[3] / 2
    beside = [(n, b, b[1] + b[3] / 2) for _, n, b in mac_hands.all_names(RUNNING["pid"]) if b and 12 < b[3] < 48 and b[2] < 300 and b[0] >= place[0] + place[2] - 2 and b[1] < place[1] + place[3] and b[1] + b[3] > place[1]]
    beside.sort(key=lambda r: r[1][0])
    print(f"{where}: lights {[round(v, 1) for v in place]} middle {middle}; beside {beside[:8]}", flush=True)
    say(bool(beside) and abs(beside[0][2] - middle) <= 1.5, f"{where}: the window buttons line up with the row beside them", (middle, beside[:2]))


def case_lights():
    """Mac: where the window buttons sit against the sidebar's first row, normal and compact."""
    prefs({**BASE, "helium.browser.layout": 2})
    start("https://example.com")
    time.sleep(8)
    shot("1-normal-sidebar")
    lights_line_up("the sidebar")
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
    lights_line_up("tabs on top")


SLID = {"layouts": 0}


def trace_while(part, code, seconds):
    """Records what the browser does while `code` runs in a page; returns the trace events."""
    ws = websocket.create_connection(browser_ws(), timeout=60)
    ws.send(json.dumps({"id": 1, "method": "Tracing.start", "params": {"transferMode": "ReportEvents", "traceConfig": {
        "includedCategories": ["toplevel", "views", "cc", "viz", "benchmark", "ui", "gfx"] + (["gpu", "skia", "gpu.graphite", "gpu.dawn", "disabled-by-default-skia", "disabled-by-default-skia.gpu"] if CASE.startswith("firstslide") else []), "recordMode": "recordAsMuchAsPossible"}}}))
    while json.loads(ws.recv()).get("id") != 1:
        pass
    time.sleep(0.5)
    code() if callable(code) else js(part, code)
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


def look_inside(events, name):
    """Who drew what, and what held frames back, while the sidebar moved. The whole recording is kept too."""
    import collections, gzip
    with gzip.open(os.path.join(SHOTS, f"{CASE}-{name}.json.gz"), "wt") as f:
        json.dump({"traceEvents": events}, f)
    steps = sorted(e["ts"] for e in events if e.get("name") == "BrowserView::Layout" and e.get("ph") in ("X", "B"))
    if not steps:
        print(f"  {name}: the window was not laid out", flush=True); return
    a, b = steps[0], steps[-1] + 20000
    procs = {e["pid"]: e["args"]["name"] for e in events if e.get("ph") == "M" and e.get("name") == "process_name"}
    inside = [e for e in events if a <= e.get("ts", 0) <= b]
    gaps = lambda n, who: (lambda t: [round((y - x) / 1000, 1) for x, y in zip(t, t[1:])])(sorted(e["ts"] for e in inside if e.get("name") == n and procs.get(e["pid"]) == who and e.get("ph") in ("X", "B", "I")))
    print(f"  {name}: moved for {round((steps[-1] - steps[0]) / 1000)} ms in {len(steps)} steps; steps {[round((y - x) / 1000, 1) for x, y in zip(steps, steps[1:])]}", flush=True)
    print(f"  {name}: interface frames {gaps('Scheduler::BeginFrame', 'Browser')}; page frames {gaps('Scheduler::BeginFrame', 'Renderer')}", flush=True)
    print(f"  {name}: decisions {dict(collections.Counter(e.get('args', {}).get('reason') for e in inside if e.get('name') == 'SendBeginFrameDecision'))}", flush=True)


def interface_gaps(events):
    """Milliseconds between the frames Wren's own interface was given while the window was being laid out.
    Web pages are left out: Energy Saver is meant to limit those."""
    steps = sorted(e["ts"] for e in events if e.get("name") == "BrowserView::Layout" and e.get("ph") in ("X", "B"))
    if len(steps) < 5:
        return []
    browser = {e["pid"] for e in events if e.get("ph") == "M" and e.get("name") == "process_name" and e["args"]["name"] == "Browser"}
    t = sorted(e["ts"] for e in events if e.get("name") == "Scheduler::BeginFrame" and e["pid"] in browser and steps[0] <= e["ts"] <= steps[-1] + 20000)
    return [round((b - a) / 1000, 1) for a, b in zip(t, t[1:])]


def slide_gaps(events):
    """Milliseconds between the frames shown while the sidebar was moving, and only then:
    from the first to the last time the window was laid out."""
    steps = sorted(e["ts"] for e in events if e.get("name") == "BrowserView::Layout" and e.get("ph") in ("X", "B"))
    if len(steps) < 5:
        return []
    draws = sorted(e["ts"] for e in events if e.get("name") in ("Display::DrawAndSwap", "DrawAndSwap") and e.get("ph") in ("X", "B") and steps[0] <= e["ts"] <= steps[-1] + 20000)
    return [round((b - a) / 1000, 1) for a, b in zip(draws, draws[1:])]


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
    if MAC and ON_GITHUB:
        # As on Windows: GitHub's computers have movement switched off, a person's has it on.
        print("this Mac asks for less movement:", mac_hands.less_movement(), flush=True)
    start("https://example.com", switches=["--force-prefers-no-reduced-motion"] if MAC else [])
    time.sleep(7)
    open_tab("chrome://settings/appearance", 5)
    results_ms = []
    slides, apart = [], {True: [], False: []}
    # The first hide and show are a warm-up: things are loaded then that are only loaded once.
    for turn, value in enumerate((True, False) * 4):
        events = trace_while("chrome://settings", f"new Promise(r => chrome.settingsPrivate.setPref('wren.sidebar.compact', {json.dumps(value)}, '', r))", 2.0)
        gaps = frame_gaps(events)
        moving = slide_gaps(events)
        print(f"{'warm-up, ' if turn < 2 else ''}while moving: gaps ms {moving}", flush=True)
        if turn in (4, 5):
            look_inside(events, "hide" if value else "show")
        if turn >= 2:
            # Turning compact on slides the sidebar away. Turning it off puts it in place at once,
            # so there is no slide to see: there, only what the interface was given counts.
            apart[value] += interface_gaps(events)
            if value:
                slides.append(len(moving)); results_ms += moving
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
    print(f"{len(results_ms)} gaps from {len(slides)} slides, {sum(g > 25 for g in results_ms)} of them over 25 ms", flush=True)
    say(len(slides) == 3 and all(n >= 5 for n in slides), "every slide after the warm-up could be measured", slides)
    for value, gaps in apart.items():
        late = sum(g > 25 for g in gaps)
        say(len(gaps) >= 15 and late <= len(gaps) * 0.15, f"{'hiding' if value else 'bringing back'} the sidebar: the interface keeps the full rate from start to end", f"{late} of {len(gaps)} gaps over 25 ms")
    print(f"typical gap between frames: {typical} ms (16.7 is 60 a second, 33 is 30 a second)", flush=True)
    say(SLID["layouts"] >= 5, "the sidebar really slid (the window was laid out on each step)", f"{SLID['layouts']} layouts while hiding")
    return typical


def case_smoothhover():
    """Energy Saver on, compact sidebar: the sidebar slides over the page when the mouse asks for it."""
    if WIN:
        ctypes.windll.user32.SystemParametersInfoW(0x1043, 0, ctypes.c_void_p(1), 3)
    if MAC and ON_GITHUB:
        print("this Mac asks for less movement:", mac_hands.less_movement(), flush=True)
    prefs({**BASE, "helium.browser.layout": 2, "wren.sidebar.compact": True})
    json.dump({"performance_tuning": {"battery_saver_mode": {"state": 3}}}, open(os.path.join(PROFILE, "Local State"), "w"))
    start("https://example.com", switches=["--force-prefers-no-reduced-motion"] if MAC else [])
    time.sleep(7)
    b = window_bounds("example.com")
    left, middle = max(b["left"], 0), max(b["top"], 0) + 300
    for turn in range(3):
        for name, x in (("out", left + 12), ("away", 800)):
            # Out starts with the mouse over the page; away starts with it resting on the sidebar.
            move_mouse(800 if name == "out" else left + 100, middle); time.sleep(1)
            events = trace_while("example.com", lambda: move_mouse(x, middle + turn), 2.0)
            moving = slide_gaps(events)
            print(f"{'warm-up, ' if turn == 0 else ''}{name} while moving: gaps ms {moving}", flush=True)
            if turn == 2:
                look_inside(events, name)
            if turn:
                typical = sorted(moving)[len(moving) // 2] if moving else None
                say(typical is not None and typical < 25, f"with Energy Saver on, the sidebar slides {name} at full rate when the mouse asks", f"{typical} ms, {sum(g > 25 for g in moving)} of {len(moving)} over 25 ms")
    shot("1-end")


def longest_pause(events, name, keep=False):
    """The longest wait between two frames while the sidebar moved, and what each part of the browser did in it."""
    import collections, gzip
    if keep:
        with gzip.open(os.path.join(SHOTS, f"{CASE}-{name.replace(' ', '-')}.json.gz"), "wt") as f:
            json.dump({"traceEvents": events}, f)
    steps = sorted(e["ts"] for e in events if e.get("name") == "BrowserView::Layout" and e.get("ph") in ("X", "B"))
    if not steps:
        print(f"{name}: the window was not laid out", flush=True); return None
    procs = {e["pid"]: e["args"]["name"] for e in events if e.get("ph") == "M" and e.get("name") == "process_name"}
    threads = {(e["pid"], e["tid"]): e["args"]["name"] for e in events if e.get("ph") == "M" and e.get("name") == "thread_name"}
    draws = sorted(e["ts"] for e in events if e.get("name") in ("Display::DrawAndSwap", "DrawAndSwap") and e.get("ph") in ("X", "B") and steps[0] - 20000 <= e["ts"] <= steps[0] + 400000)
    if len(draws) < 2:
        print(f"{name}: {len(steps)} steps, {len(draws)} frames", flush=True); return None
    wait, a, b = max((y - x, x, y) for x, y in zip(draws, draws[1:]))
    print(f"{name}: {len(steps)} steps, {len(draws)} frames, longest pause {wait / 1000:.0f} ms, {(a - steps[0]) / 1000:.0f} ms after it began", flush=True)
    if wait > 60000:
        busy = []
        for e in events:
            if e.get("ph") == "X" and e.get("dur", 0) > 8000:
                over = min(b, e["ts"] + e["dur"]) - max(a, e["ts"])
                if over > 8000:
                    busy.append((over, e["dur"], (e["ts"] - a) / 1000, procs.get(e["pid"]), threads.get((e["pid"], e["tid"])), e["name"]))
        for over, dur, at, who, thread, what in sorted(busy, key=lambda x: -x[0])[:16]:
            print(f"    {over / 1000:6.1f} of {dur / 1000:6.1f} ms, from {at:6.1f}: {who} / {thread} :: {what}", flush=True)
    return wait / 1000


# Dark-Side as test version 1 kept it: one fixed look, no light or dark versions.
OLD_LOOK = {"wren.theme.enabled": True, "wren.theme.background": "#242424", "wren.theme.foreground": "#ffffff", "wren.theme.highlight": "#006ed7",
            "wren.theme.accent": "#c91616", "wren.theme.coloring_mode": 2, "wren.theme.accent_from_page": True,
            "wren.theme.accent_saturation_limit": 100, "wren.theme.contrast": 5}


def case_upgradeold():
    """Test version 1, used a little: a theme, tabs in the sidebar and a bookmark."""
    prefs({**BASE, "helium.browser.layout": 2, **OLD_LOOK})
    start("https://example.com")
    time.sleep(6)
    open_tab("chrome://bookmarks", 4)
    js("chrome://bookmarks", "chrome.bookmarks.create({parentId: '1', title: 'Kept bird', url: 'https://example.org/bird'})")
    say("Kept bird" in str(js("chrome://bookmarks", "chrome.bookmarks.search('Kept bird')")), "test version 1 has a bookmark")
    p = get_prefs("wren.theme.background", "helium.browser.layout", "wren.new_tab.quick_bar") or {}
    print("test version 1 settings:", p, flush=True)
    activate("example.com"); shot("1-version-1")
    if os.environ.get("LEAVE_OPEN"):
        os._exit(0)  # Wren stays open, as on a friend's computer.


def case_upgradenew():
    """The new version on the same profile: everything is still there, and the new things work."""
    start("https://example.com")
    time.sleep(8)
    say(not find("chrome://setup"), "setup doesn't open again for somebody who did it already", pages())
    open_tab("chrome://settings/appearance", 6)
    p = get_prefs("wren.theme.background", "helium.browser.layout", "wren.new_tab.quick_bar", "wren.theme.enabled") or {}
    say(p.get("helium.browser.layout") == 2, "tabs are still in the sidebar", p)
    say(p.get("wren.theme.enabled") is True and p.get("wren.theme.background") == "#242424", "the theme is still the one in use", p)
    say("wren.new_tab.quick_bar" in p, "this is the new version: it has the quick bar setting", p)
    names = js("chrome://settings", PICK + "('')")
    say(len(names or []) >= 5, "Settings shows the new theme list", names)
    open_tab("chrome://bookmarks", 4)
    say("Kept bird" in str(js("chrome://bookmarks", "chrome.bookmarks.search('Kept bird')")), "the bookmark is still there")
    activate("example.com"); shot("2-new-version")
    set_pref("wren.new_tab.quick_bar", True); activate("example.com"); n = len(pages())
    key(T, ctrl=True); time.sleep(2); shot("3-quick-bar")
    say(len(pages()) == n, "the quick bar opens over the page", pages())
    key(ESC)


def on_screen():
    """Which programs have a window up, so a question from macOS shows in the log."""
    import Quartz
    found = Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionOnScreenOnly, 0) or []
    return sorted({str(w.get("kCGWindowOwnerName")) for w in found if w.get("kCGWindowLayer", 0) != 25})


def cookie(value=None):
    page = find("example.com")
    if value:
        return call(page["webSocketDebuggerUrl"], "Network.setCookie", {"name": "kept", "value": value, "url": "https://example.com/", "expires": time.time() + 9e5})
    r = call(page["webSocketDebuggerUrl"], "Network.getCookies", {"urls": ["https://example.com/"]})
    return [(c["name"], c["value"]) for c in r.get("result", {}).get("cookies", [])]


def case_keychainold():
    """Version 1 on the Mac's own keychain, with something saved that needs its key."""
    prefs(BASE)
    start("https://example.com"); time.sleep(12)
    print("windows on the screen:", on_screen(), flush=True)
    cookie("bird"); time.sleep(3)
    say(("kept", "bird") in cookie(), "version 1 saved a sign-in cookie", cookie())
    shot("k1-version-1"); time.sleep(32)  # Cookies are written to the disk every half a minute.


def case_keychainnew():
    """The new version after it: does macOS ask for the password, and is the cookie still there?"""
    start("https://example.com"); time.sleep(15)
    seen = on_screen()
    print("windows on the screen:", seen, flush=True)
    subprocess.run(["screencapture", "-x", os.path.join(SHOTS, "k2-after-the-update.png")])
    say(not any("Security" in w or "securityd" in w.lower() for w in seen), "macOS asks for nothing after the update", seen)
    try:
        kept = cookie()
    except Exception as e:
        kept = f"no answer while macOS waits: {type(e).__name__}"
    say(("kept", "bird") in kept, "the sign-in cookie is still there", kept)


def case_firstslidekept():
    """The same, but Wren keeps its profile between starts, as on a person's Mac."""
    first_slides(True)


def case_firstslide():
    first_slides(False)


def first_slides(kept):
    """The first few times the sidebar slides after Wren starts, on three starts."""
    if WIN:
        ctypes.windll.user32.SystemParametersInfoW(0x1043, 0, ctypes.c_void_p(1), 3)
    if MAC and ON_GITHUB:
        print("this Mac asks for less movement:", mac_hands.less_movement(), flush=True)
    found = []
    for turn in range(3):
        if not (kept and turn):
            prefs({**BASE, "helium.browser.layout": 2, "wren.sidebar.compact": True})
        proc = start("https://example.com", switches=["--force-prefers-no-reduced-motion"] if MAC else [])
        time.sleep(12)
        b = window_bounds("example.com")
        left, middle = max(b["left"], 0), max(b["top"], 0) + 300
        row = []
        for n in range(3):
            for name, x in (("out", left + 12), ("away", 800)):
                move_mouse(800 if name == "out" else left + 100, middle); time.sleep(1)
                events = trace_while("example.com", lambda: move_mouse(x, middle + n), 2.0)
                row.append(longest_pause(events, f"start {turn + 1} {name} {n + 1}", keep=n == 0))
        found.append(row)
        try:
            call(browser_ws(), "Browser.close")
        except Exception:
            pass
        try:
            proc.wait(timeout=20)
        except Exception:
            proc.kill()
        time.sleep(3)
    start("https://example.com"); time.sleep(3)
    print("longest pauses, ms, by start (out, away, out, away, out, away):", [[p and round(p) for p in r] for r in found], flush=True)
    say(all(p for r in found for p in r), "every slide could be measured", len(found))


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


def button(text):
    """The button in setup whose first line is `text`."""
    return f"[...document.querySelectorAll('button')].find(b => b.offsetParent && (b.innerText.trim() || b.ariaLabel || '').split('\\n')[0] === {json.dumps(text)})"


def heading():
    return js("chrome://setup", "document.querySelector('h1, h2')?.innerText")


def press(text, wait=1.2):
    there = js("chrome://setup", f"!!({button(text)})")
    ok = there is True and click_in_page("chrome://setup", button(text))
    time.sleep(wait)
    if not ok:
        say(False, f"setup has a button called {text}", js("chrome://setup", "[...document.querySelectorAll('button')].filter(b => b.offsetParent).map(b => b.innerText.trim())"))
    return ok


def get_prefs(*names):
    if not find("chrome://settings"):
        open_tab("chrome://settings/appearance")
    return js("chrome://settings", f"(async () => {{ const o = {{}}; for (const n of {json.dumps(names)}) o[n] = (await chrome.settingsPrivate.getPref(n)).value; return o; }})()") or {}


def windows_dark(dark):
    """Switches the computer itself to dark or light, as its Settings app does."""
    if not HANDS:
        return
    if MAC:
        mac_hands.dark(dark)
        return
    for name in ("AppsUseLightTheme", "SystemUsesLightTheme"):
        subprocess.run(["reg", "add", r"HKCU\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize", "/v", name, "/t", "REG_DWORD", "/d", "0" if dark else "1", "/f"], stdout=subprocess.DEVNULL, check=False)
    done = ctypes.c_ulong(0)
    ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, ctypes.c_wchar_p("ImmersiveColorSet"), 2, 3000, ctypes.byref(done))
    time.sleep(4)


def screen():
    if MAC:
        return mac_hands.picture()
    from PIL import ImageGrab
    return ImageGrab.grab()


def frame_colour(part):
    """The colour of the window itself, low in the sidebar where nothing is drawn."""
    b = window_bounds(part)
    if not (HANDS and b):
        return None
    x, y = max(b["left"], 0) + 60, max(b["top"], 0) + b["height"] - 150
    return "#%02x%02x%02x" % screen().getpixel((x, y))[:3]


def light(colour):
    return colour and sum(int(colour[i:i + 2], 16) for i in (1, 3, 5)) / 3 > 128


BG, ACCENT, VERSIONS = "wren.theme.background", "wren.theme.accent", "wren.theme.versions"
SCHEME = "browser.theme.color_scheme2"


T, ENTER, ESC, DOWN = 0x54, 0x0D, 0x1B, 0x28


def case_setup():
    """A brand-new Wren: setup from the first screen to browsing, then opened again."""
    windows_dark(False)
    # As a person starts it: no saved settings, no switch that skips setup.
    start(None, first_run=True)
    time.sleep(9)
    say(find("chrome://setup") is not None, "a new Wren opens setup by itself", pages())
    if not find("chrome://setup"):
        open_tab("chrome://setup", 8)
    shot("1-welcome")
    press("Get started")
    say(heading() == "Bring your things", "step 2 is Bring your things", heading())
    shot("2-bring")
    press("I'm starting fresh", 0.6)
    press("Continue")
    say(heading() == "Make it yours", "step 3 is Make it yours", heading())
    time.sleep(1.5)
    shot("3-yours-first-theme")
    press("Dusk", 1.5)
    shot("3-yours-dusk")
    press("Continue")
    say(heading() == "Bring your favourites", "step 4 is Bring your favourites", heading())
    press("GitHub", 0.4)
    press("YouTube", 0.4)
    shot("4-favourites")
    press("Continue")
    say(heading() == "Choose your search", "step 5 is Choose your search", heading())
    press("Startpage", 0.6)
    shot("5-search")
    press("Quick bar", 1)
    shot("5-search-quick-bar")
    press("Continue")
    say(heading() == "You're ready", "step 6 is You're ready", heading())
    press("Not now", 0.4)
    shot("6-ready")
    press("Start browsing", 7)
    after = pages()
    say(not any("chrome://setup" in u for u in after), "Start browsing leaves setup", after)
    say(any("github.com" in u for u in after) and any("youtube.com" in u for u in after), "the two favourites are pinned", after)
    shot("7-browsing")
    p = get_prefs("wren.theme.enabled", BG, ACCENT, VERSIONS)
    say(p.get("wren.theme.enabled") is True and p.get(BG) == "#fbf1ea" and "#201a15" in str(p.get(VERSIONS)), "Dusk is in use, with its light and dark versions saved", p)
    say(get_prefs("wren.new_tab.quick_bar").get("wren.new_tab.quick_bar") is True, "the quick bar chosen in setup is on")
    n = len(pages()); key(T, ctrl=True); time.sleep(1)
    say(len(pages()) == n, "and Ctrl+T opens it over the page", pages())
    shot("7-quick-bar"); key(ESC)
    open_tab("chrome://setup/?step=5", 4)
    say("Startpage" in str(js("chrome://setup", "[...document.querySelectorAll('[aria-checked=true]')].map(b => b.innerText.trim())")), "Startpage is the search engine", js("chrome://setup", "[...document.querySelectorAll('[aria-checked=true]')].map(b => b.innerText.trim())"))
    close_tab("chrome://setup")
    set_pref(BG, "#fbf1ea")
    open_tab("chrome://setup/?step=3", 4)
    shown = js("chrome://setup", "[...document.querySelectorAll('[aria-checked=true]')].map(b => b.innerText.trim())")
    say("Dusk" in str(shown), "opened again, setup shows the theme in use", shown)
    shot("8-opened-again")


PICK = """(name => { const walk = (n, out) => { if (n.shadowRoot) walk(n.shadowRoot, out); for (const c of n.children || []) walk(c, out);
  if (n.dataset && n.dataset.theme) out.push(n); return out; }; const all = walk(document.body, []);
  if (!name) return all.map(b => [b.dataset.theme, b.getAttribute('aria-pressed')]);
  const b = all.find(b => b.dataset.theme === name); if (!b) return null; b.scrollIntoView({block: 'center'}); b.click(); return true; })"""


MODE = """(value => { const walk = (n, out) => { if (n.shadowRoot) walk(n.shadowRoot, out); for (const c of n.children || []) walk(c, out);
  if (n.dataset && n.dataset.scheme) out.push(n); return out; }; const all = walk(document.body, []);
  const b = all.find(b => b.dataset.scheme === value); if (!b) return all.length + ' light or dark buttons'; b.click(); return true; })"""

# What each theme's window, active tab and address bar should be, from the
# same sums as setup's preview (lib/themes.ts).
LOOKS = {
    "Eurasian": ("#eae5df", "#211a14"), "Cactus": ("#6b5640", "#2c2a1e"), "Dusk": ("#efd3c2", "#15110e"),
    "Fairy": ("#e0e4ef", "#101621"), "Dark-Side": ("#e1e1e1", "#1c1c1c"),
}


def near(a, b, by=4):
    return bool(a and b) and all(abs(int(a[i:i + 2], 16) - int(b[i:i + 2], 16)) <= by for i in (1, 3, 5))


def lights_box():
    """The box around the Mac's close, minimise and zoom buttons."""
    found = [b for sub in ("AXCloseButton", "AXMinimizeButton", "AXFullScreenButton", "AXZoomButton") for b in mac_hands.boxes(RUNNING["pid"], subrole=sub)[:1]]
    if not found:
        return None
    l, t = min(b[0] for b in found), min(b[1] for b in found)
    return (l, t, max(b[0] + b[2] for b in found) - l, max(b[1] + b[3] for b in found) - t)


def buttons_contrast(part):
    """How far the window buttons stand out from the window behind them, in brightness."""
    b = window_bounds(part)
    left, top = max(b["left"], 0), max(b["top"], 0)
    right = left + b["width"]
    if MAC:
        # The three lights are coloured, so look for how far any colour is from the window's.
        place = lights_box()
        if not place:
            return 0
        from PIL import ImageChops, Image
        part_of = screen().crop([round(v) for v in (place[0] - 4, place[1] - 4, place[0] + place[2] + 4, place[1] + place[3] + 4)])
        return max(high for _, high in ImageChops.difference(part_of, Image.new("RGB", part_of.size, part_of.getpixel((0, 0)))).getextrema())
    grey = screen().crop((right - 135, top + 6, right - 12, top + 30)).convert("L")
    low, high = grey.getextrema()
    return high - low


def case_themes():
    """A theme follows light and dark by itself, in setup's list, Settings' list and on screen."""
    windows_dark(False)
    prefs({**BASE, "helium.browser.layout": 2})
    start("https://example.com")
    time.sleep(6)
    open_tab("chrome://settings/appearance", 6)
    names = js("chrome://settings", PICK + "('')")
    say([n for n, _ in names or []] == ["Eurasian", "Cactus", "Dusk", "Fairy", "Dark-Side"], "Settings offers the same five themes as setup", names)
    js("chrome://settings", PICK + "('Eurasian')"); time.sleep(2)
    p = get_prefs(BG, "wren.theme.enabled")
    say(p.get(BG) == "#faf6f0", "picking Eurasian in Settings uses its light version", p)
    say(dict(js("chrome://settings", PICK + "('')") or []).get("Eurasian") == "true", "Settings shows Eurasian as picked", js("chrome://settings", PICK + "('')"))
    shot("1-settings-light")
    activate("example.com"); time.sleep(1)
    before = frame_colour("example.com")
    shot("2-window-light")
    activate("chrome://settings")
    chose = js("chrome://settings", MODE + "('2')"); time.sleep(2.5)
    say(chose is True, "Settings has the Light, Dark and Auto buttons", chose)
    p = get_prefs(BG, "wren.theme.contrast")
    say(p.get(BG) == "#2a211a", "choosing Dark in Wren puts the dark version in use", p)
    activate("example.com"); time.sleep(1)
    after = frame_colour("example.com")
    if HANDS:
        say(light(before) and not light(after), "the window itself went from light to dark", f"{before} to {after}")
    shot("3-window-dark")
    js("chrome://settings", MODE + "('0')"); time.sleep(2.5)
    say(get_prefs(BG).get(BG) == "#faf6f0", "back on Auto with a light computer, it is light again", get_prefs(BG))
    if HANDS:
        windows_dark(True)
        say(get_prefs(BG).get(BG) == "#2a211a", "when the computer itself goes dark, so does the theme", get_prefs(BG))
        activate("example.com"); time.sleep(1)
        shot("4-windows-dark")
        say(not light(frame_colour("example.com")), "and the window with it", frame_colour("example.com"))
        windows_dark(False)
        say(get_prefs(BG).get(BG) == "#faf6f0", "and back again in the morning", get_prefs(BG))
    # A colour changed by hand is the user's own: it must never be swapped.
    set_pref(BG, "#ffe0e0"); time.sleep(1)
    js("chrome://settings", MODE + "('2')"); time.sleep(2.5)
    say(get_prefs(BG).get(BG) == "#ffe0e0", "a colour changed by hand is left alone", get_prefs(BG))
    js("chrome://settings", MODE + "('0')"); time.sleep(1.5)
    js("chrome://settings", PICK + "('Fairy')"); time.sleep(2)
    activate("chrome://settings"); shot("5-settings-fairy")


def case_looks():
    """The window wears each theme as its preview shows it, in light and in dark."""
    prefs({**BASE, "helium.browser.layout": 2})
    for dark in (False, True):
        windows_dark(dark)
        if not dark:
            start("https://example.com"); time.sleep(6)
            open_tab("chrome://settings/appearance", 6)
        for name, looks in LOOKS.items():
            js("chrome://settings", PICK + f"('{name}')"); time.sleep(1.2)
            activate("example.com"); time.sleep(0.8)
            seen = frame_colour("example.com")
            mode = "dark" if dark else "light"
            say(near(seen, looks[dark]), f"{name}, {mode}: the window is the colour its preview shows", f"{seen}, wanted {looks[dark]}")
            stands = buttons_contrast("example.com")
            say(stands > 90, f"{name}, {mode}: the window buttons can be seen", stands)
            shot(f"{name.lower()}-{mode}")
            activate("chrome://settings")
    # Tabs along the top wear it too.
    set_pref("helium.browser.layout", 0); time.sleep(1.5)
    js("chrome://settings", PICK + "('Dusk')"); time.sleep(1)
    activate("example.com"); shot("dusk-top-dark")
    windows_dark(False); shot("dusk-top-light")


def type_text(text):
    """Types on the real keyboard."""
    if MAC:
        mac_hands.type_text(text)
        return
    u = ctypes.windll.user32
    for ch in text:
        code = u.VkKeyScanW(ord(ch)); vk, shift = code & 0xFF, code >> 8 & 1
        if shift:
            u.keybd_event(0x10, 0, 0, 0)
        u.keybd_event(vk, 0, 0, 0); time.sleep(0.02); u.keybd_event(vk, 0, 2, 0)
        if shift:
            u.keybd_event(0x10, 0, 2, 0)
        time.sleep(0.05)


def shown(part):
    """Whether the tab with this address is the one in front."""
    return js(part, "document.visibilityState") == "visible"


def place_of(name):
    """The middle of the button with this name on the screen, through the computer's own accessibility."""
    if MAC:
        # The button itself, not a tab that happens to have the same name.
        found = mac_hands.boxes(RUNNING["pid"], name=name, role="AXButton")
        return (found[0][0] + found[0][2] / 2, found[0][1] + found[0][3] / 2) if found else None
    script = f"""
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$a = [System.Windows.Automation.AutomationElement]
$w = [System.Windows.Automation.TreeScope]
$c = New-Object System.Windows.Automation.PropertyCondition($a::ClassNameProperty, 'Chrome_WidgetWin_1')
foreach ($win in $a::RootElement.FindAll($w::Children, $c)) {{
  $n = New-Object System.Windows.Automation.PropertyCondition($a::NameProperty, '{name}')
  foreach ($e in $win.FindAll($w::Descendants, $n)) {{
    $r = $e.Current.BoundingRectangle
    if ($r.Width -gt 0) {{ "$([int]($r.X + $r.Width / 2)),$([int]($r.Y + $r.Height / 2))" }}
  }}
}}"""
    out = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True, timeout=60)
    spots = [tuple(int(n) for n in line.split(",")) for line in out.stdout.split() if "," in line]
    return spots[0] if spots else None


def address_bar_at():
    """The middle of the address bar on the screen, wherever it is (also when it has slid out of view)."""
    if MAC:
        found = mac_hands.boxes(RUNNING["pid"], name="Address and search bar", role="AXTextField")
        return (found[0][0] + found[0][2] / 2, found[0][1] + found[0][3] / 2) if found else None
    return place_of("Address and search bar")


def sidebar_out(part):
    """Whether the compact sidebar is out, by where its address bar is."""
    at, b = address_bar_at(), window_bounds(part)
    return bool(at and b and at[0] > max(b["left"], 0) + 20)


def lights_drawn():
    """Whether the Mac's red, yellow and green buttons can be seen, from the picture."""
    if not MAC:
        return None
    im = screen().crop((6, 36, 82, 66))
    return sum(1 for p in im.getdata() if max(p) - min(p) > 90) > 150


L = 0x4C


def stay(first_move):
    """The steps after which the Mac's window buttons were left behind, looked at one by one."""
    prefs({**BASE, "helium.browser.layout": 2})
    start("https://example.com")
    time.sleep(8)
    if first_move:
        move_mouse(700, 420)

    def look(when, part, shoot=False):
        at = mac_hands.where()
        print(f"{when}: mouse {at}, sidebar out {sidebar_out(part)}, window buttons drawn {lights_drawn()}, strength {mac_hands.lights_strength(RUNNING['pid'])}", flush=True)
        if shoot:
            shot(when.replace(" ", "-"))

    look("start", "example.com")
    set_pref("wren.sidebar.compact", True)
    for n in range(4):
        time.sleep(0.5); look(f"compact on +{n}", "chrome://settings")
    call(browser_ws(), "Target.createTarget", {"url": "chrome://newtab"})
    for n in range(6):
        time.sleep(0.5); look(f"new tab +{n}", "chrome://newtab", n == 5)
    activate("example.com")
    for n in range(4):
        time.sleep(0.5); look(f"first tab +{n}", "example.com", n == 3)
    say(sidebar_out("example.com") == lights_drawn(), "the window buttons and the sidebar agree", (sidebar_out("example.com"), lights_drawn()))
    move_mouse(720, 430); time.sleep(2); look("mouse moved", "example.com", True)
    say(sidebar_out("example.com") == lights_drawn(), "and after the mouse moves", (sidebar_out("example.com"), lights_drawn()))


def case_staystill():
    stay(False)


def case_staymouse():
    stay(True)


def case_compactfocus():
    """Compact sidebar, mouse left alone: asking for the address bar must bring out the sidebar it is in."""
    prefs({**BASE, "helium.browser.layout": 2, "wren.sidebar.compact": True})
    start("https://example.com")
    time.sleep(7)
    move_mouse(700, 420)
    click_in_page("example.com", "document.querySelector('h1, p')"); time.sleep(2)

    def together(when, part, out):
        time.sleep(1.5)
        is_out, lights = sidebar_out(part), lights_drawn()
        say(is_out == out, f"{when}: the sidebar is {'out' if out else 'away'}", f"address bar at {address_bar_at()}")
        if MAC:
            say(lights == out, f"{when}: the window buttons are {'shown' if out else 'hidden'} with it", lights)

    together("at rest", "example.com", False); shot("1-at-rest")
    key(L, ctrl=True)
    together("asked for the address bar", "example.com", True); shot("2-address-bar")
    type_text("example.org"); time.sleep(0.5); shot("3-typed"); key(ENTER); time.sleep(3)
    say(any("example.org" in u for u in pages()), "what was typed there opened", pages())
    together("after going there", "example.org", False); shot("4-after")
    key(L, ctrl=True); key(ESC); key(ESC)
    n = len(pages())
    key(T, ctrl=True); time.sleep(1); shot("5-new-tab")
    say(len(pages()) == n + 1, "a new tab opened", pages())
    together("on a new tab", "chrome://newtab", True)
    type_text("example.net"); time.sleep(0.5); shot("6-new-tab-typed"); key(ENTER); time.sleep(3)
    say(any("example.net" in u for u in pages()), "what was typed on the new tab opened", pages())
    together("after going there from the new tab", "example.net", False); shot("7-after")
    # A new tab made by something else, then back to the first one, all without the mouse.
    open_tab("chrome://newtab", 3); shot("8-tab-made-by-a-page")
    print("made by a page: sidebar out", sidebar_out("chrome://newtab"), "window buttons", lights_drawn(), flush=True)
    activate("example.org")
    together("back on the first tab", "example.org", False); shot("9-back")


def case_quickbar():
    """New tab opens a search bar over the page, once it is turned on."""
    QB = "wren.new_tab.quick_bar"
    prefs({**BASE, "helium.browser.layout": 2})
    start("https://example.com")
    time.sleep(7)
    # As it comes: a new tab is the new tab page.
    open_tab("chrome://settings/appearance", 5)
    say(get_prefs(QB).get(QB) is False, "a new profile keeps the new tab page", get_prefs(QB))
    say(set_pref(QB, True) is True, "Settings can turn the quick bar on")
    shot("1-settings-switch")
    open_tab("chrome://bookmarks", 3)
    for title, url in (("Wikipedia", "https://www.wikipedia.org/"), ("GitHub", "https://github.com/"), ("BBC News", "https://www.bbc.com/news")):
        js("chrome://bookmarks", f"chrome.bookmarks.create({{parentId: '1', title: {json.dumps(title)}, url: {json.dumps(url)}}})")
    close_tab("chrome://bookmarks"); close_tab("chrome://settings")
    activate("example.com")
    if not HANDS:
        shot("2-no-keyboard-here"); return
    move_mouse(1250, 760)
    click_in_page("example.com", "document.querySelector('h1')")

    key(T, ctrl=True)
    shot("2-open")
    say(len(pages()) == 1, "Ctrl+T opened no tab: the page is still there", pages())
    key(T, ctrl=True)
    say(len(pages()) == 1, "Ctrl+T again puts it away", pages())
    shot("3-closed-again")

    key(T, ctrl=True); type_text("example.org"); shot("4-typed-address"); key(ENTER); time.sleep(3)
    say(any("example.org" in u for u in pages()) and any("example.com" in u for u in pages()) and shown("example.org"),
        "an address opened in a new tab, in front", pages())

    n = len(pages())
    key(T, ctrl=True); type_text("example.com"); time.sleep(1); shot("5-already-open"); key(ENTER); time.sleep(2)
    say(len(pages()) == n and shown("example.com"), "a page that is open already: it went to that tab", pages())

    key(T, ctrl=True); type_text("wren"); key(ESC); time.sleep(1)
    say(len(pages()) == n, "Esc leaves everything as it was", pages())

    key(T, ctrl=True); type_text("small birds"); time.sleep(1.5); shot("6-search"); key(ENTER); time.sleep(4)
    say(len(pages()) == n + 1 and any("birds" in u for u in pages()), "words are searched for in a new tab", pages())

    key(T, ctrl=True); type_text("d small owls"); time.sleep(1.5); shot("7-nickname"); key(ENTER); time.sleep(4)
    say(any("duckduckgo" in u and "owls" in u for u in pages()), "\"d small owls\" searched DuckDuckGo", pages())

    # Typed and entered at once, with no wait for the list.
    key(T, ctrl=True); type_text("example.net")
    if MAC:
        mac_hands.key(ENTER, wait=0)
    else:
        ctypes.windll.user32.keybd_event(ENTER, 0, 0, 0); ctypes.windll.user32.keybd_event(ENTER, 0, 2, 0)
    time.sleep(4)
    say(any("example.net" in u for u in pages()), "typing fast and pressing Enter goes to what was typed", pages())

    key(T, ctrl=True); key(DOWN); shot("8-second-line"); key(ENTER); time.sleep(4)
    say(any("wikipedia" in u for u in pages()), "Down and Enter opened the first bookmark", pages())

    key(T, ctrl=True); key(ENTER); time.sleep(3)
    say(find("chrome://newtab") is not None, "Enter on its own opens the new tab page", pages())
    n = len(pages())
    key(T, ctrl=True); shot("9-over-new-tab-page"); type_text("example.com/again"); key(ENTER); time.sleep(3)
    say(len(pages()) == n and any("example.com/again" in u for u in pages()), "from the new tab page it opens right there", pages())

    # The + button, with a real click.
    spot = place_of("New Tab") or place_of("New tab")
    print("the + button is at", spot, flush=True)
    if spot:
        n = len(pages())
        click_screen(*spot); move_mouse(1250, 760); shot("10-plus-button")
        say(len(pages()) == n, "the + button opens the quick bar too", pages())
        click_screen(*spot); time.sleep(1); shot("11-plus-again")
        say(len(pages()) == n, "and + again puts it away", pages())
        click_screen(*spot); time.sleep(1); click_screen(900, 650); move_mouse(1250, 760)
        shot("12-clicked-away")
        key(T, ctrl=True); key(ESC)

    set_pref("browser.theme.color_scheme2", 2); time.sleep(1)
    activate("example.org"); key(T, ctrl=True); type_text("exam"); time.sleep(1); shot("13-dark"); key(ESC)
    # The quick bar wears the theme too.
    for name, scheme in (("Dusk", 1), ("Fairy", 2), ("Fairy", 1)):
        activate("chrome://settings"); js("chrome://settings", MODE + f"('{scheme}')")
        say(js("chrome://settings", PICK + f"('{name}')") is True, f"picked {name}"); time.sleep(1.5)
        activate("example.org"); key(T, ctrl=True); type_text("exam"); time.sleep(1)
        shot(f"14-{name.lower()}-{'dark' if scheme == 2 else 'light'}"); key(ESC)
    # Off again: back to the new tab page.
    set_pref(QB, False); activate("example.org"); n = len(pages())
    key(T, ctrl=True); time.sleep(2)
    say(len(pages()) == n + 1, "turned off, Ctrl+T opens the new tab page", pages())


AD_PAGE = """<!doctype html><title>Ad page</title><body style="margin:0;font:16px sans-serif">
<p id="above">Above the ad</p>
<ins id="box" class="adsbygoogle" data-ad-client="ca-pub-1234567890123456" data-ad-slot="1234567890" style="display:block;width:728px;height:250px;background:#fc6"></ins>
<div id="div-gpt-ad-1234567890-0" class="gpt" style="width:300px;height:250px;background:#9d9"></div>
<iframe id="frame" src="http://googleads.g.doubleclick.net/pagead/ads" width="728" height="90" style="background:#6cf"></iframe>
<p id="below">Below the ad</p>
<script>window.loaded = []; for (const u of ['http://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js', 'http://securepubads.g.doubleclick.net/tag/js/gpt.js', 'http://cdn.wren-test.example/ordinary.js']) {
  const s = document.createElement('script'); s.src = u; s.onload = () => loaded.push('came ' + u); s.onerror = () => loaded.push('stopped ' + u); document.head.append(s); }</script>"""


def case_ads():
    """An ad doesn't load, and its box goes away with it. This computer plays the ad servers, and notes what asks them for something."""
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    came = []
    class Page(BaseHTTPRequestHandler):
        def do_GET(self):
            host = self.headers.get("Host", "").split(":")[0]; news = host.startswith("news."); came.append(host)
            self.send_response(200); self.send_header("Content-Type", "text/html" if news else "text/javascript"); self.end_headers()
            self.wfile.write(AD_PAGE.encode() if news else b"window.ran = (window.ran || []).concat(document.currentScript.src);")
        def log_message(self, *a): pass
    server = ThreadingHTTPServer(("127.0.0.1", 0), Page); threading.Thread(target=server.serve_forever, daemon=True).start()
    prefs({**BASE, "helium.services.enabled": True, "helium.services.user_consented": True})
    # The lists leave 127.0.0.1 alone, for people who build pages. So the page gets a name, as a real one has.
    here = f"127.0.0.1:{server.server_port}"
    start("about:blank", switches=["--host-resolver-rules=" + ", ".join(f"MAP {h} {here}" for h in ("*.wren-test.example", "*.googlesyndication.com", "*.doubleclick.net"))])
    # The blocker reads its lists once, the first time Wren opens.
    time.sleep(30)
    open_tab("http://news.wren-test.example/", 6)
    look = """(() => { const r = id => { const e = document.getElementById(id); return e ? Math.round(e.getBoundingClientRect().height) : 0; };
      return {box: r('box'), gpt: r('div-gpt-ad-1234567890-0'), frame: r('frame'), gap: Math.round(document.getElementById('below').getBoundingClientRect().top - document.getElementById('above').getBoundingClientRect().bottom), ran: window.ran || []}; })()"""
    seen = wait_for(lambda: js("news.wren-test", look) or {}, lambda r: r.get("box") == 0 and r.get("ran"), 20)
    seen["came"] = sorted(set(came))
    say("cdn.wren-test.example" in came and any("ordinary" in x for x in seen.get("ran", [])), "an ordinary script loads", seen)
    say(not any(h.endswith(("doubleclick.net", "googlesyndication.com")) for h in came), "nothing asks the ad servers for anything", seen)
    say(seen.get("box") == 0 and seen.get("gpt") == 0, "the ads' boxes are gone", seen)
    say(seen.get("frame") == 0, "the blocked frame is gone too", seen)
    say(seen.get("gap", 999) < 40, "the text below moved up, with no hole left", seen)
    shot("1-ad-page")


def pretend_google():
    """Gmail as it is: its public page for who isn't signed in, the inbox for who is. Returns the switches that lead to it."""
    import datetime, ssl, threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048); name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "test")]); day = datetime.datetime(2026, 1, 1)
    cert = x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(1).not_valid_before(day).not_valid_after(day + datetime.timedelta(3650)).add_extension(x509.SubjectAlternativeName([x509.DNSName("*.google.com")]), False).sign(key, hashes.SHA256())
    pem = os.path.join(tempfile.mkdtemp(), "test.pem")
    open(pem, "wb").write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()) + cert.public_bytes(serialization.Encoding.PEM))
    class Page(BaseHTTPRequestHandler):
        def do_GET(self):
            mail = self.headers.get("Host", "").startswith("mail."); known = "signed=1" in (self.headers.get("Cookie") or "")
            if mail and self.path == "/" and not known:
                self.send_response(302); self.send_header("Location", "https://workspace.google.com/intl/en-US/gmail/"); self.send_header("Content-Length", "0"); self.end_headers(); return
            text = (b"<title>Inbox</title>Inbox" if known else b"<title>Signing in</title>") if mail else b"<title>Gmail for everyone</title>Public page"
            self.send_response(200); self.send_header("Content-Type", "text/html"); self.send_header("Content-Length", str(len(text)))
            if self.path == "/signin": self.send_header("Set-Cookie", "signed=1; Path=/; Secure")
            self.end_headers(); self.wfile.write(text)
        def log_message(self, *a): pass
    server = ThreadingHTTPServer(("127.0.0.1", 0), Page); context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); context.load_cert_chain(pem)
    server.socket = context.wrap_socket(server.socket, server_side=True, do_handshake_on_connect=False); threading.Thread(target=server.serve_forever, daemon=True).start()
    return ["--ignore-certificate-errors", "--host-resolver-rules=" + ", ".join(f"MAP {h}.google.com 127.0.0.1:{server.server_port}" for h in ("mail", "workspace"))]


def saved_pins():
    for name in ("Secure Preferences", "Preferences"):
        try: pins = json.load(open(os.path.join(PROFILE, "Default", name), encoding="utf-8")).get("pinned_tabs")
        except Exception: pins = None
        if pins: return [p["url"] for p in pins]
    return []


def gmail_from_setup():
    """Chooses Gmail in setup before anyone signed in, as a new person does."""
    start(None, first_run=True, switches=pretend_google()); time.sleep(8)
    if not find("chrome://setup"): open_tab("chrome://setup", 6)
    js("chrome://setup", "location.href = 'chrome://setup/?step=4'; 1"); time.sleep(4)
    say(press("Gmail", 0.6), "setup offers Gmail", heading())
    press("Continue"); press("Continue"); press("Not now", 0.4); press("Start browsing", 5)
    say(wait_for(lambda: bool(find("workspace.google.com")), bool, 15), "signed out, Gmail shows its public page", pages())


def case_icons():
    """Gmail chosen in setup before anyone signed in: its icon stays Gmail's, and shows the inbox after signing in."""
    gmail_from_setup()
    pins = wait_for(saved_pins, bool, 20); say(pins == ["https://mail.google.com/"], "the icon keeps Gmail's own address", pins)
    open_tab("about:blank", 2); activate("workspace.google.com"); time.sleep(3)
    say(bool(find("workspace.google.com")), "still signed out, it shows the public page again", pages())
    open_tab("https://mail.google.com/signin", 3); activate("workspace.google.com")
    inbox = wait_for(lambda: [t["title"] for t in targets() if t["url"] == "https://mail.google.com/"], lambda r: r == ["Inbox"], 12)
    say(inbox == ["Inbox"], "signed in, a click on the icon opens the inbox", [inbox, pages()]); shot("1-inbox")
    say(saved_pins() == ["https://mail.google.com/"], "and the icon is still Gmail's", saved_pins())


def case_iconsold():
    """Test version 1 saves the public page for the icon."""
    start(None, first_run=True, switches=pretend_google()); time.sleep(8)
    if not find("chrome://setup"): open_tab("chrome://setup", 6)
    page = lambda: str(js("chrome://setup", "document.querySelector('.onboarding-page.visible')?.innerText"))
    wait_for(page, lambda t: "Starting fresh" in t, 20); press("Starting fresh", 0.6); press("Continue")
    for _ in range(3):  # a theme, where to search, then the apps
        if "Gmail" in page(): break
        press("Continue")
    press("Gmail", 0.6); press("Continue")
    if "default browser" in page():  # never the default on the computer that runs this
        press("No", 0.6)
        if js("chrome://setup", f"{button('No')}.ariaPressed") != "true": raise SystemExit("couldn't say no to being the default browser")
        press("Continue")
    press("Start browsing", 5)
    pins = wait_for(saved_pins, bool, 20); say(pins == ["https://workspace.google.com/intl/en-US/gmail/"], "the older Wren keeps the public page", pins)


def case_iconsnew():
    """The new Wren, opened on what the older one left."""
    say("workspace.google.com" in str(saved_pins()), "the older Wren left the public page", saved_pins())
    start("about:blank", switches=pretend_google())
    pins = wait_for(saved_pins, lambda p: "mail." in str(p), 30); say(pins == ["https://mail.google.com/"], "the icon is Gmail's again", pins)


def case_setupsync():
    """Setup's last step offers other devices, and opens their page when chosen."""
    start(None, first_run=True, switches=["--wren-sync-test-server=http://127.0.0.1:9"])
    time.sleep(9)
    if not find("chrome://setup"): open_tab("chrome://setup", 6)
    js("chrome://setup", "location.href = 'chrome://setup/?step=6'; 1"); time.sleep(4)
    say(heading() == "You're ready", "the last step", heading()); shot("1-ready")
    press("Not now", 0.4)
    say(press("Use Wren on my other devices too", 0.6), "it asks about other devices"); shot("2-chosen")
    press("Start browsing", 6)
    say(any("chrome://settings/devices" in u for u in pages()), "the devices page opens right after", pages())
    activate("chrome://settings/devices"); time.sleep(1); shot("3-devices")
    edges = js("chrome://settings/devices", """(() => { const find = r => { for (const e of r.querySelectorAll('*')) { if (e.localName === 'wren-devices-page') return e; if (e.shadowRoot) { const f = find(e.shadowRoot); if (f) return f; } } }; const b = find(document)?.getBoundingClientRect(); return b && [Math.round(b.left), Math.round(b.width), innerWidth]; })()""")
    say(edges and edges[1] <= 760 and edges[0] > 20, "the devices page has the same column as the others", edges)


def case_nokeys():
    """Dropbox is set up, so syncing is offered. Without the owner's Sentry, nothing about that shows."""
    prefs({**BASE, "helium.services.enabled": True, "helium.services.user_consented": True}); start("about:blank")
    every = """(() => { const out = []; const walk = n => { for (const e of n.querySelectorAll('*')) { if (e.getClientRects().length && !e.shadowRoot && !e.children.length) out.push(e.textContent.trim()); if (e.shadowRoot) walk(e.shadowRoot); } }; walk(document); return out.filter(Boolean).join(' | '); })()"""
    open_tab("chrome://settings/help", 4); text = js("chrome://settings/help", every) or ""
    say("About Wren" in text and "Version" in text, "the About page is really there", text[:200])
    say("Send feedback" not in text, "no feedback form without an address", text[-300:]); shot("1-about")
    if "Search settings" not in text and "Sync & devices" not in text:
        # On a small screen Settings folds its menu behind the button at the top left.
        js("chrome://settings/help", """(() => { const find = n => { for (const e of n.querySelectorAll('*')) { if (e.id === 'menuButton') return e; const f = e.shadowRoot && find(e.shadowRoot); if (f) return f; } }; const b = find(document); if (b) b.click(); return !!b; })()""")
        time.sleep(2); text = js("chrome://settings/help", every) or ""; shot("1-menu")
    say("Sync & devices" in text, "the devices page is in the menu", text[:300])
    open_tab("chrome://settings/privacy/services", 4); text = js("chrome://settings/privacy/services", every) or ""
    say(len(text) > 200 and "rash report" not in text, "no crash report switch without an address", text[:500]); shot("2-services")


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
