import sys, re, threading; sys.path.insert(0, ".")
from http.server import BaseHTTPRequestHandler, HTTPServer
from phone_test import *
page = re.search(r'AD_PAGE = """(.*?)"""', open("see.py").read(), re.S).group(1).replace("width:728px", "width:100%").replace('width="728"', 'width="380"').replace("<title>", '<meta name=viewport content="width=device-width"><title>')
page += """<div class="ad-slot" id="slot" style="height:280px;background:#9d9"><iframe src="https://googleads.g.doubleclick.net/x" width=300 height=250></iframe></div><p id=end>The end</p><p id=out>...</p><script>setInterval(() => { const h = i => { const e = document.getElementById(i); return e ? Math.round(e.getBoundingClientRect().height) : 'none' }; out.textContent = 'RESULT box=' + h('box') + ' frame=' + h('frame') + ' slot=' + h('slot') + ' ' + loaded.join(','); }, 500)</script>"""
class P(BaseHTTPRequestHandler):
    def do_GET(self): self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers(); self.wfile.write(page.encode())
    def log_message(self, *a): pass
threading.Thread(target=HTTPServer(("127.0.0.1", 9702), P).serve_forever, daemon=True).start()
sh("am start -a android.intent.action.VIEW -d http://10.0.2.2:9702/ -p app.wren.browser"); time.sleep(12); print(seen()); shot("/private/tmp/claude-501/-Users-tharaniventhan-The-Grid-Build-Wren/49f497cd-0243-462d-9633-025ce836f947/scratchpad/phone/ads.png")
