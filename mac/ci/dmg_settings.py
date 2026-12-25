"""How the Wren disk image looks (used by dmgbuild)."""
import os

app = os.environ["WREN_APP"]
files = [app]
symlinks = {"Applications": "/Applications"}
icon = os.path.join(app, "Contents/Resources/app.icns")
background = os.path.join(os.path.dirname(os.environ["WREN_DMG_SETTINGS"]),
                          "../resources/dmg_background.png")
format = "ULMO"
filesystem = "APFS"
window_rect = ((200, 200), (350, 518))
default_view = "icon-view"
icon_size = 90
icon_locations = {os.path.basename(app): (175, 130), "Applications": (175, 370)}
