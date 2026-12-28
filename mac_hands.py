"""Real keyboard, mouse, screen colours and names of things, on GitHub's Mac.

Only for a computer nobody is using: it moves the real mouse and types.
"""
import io, os, subprocess, sys, time
import Quartz as Q
from ApplicationServices import (AXUIElementCopyAttributeValue, AXUIElementCreateApplication, AXValueGetValue, AXIsProcessTrusted,
                                 kAXValueCGPointType, kAXValueCGSizeType)
from PIL import Image, ImageCms

# The Windows key numbers see.py uses, as Mac ones.
CODES = {0x54: 17, 0x4C: 37, 0x57: 13, 0x0D: 36, 0x1B: 53, 0x28: 125}


def post(event):
    Q.CGEventPost(Q.kCGHIDEventTap, event)


def key(vk, ctrl=False, wait=2):
    for down in (True, False):
        e = Q.CGEventCreateKeyboardEvent(None, CODES[vk], down)
        Q.CGEventSetFlags(e, Q.kCGEventFlagMaskCommand if ctrl else 0)
        post(e); time.sleep(0.05)
    time.sleep(wait)


def type_text(text):
    for ch in text:
        for down in (True, False):
            e = Q.CGEventCreateKeyboardEvent(None, 0, down)
            Q.CGEventSetFlags(e, 0)
            Q.CGEventKeyboardSetUnicodeString(e, 1, ch)
            post(e); time.sleep(0.02)
        time.sleep(0.03)


def move(x, y):
    was = Q.CGEventGetLocation(Q.CGEventCreate(None))
    for n in range(1, 9):
        at = (was.x + (x - was.x) * n / 8, was.y + (y - was.y) * n / 8)
        post(Q.CGEventCreateMouseEvent(None, Q.kCGEventMouseMoved, at, Q.kCGMouseButtonLeft)); time.sleep(0.015)


def click(x, y):
    move(x, y); time.sleep(0.3)
    for kind in (Q.kCGEventLeftMouseDown, Q.kCGEventLeftMouseUp):
        post(Q.CGEventCreateMouseEvent(None, kind, (x, y), Q.kCGMouseButtonLeft)); time.sleep(0.06)


def where():
    at = Q.CGEventGetLocation(Q.CGEventCreate(None))
    return (round(at.x), round(at.y))


def picture():
    """The screen in ordinary web colours, at one pixel per point."""
    path = os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), "hands.png")
    subprocess.run(["screencapture", "-x", path], check=True)
    im = Image.open(path); profile = im.info.get("icc_profile"); im = im.convert("RGB")
    if profile:
        im = ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(profile)), ImageCms.createProfile("sRGB"), outputMode="RGB")
    wide = int(Q.CGDisplayBounds(Q.CGMainDisplayID()).size.width)
    return im if im.width == wide else im.resize((wide, round(im.height * wide / im.width)), Image.NEAREST)


def dark(on):
    r = subprocess.run(["osascript", "-e", f'tell application "System Events" to tell appearance preferences to set dark mode to {"true" if on else "false"}'],
                       capture_output=True, text=True, timeout=30)
    if r.returncode:
        print("dark mode:", r.stderr.strip(), flush=True)
        # The same setting, written directly and announced to the apps that are open.
        subprocess.run(["defaults", "write", "-g", "AppleInterfaceStyle", "Dark"] if on else ["defaults", "delete", "-g", "AppleInterfaceStyle"], capture_output=True)
        from Foundation import NSDistributedNotificationCenter
        NSDistributedNotificationCenter.defaultCenter().postNotificationName_object_userInfo_deliverImmediately_("AppleInterfaceThemeChangedNotification", None, None, True)
    time.sleep(3)


def attr(e, name):
    err, v = AXUIElementCopyAttributeValue(e, name, None)
    return v if err == 0 else None


def walk(e, deep=0, limit=40):
    yield e
    if deep < limit:
        for c in attr(e, "AXChildren") or []:
            yield from walk(c, deep + 1, limit)


def box(e):
    p, s = attr(e, "AXPosition"), attr(e, "AXSize")
    if p is None or s is None:
        return None
    p, s = AXValueGetValue(p, kAXValueCGPointType, None)[1], AXValueGetValue(s, kAXValueCGSizeType, None)[1]
    return (p.x, p.y, s.width, s.height)


def names(e):
    return [str(attr(e, a) or "") for a in ("AXTitle", "AXDescription", "AXHelp")]


def boxes(pid, name=None, role=None, subrole=None):
    """Where every part of Wren's windows with this name (or role) is on the screen."""
    out = []
    for w in attr(AXUIElementCreateApplication(pid), "AXWindows") or []:
        for e in walk(w):
            if role and attr(e, "AXRole") != role or subrole and attr(e, "AXSubrole") != subrole:
                continue
            if name and name not in names(e):
                continue
            b = box(e)
            if b and b[2] > 0:
                out.append(b)
    return out


def all_names(pid):
    """Every named part, to read in the log when something can't be found."""
    out = []
    for w in attr(AXUIElementCreateApplication(pid), "AXWindows") or []:
        for e in walk(w):
            n = [x for x in names(e) if x]
            if n:
                out.append((str(attr(e, "AXRole")), n[0][:40], tuple(round(v) for v in box(e) or ())))
    return out


def menu(pid, title):
    """The lines of one menu in the bar at the top of the screen."""
    bar = attr(AXUIElementCreateApplication(pid), "AXMenuBar")
    for item in attr(bar, "AXChildren") or [] if bar else []:
        if attr(item, "AXTitle") == title:
            return [str(attr(l, "AXTitle") or "") for m in attr(item, "AXChildren") or [] for l in attr(m, "AXChildren") or []]
    return None


def lights_strength(pid):
    """Whether the front window is the active one, which decides if the buttons are coloured or grey."""
    from AppKit import NSWorkspace
    front = NSWorkspace.sharedWorkspace().frontmostApplication()
    return "active" if front and front.processIdentifier() == pid else f"behind {front.localizedName() if front else None}"


def less_movement():
    """Turns the Mac's Reduce motion setting off if it is on; says how it was and is."""
    from AppKit import NSWorkspace
    ask = "from AppKit import NSWorkspace; print(NSWorkspace.sharedWorkspace().accessibilityDisplayShouldReduceMotion())"
    was = NSWorkspace.sharedWorkspace().accessibilityDisplayShouldReduceMotion()
    r = subprocess.run(["defaults", "write", "com.apple.universalaccess", "reduceMotion", "-bool", "false"], capture_output=True, text=True)
    time.sleep(1)
    now = subprocess.run([sys.executable, "-c", ask], capture_output=True, text=True).stdout.strip()
    return f"was {bool(was)}, now {now} {r.stderr.strip()}"


def trusted():
    return bool(AXIsProcessTrusted())
