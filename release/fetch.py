"""Fetches only some files out of a GitHub build's bundle, a piece at a time, so a slow line doesn't start over.
  python3 -I fetch.py <run> <bundle name> <folder> [text in the file's name]     (no text: just list)"""
import io, os, subprocess, sys, time, urllib.request, zipfile
run, bundle, folder = sys.argv[1:4]; want = sys.argv[4] if len(sys.argv) > 4 else None
gh = lambda *a: subprocess.run(["gh", "api", *a], capture_output=True, text=True, check=True, timeout=60).stdout.strip()
aid = gh(f"repos/tharani-venthan/wren/actions/runs/{run}/artifacts?per_page=100", "-q", f'.artifacts[]|select(.name=="{bundle}")|.id').split()[0]
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a): return None
def address():
    r = urllib.request.Request(f"https://api.github.com/repos/tharani-venthan/wren/actions/artifacts/{aid}/zip", headers={"Authorization": "Bearer " + subprocess.run(["gh", "auth", "token"], capture_output=True, text=True).stdout.strip()})
    try: urllib.request.build_opener(NoRedirect).open(r, timeout=30)
    except urllib.error.HTTPError as e: return e.headers["Location"]
class Remote(io.RawIOBase):
    def __init__(self):
        self.url, self.at, self.pos = address(), time.time(), 0
        with self.get(0, 0) as r: self.size = int(r.headers["Content-Range"].split("/")[1])
    def get(self, a, b): return urllib.request.urlopen(urllib.request.Request(self.url, headers={"Range": f"bytes={a}-{b}"}), timeout=60)
    def seekable(self): return True
    def readable(self): return True
    def tell(self): return self.pos
    def seek(self, n, how=0): self.pos = [n, self.pos + n, self.size + n][how]; return self.pos
    def readinto(self, out):
        n = min(len(out), self.size - self.pos)
        if n <= 0: return 0
        for attempt in range(8):
            try:
                if time.time() - self.at > 400: self.url, self.at = address(), time.time()
                with self.get(self.pos, self.pos + n - 1) as r: data = r.read()
                if len(data) == n: break
            except Exception as e: print("\nagain:", type(e).__name__, flush=True); time.sleep(3); self.url, self.at = address(), time.time()
        else: raise SystemExit("the line keeps dropping")
        out[:n] = data; self.pos += n; return n
z = zipfile.ZipFile(io.BufferedReader(Remote(), 4 << 20))
for i in z.infolist():
    print(f"{i.filename}  {i.file_size >> 20} MB", flush=True)
    if not want or want not in i.filename: continue
    os.makedirs(folder, exist_ok=True); target = os.path.join(folder, os.path.basename(i.filename)); done, begin = 0, time.time()
    with z.open(i) as src, open(target + ".part", "wb") as dst:
        while piece := src.read(4 << 20):
            dst.write(piece); done += len(piece); speed = done / (time.time() - begin)
            print(f"\r{100 * done // i.file_size:3d}% [{'#' * (30 * done // i.file_size):<30}] {done >> 20}/{i.file_size >> 20} MB {speed / 1e6:.1f} MB/s, {int((i.file_size - done) / speed)} s left ", end="", flush=True)
    os.rename(target + ".part", target); print("\ndone", target, flush=True)
