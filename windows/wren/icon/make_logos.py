#!/usr/bin/env python3
"""Draw Wren's in-browser logos (the bird) and copy them over Helium's.

Writes, under <chromium src>:
  chrome/app/theme/chromium/product_logo{.svg,_animation.svg,_N.png,_22_mono.png}
  chrome/app/theme/default_{100,200}_percent/chromium/product_logo_{16,32}.png
  chrome/app/theme/default_{100,200}_percent/chromium/product_logo_name_22{,_white}.png
  components/helium_onboarding/src/components/WrenLogo.svelte
and points the setup pages' logo at WrenLogo.

The bird comes from wren.svg through bird.py, as the app icon does
(make_app_icon.py).

Usage: make_logos.py <chromium src dir>
"""

import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bird  # noqa: E402  (wren/icon/bird.py: the bird from wren.svg)


def tile(size):
    """The bird on its orange tile, with Helium's tile corners."""
    return bird.tile(size)


def mono(size, colour=(0, 0, 0)):
    """The bird alone in one colour, filling the square."""
    return bird.glyph(size, colour)


def wordmark(scale, colour):
    h = 22 * scale
    w = 97 * scale
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    img.alpha_composite(tile(h))
    font = None
    for f in ("/System/Library/Fonts/SFNS.ttf", "/System/Library/Fonts/Helvetica.ttc",
              "C:/Windows/Fonts/segoeui.ttf"):
        try:
            font = ImageFont.truetype(f, 15 * scale)
            break
        except OSError:
            pass
    d = ImageDraw.Draw(img)
    d.text((h + 6 * scale, h / 2), "Wren", font=font, fill=colour + (255,), anchor="lm")
    return img


SVG = bird.svg_tile()

_MASK = bird.svg_bird("#fff").replace('"', "'").replace("#", "%23")

SVELTE = f"""<script lang="ts">
    // Wren's bird, drop-in for helium-prism's HeliumLogo (same props).
    import type {{ ClassValue }} from "svelte/elements";
    type Props = {{ height?: string; text?: boolean; class?: ClassValue }};
    let {{ height = "28px", text = false, class: className }}: Props = $props();
</script>

<span class={{["wren-logo", className]}} style:height aria-hidden="true">
    <span class="wren-mark"></span>
    {{#if text}}<span class="wren-name">Wren</span>{{/if}}
</span>

<style>
    .wren-logo {{
        display: inline-flex;
        align-items: center;
        gap: 0.3em;
        color: currentColor;
        flex: 0 0 auto;
        width: auto;
    }}
    .wren-mark {{
        display: block;
        height: 86%;
        aspect-ratio: 1;
        background: currentColor;
        mask: url("data:image/svg+xml,{_MASK}") center / contain no-repeat;
    }}
    .wren-name {{
        font-weight: 600;
        line-height: 1;
    }}
</style>
"""


def use_wren_logo(onboarding: Path):
    """Swap HeliumLogo from helium-prism for WrenLogo, keeping the name in use."""
    for path in (onboarding / "src").rglob("*.svelte"):
        text = path.read_text(encoding="utf-8")
        if ("HeliumLogo" not in text or "WrenLogo.svelte\"" in text
                or path.name == "WrenLogo.svelte"):  # already done; safe to rerun
            continue
        new = re.sub(r"(import\s*\{[^}]*?)\bHeliumLogo\s*,\s*", r"\1", text, count=1)
        new = re.sub(r"(import\s*\{[^}]*?),\s*HeliumLogo\b", r"\1", new, count=1)
        rel = "../components/WrenLogo.svelte" if path.parent.name != "components" else "./WrenLogo.svelte"
        new = new.replace("<script lang=\"ts\">",
                          f"<script lang=\"ts\">\n    import HeliumLogo from \"{rel}\";", 1)
        if new != text:
            path.write_text(new, encoding="utf-8", newline="\n")


# Vector icons (Chromium's .icon format) for the address bar, menus and
# notifications: the bird alone, and the bird on its tile.
def vector_icon_mono():
    return bird.vector_icon(56, 0.93)


def vector_icon_color():
    return bird.vector_icon(256, 0.70, tile_argb=(0xFF,) + bird.MID)


MONO_ICON_PATHS = [
    "chrome/app/vector_icons/browser_logo.icon",
    "chrome/app/vector_icons/browser_logo_old.icon",
    "chrome/app/vector_icons/chrome_product.icon",
    "components/omnibox/browser/vector_icons/chrome_product.icon",
    "components/omnibox/browser/vector_icons/product_chrome_refresh.icon",
    "components/omnibox/browser/vector_icons/product_chrome_refresh_old.icon",
    "components/omnibox/browser/vector_icons/product_old.icon",
    "components/vector_icons/chromium/product.icon",
    "ui/message_center/vector_icons/chrome_product.icon",
    "ui/message_center/vector_icons/product_old.icon",
]
COLOR_ICON_PATHS = ["components/vector_icons/chromium/product_refresh.icon"]


def glyph(size, colour):
    """The bird alone on transparent, for small single-colour icons."""
    return mono(size, colour)


def wide_wordmark(scale, colour):
    """Bird and "Wren", 140x32 at 1x, as on error and about pages."""
    w, h = 140 * scale, 32 * scale
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    g = glyph(int(26 * scale), colour)
    img.alpha_composite(g, (int(2 * scale), (h - g.height) // 2))
    font = None
    for f in ("/System/Library/Fonts/SFNS.ttf", "/System/Library/Fonts/Helvetica.ttc",
              "C:/Windows/Fonts/segoeui.ttf"):
        try:
            font = ImageFont.truetype(f, 24 * scale)
            break
        except OSError:
            pass
    ImageDraw.Draw(img).text((int(36 * scale), h / 2), "Wren", font=font,
                             fill=colour + (255,), anchor="lm")
    return img


def write_more_logos(src):
    for rel in MONO_ICON_PATHS:
        path = src / rel
        if path.exists():
            path.write_text(vector_icon_mono(), encoding="utf-8", newline="\n")
    for rel in COLOR_ICON_PATHS:
        path = src / rel
        if path.exists():
            path.write_text(vector_icon_color(), encoding="utf-8", newline="\n")
    common = src / "chrome/app/theme"
    glyph(16, (0x3C, 0x40, 0x43)).save(common / "default_100_percent/common/favicon_ntp.png")
    glyph(32, (0x3C, 0x40, 0x43)).save(common / "default_200_percent/common/favicon_ntp.png")
    res = src / "components/resources"
    wide_wordmark(1, (0x16, 0x16, 0x18)).save(res / "default_100_percent/chromium/product_logo.png")
    wide_wordmark(1, (0xFF, 0xFF, 0xFF)).save(res / "default_100_percent/chromium/product_logo_white.png")
    wide_wordmark(2, (0x16, 0x16, 0x18)).save(res / "default_200_percent/chromium/product_logo.png")
    wide_wordmark(2, (0xFF, 0xFF, 0xFF)).save(res / "default_200_percent/chromium/product_logo_white.png")
    tile(128).save(src / "components/helium_onboarding/public/favicon.png")


def main():
    src = Path(sys.argv[1]).resolve()
    theme = src / "chrome/app/theme"
    for n in (16, 24, 48, 64, 128, 256):
        tile(n).save(theme / f"chromium/product_logo_{n}.png")
    mono(22).convert("LA").save(theme / "chromium/product_logo_22_mono.png")
    (theme / "chromium/product_logo.svg").write_text(SVG, encoding="utf-8", newline="\n")
    (theme / "chromium/product_logo_animation.svg").write_text(SVG, encoding="utf-8", newline="\n")
    for pct, s in (("100", 1), ("200", 2)):
        d = theme / f"default_{pct}_percent/chromium"
        tile(16 * s).save(d / "product_logo_16.png")
        tile(32 * s).save(d / "product_logo_32.png")
        wordmark(s, (0x20, 0x20, 0x22)).save(d / "product_logo_name_22.png")
        wordmark(s, (0xFF, 0xFF, 0xFF)).save(d / "product_logo_name_22_white.png")
    onboarding = src / "components/helium_onboarding"
    (onboarding / "src/components/WrenLogo.svelte").write_text(SVELTE, encoding="utf-8", newline="\n")
    use_wren_logo(onboarding)
    index = onboarding / "index.html"
    index.write_text(index.read_text(encoding="utf-8").replace("<title>Helium Setup</title>", "<title>Wren Setup</title>"), encoding="utf-8", newline="\n")
    write_more_logos(src)
    print("wren: logos written")


if __name__ == "__main__":
    main()
