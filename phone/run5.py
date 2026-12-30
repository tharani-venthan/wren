exec(open("/private/tmp/claude-501/-Users-tharaniventhan-The-Grid-Build-Wren/49f497cd-0243-462d-9633-025ce836f947/scratchpad/run2.py").read().split("print(tap(")[0])
tap("Connect Dropbox"); ok(until(lambda: find("Your 12 Words"), 25) is not None, "joining asks for the 12 words"); print(seen())
def field(): return next((n for n in nodes() if n.get("class") == "android.widget.EditText"), None)
def write(text):
    l, t, r, b = box_of(field()); sh(f"input tap {(l + r) // 2} {(t + b) // 2}"); time.sleep(1)
    sh("input keyevent KEYCODE_MOVE_END"); sh("input keyevent --longpress " + " ".join(["67"] * 120)); sh("input text '" + text.replace(" ", "%s") + "'"); time.sleep(1)
from phone_test import box as box_of
write(" ".join([words[1], words[0]] + words[2:])); tap("Continue", exact=True, wait=3); s = seen(); ok(any("aren’t the words" in x for x in s), "words in the wrong order are refused", s); shot("/private/tmp/claude-501/-Users-tharaniventhan-The-Grid-Build-Wren/49f497cd-0243-462d-9633-025ce836f947/scratchpad/phone/10-wrong.png")
write(" ".join(words)); tap("Continue", exact=True, wait=5); s = seen(); ok("Your Devices" in s and "Study Mac" in s, "the right words let it in", s); shot("/private/tmp/claude-501/-Users-tharaniventhan-The-Grid-Build-Wren/49f497cd-0243-462d-9633-025ce836f947/scratchpad/phone/11-joined.png")
b = mine("bookmarks")["items"]; print(len(b), sum(1 for v in b.values() if not v.get("x")))
print(tap("Stop Syncing", scroll=2, wait=2)); s = seen(); print(s[-6:]); tap("Stop", exact=True, wait=4); s = seen(); ok("Connect Dropbox" in s, "stopping works", s[:3]); print(box()["tokens"])
