import sys; sys.path.insert(0, ".")
from phone_test import *
import json, urllib.request, time
from pretend_dropbox import unlock, lock
pbox = box; box = lambda: json.load(urllib.request.urlopen("http://127.0.0.1:9701/", timeout=5))
def put(path, data): urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:9701" + path, data, method="PUT"), timeout=5)
s = json.load(open("/private/tmp/claude-501/-Users-tharaniventhan-The-Grid-Build-Wren/49f497cd-0243-462d-9633-025ce836f947/scratchpad/phone/words.json")); words = [s[3 + 2 * i] for i in range(12)]
def show():
    for n, (h, rev, when) in box()["files"].items():
        if n.endswith(".wren"):
            name = n[4:-5]; print(" ", name, rev, unlock(words, name, bytes.fromhex(h))[:500])
d = "desk-1"
item = lambda o, **f: {"t": int(time.time() * 1000), "d": d, "o": o, "f": f}
u = lambda n: f"00000000-0000-4000-8000-{n:012d}"
def give(kind, **content): put(f"/v1/{kind}/{d}.wren", lock(words, f"{kind}/{d}", json.dumps({"v": 1, **content})))
