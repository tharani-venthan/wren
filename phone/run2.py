exec(open("/private/tmp/claude-501/-Users-tharaniventhan-The-Grid-Build-Wren/49f497cd-0243-462d-9633-025ce836f947/scratchpad/two.py").read())
import re
launch = lambda *a: sh("am start -n app.wren.browser/$(cmd package resolve-activity --brief app.wren.browser | tail -1 | cut -d/ -f2) " + " ".join(a))
def mine(kind):
    for n, (h, rev, when) in box()["files"].items():
        if n.startswith(f"/v1/{kind}/") and d not in n: return json.loads(unlock(words, n[4:-5], bytes.fromhex(h)))
def ok(c, what, detail=""): print("PASS" if c else "FAIL", what, str(detail)[:300], flush=True)
print(tap("Half-read story", wait=5)); s = seen(); ok(any("example.net" in x for x in s), "a tap opens the other device's tab", s)
time.sleep(1); shot("/private/tmp/claude-501/-Users-tharaniventhan-The-Grid-Build-Wren/49f497cd-0243-462d-9633-025ce836f947/scratchpad/phone/8-opened.png")
# The computer changes a name and removes one; the phone adds its own.
give("bookmarks", items={u(1): item(1, parent="bar", title="Recipes"), u(2): item(1, parent=u(1), title="Tomato soup", url="https://example.com/soup"), u(3): {"t": int(time.time() * 1000), "d": d, "x": 1}})
sh("input keyevent KEYCODE_HOME"); time.sleep(4); t = mine("tabs"); ok("example.net/story" in json.dumps(t), "leaving Wren tells the others what is open", t)
launch(); time.sleep(12); b = mine("bookmarks")["items"]
ok(b[u(2)]["f"]["title"] == "Tomato soup" and b[u(3)].get("x") == 1, "coming back brings the computer's changes", b)
print(seen())
