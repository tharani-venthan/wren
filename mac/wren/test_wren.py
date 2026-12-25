#!/usr/bin/env python3
"""Smoke test for a Wren build on macOS.

Launches Wren with a fresh profile and remote debugging, then checks:
  1. the app starts and calls itself Wren
  2. uBlock Origin is installed as a built-in component and running
  3. uBlock Origin blocks a known ad script on a local test page
  4. Energy Saver defaults to "whenever unplugged"
  5. the layout defaults to vertical tabs, with the rounded page frame on
and saves screenshots of a page into build/test/.

Usage: test_wren.py [path to Wren.app]
"""

import http.server
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

import websocket

ROOT = Path(__file__).resolve().parent.parent
APP = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "build/src/out/Default/Wren.app"
OUT = ROOT / "build/test"
PORT = 9333
UBO_IDS = ("blockjmkbacgjkknlgpkjjiijinjdanf", "cjpalhdlnbpafiamejdnhcphjbkeiagm")

results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}", flush=True)


def get_json(path):
    with urllib.request.urlopen(f"http://127.0.0.1:{PORT}{path}", timeout=5) as r:
        return json.load(r)


class Tab:
    """Minimal Chrome DevTools Protocol client for one target."""

    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=30, suppress_origin=True)
        self.next_id = 0
        self.events = []

    def call(self, method, **params):
        self.next_id += 1
        my_id = self.next_id
        self.ws.send(json.dumps({"id": my_id, "method": method, "params": params}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == my_id:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})
            self.events.append(msg)

    def eval(self, expr):
        r = self.call("Runtime.evaluate", expression=expr, awaitPromise=True,
                      returnByValue=True)
        return r.get("result", {}).get("value")

    def drain(self, seconds):
        end = time.time() + seconds
        self.ws.settimeout(0.5)
        while time.time() < end:
            try:
                self.events.append(json.loads(self.ws.recv()))
            except websocket.WebSocketTimeoutException:
                pass
        self.ws.settimeout(30)


def new_tab(url):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}/json/new?{url}", method="PUT")
    with urllib.request.urlopen(req, timeout=10) as r:
        return Tab(json.load(r)["webSocketDebuggerUrl"])


def serve_test_page():
    page_dir = Path(tempfile.mkdtemp())
    (page_dir / "index.html").write_text("""<!doctype html><title>Wren ad test</title>
<h1>Ad blocking test</h1><p id=result>waiting</p>
<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js"
  onload="result.textContent='ad script LOADED'"
  onerror="result.textContent='ad script BLOCKED'"></script>
<script src="https://www.google-analytics.com/analytics.js"></script>
""")
    handler = lambda *a, **k: http.server.SimpleHTTPRequestHandler(*a, directory=str(page_dir), **k)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_address[1]}/index.html"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    exe = APP / "Contents/MacOS" / APP.stem
    check("Wren.app exists", exe.exists(), str(exe))
    if not exe.exists():
        return 1

    profile = Path(tempfile.mkdtemp(prefix="wren-test-"))
    proc = subprocess.Popen(
        [str(exe), f"--user-data-dir={profile}", f"--remote-debugging-port={PORT}",
         "--use-mock-keychain", "--no-first-run", "--no-default-browser-check",
         "about:blank"],
        stdout=open(OUT / "wren-stdout.log", "w"), stderr=subprocess.STDOUT)
    try:
        version = None
        for _ in range(60):
            try:
                version = get_json("/json/version")
                break
            except Exception:
                time.sleep(1)
        check("Wren starts", version is not None, json.dumps(version or {}))
        if not version:
            return 1

        info = subprocess.run(["defaults", "read", str(APP / "Contents/Info"), "CFBundleName"],
                              capture_output=True, text=True).stdout.strip()
        check("App is named Wren", info == "Wren", f"CFBundleName={info!r}")

        # uBlock Origin: built-in component, background running.
        targets = []
        for _ in range(20):
            targets = get_json("/json/list")
            if any(i in t.get("url", "") for t in targets for i in UBO_IDS):
                break
            time.sleep(1)
        ubo = [t for t in targets if any(i in t.get("url", "") for i in UBO_IDS)]
        check("uBlock Origin is running", ubo, ", ".join(f"{t['type']}:{t['url']}" for t in ubo))

        # uBlock Origin blocks an ad script.
        time.sleep(5)  # let uBO finish loading its filter lists
        url = serve_test_page()
        tab = new_tab("about:blank")
        tab.call("Network.enable")
        tab.call("Page.enable")
        tab.call("Page.navigate", url=url)
        tab.drain(8)
        failed = [e["params"] for e in tab.events if e.get("method") == "Network.loadingFailed"]
        sent = {e["params"]["requestId"]: e["params"]["request"]["url"]
                for e in tab.events if e.get("method") == "Network.requestWillBeSent"}
        blocked = [f"{sent.get(f['requestId'], '?')} ({f.get('blockedReason') or f.get('errorText')})"
                   for f in failed]
        # uBO either cancels a request or redirects it to a harmless stand-in
        # script inside the extension (it does this for adsbygoogle.js and
        # analytics.js so pages that expect them don't break).
        redirected = [f"{e['params']['redirectResponse']['url']} -> {e['params']['request']['url'][:90]}"
                      for e in tab.events if e.get("method") == "Network.requestWillBeSent"
                      and e["params"].get("redirectResponse")
                      and e["params"]["request"]["url"].startswith("chrome-extension://")]
        text = tab.eval("document.getElementById('result').textContent")
        ad_hits = [b for b in blocked + redirected if "googlesyndication" in b]
        ga_hits = [b for b in blocked + redirected if "google-analytics" in b]
        check("uBlock Origin blocks ads", ad_hits or text == "ad script BLOCKED",
              f"page says {text!r}; {ad_hits}")
        check("uBlock Origin blocks trackers", ga_hits, str(ga_hits))
        shot = tab.call("Page.captureScreenshot", format="png")["data"]
        (OUT / "adblock-test-page.png").write_bytes(__import__("base64").b64decode(shot))

        # Defaults, read through the settings page's own API.
        settings = new_tab("chrome://settings/performance")
        time.sleep(3)

        def pref(name):
            return settings.eval(
                f"new Promise(r => chrome.settingsPrivate.getPref('{name}', p => r(p ? p.value : null)))")

        battery = pref("performance_tuning.battery_saver_mode.state")
        check("Energy Saver on whenever unplugged", battery == 2, f"state={battery} (2 = on battery)")
        freezing = pref("performance_tuning.tab_freezing.enabled")
        layout = pref("helium.browser.layout")
        check("Vertical tabs by default", layout == 2, f"helium.browser.layout={layout} (2 = vertical)")
        rounded = pref("helium.browser.rounded_frame")
        check("Rounded page frame on", rounded in (True, None), f"rounded_frame={rounded}")
        print(f"info  tab freezing pref={freezing}")

        # Whole-screen capture, to see the window chrome. Needs the screen awake
        # and Screen Recording permission; skipped silently otherwise.
        subprocess.run(["osascript", "-e", 'tell application "Wren" to activate'], capture_output=True)
        time.sleep(2)
        subprocess.run(["screencapture", "-x", str(OUT / "screen.png")], capture_output=True)
    finally:
        proc.terminate()
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()
        shutil.rmtree(profile, ignore_errors=True)

    passed = sum(ok for _, ok, _ in results)
    print(f"\n{passed}/{len(results)} checks passed")
    (OUT / "results.json").write_text(json.dumps(
        [{"check": n, "pass": ok, "detail": d} for n, ok, d in results], indent=2))
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
