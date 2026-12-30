import sys, re, threading; sys.path.insert(0, ".")
from http.server import BaseHTTPRequestHandler, HTTPServer
from phone_test import *
page = re.search(r'AD_PAGE = """(.*?)"""', open("see.py").read(), re.S).group(1).replace("width:728px", "width:100%").replace('width="728"', 'width="380"').replace("<title>", '<meta name=viewport content="width=device-width"><title>')
page += """<div class="ad-slot" id="slot" style="height:280px;background:#9d9"><iframe src="https://googleads.g.doubleclick.net/x" width=300 height=250></iframe></div><p id=end>The end</p><p id=out>...</p><script>setInterval(() => { const h = i => { const e = document.getElementById(i); return e ? Math.round(e.getBoundingClientRect().height) : 'none' }; out.textContent = 'RESULT box=' + h('box') + ' gpt=' + h('div-gpt-ad-1234567890-0') + ' frame=' + h('frame') + ' slot=' + h('slot') + ' ' + loaded.join(','); }, 500)</script>"""
class P(BaseHTTPRequestHandler):
    def do_GET(self): self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers(); self.wfile.write(page.encode())
    def log_message(self, *a): pass
threading.Thread(target=HTTPServer(("127.0.0.1", 9702), P).serve_forever, daemon=True).start()

launch = lambda: sh("am start -n app.wren.browser/$(cmd package resolve-activity --brief app.wren.browser | tail -1 | cut -d/ -f2)")
launch(); time.sleep(6)
for word in ("Get Started", "Continue", "Maybe Later", "Start Browsing"): print(word, tap(word, wait=2))
tap("New Tab", exact=True, wait=2); sh("input text 'best%stea%sfor%ssleep'"); time.sleep(2); print(tap("Browse for Me", wait=1)); until(lambda: find("Copy Answer"), 40); shot("/private/tmp/claude-501/-Users-tharaniventhan-The-Grid-Build-Wren/49f497cd-0243-462d-9633-025ce836f947/scratchpad/phone/note2.png"); print(seen()[3:12])
sh("am start -a android.intent.action.VIEW -d http://10.0.2.2:9702/ -p app.wren.browser"); r = until(lambda: next((x for x in seen() if x.startswith("RESULT")), None), 15); time.sleep(4)
s = seen(); r = next((x for x in s if x.startswith("RESULT")), None); print(r)
print("PASS" if not find("Close Browse for Me") else "FAIL", "a link from another app closes Browse for me")
print("PASS" if r and "box=0 gpt=0 frame=0 slot=0" in r else "FAIL", "no empty ad boxes"); shot("/private/tmp/claude-501/-Users-tharaniventhan-The-Grid-Build-Wren/49f497cd-0243-462d-9633-025ce836f947/scratchpad/phone/ads2.png")
