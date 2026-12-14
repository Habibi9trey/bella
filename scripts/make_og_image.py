"""Rebuild the 1200 x 630 link-preview image: the primary badge on the left, the hero photo in an
arch on the right, on off-white with a soft blush glow.
Usage: .venv/bin/python scripts/make_og_image.py path/to/bellas-primary-color.png
"""
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

OFFWHITE, BLUSH, COCOA = (0xFB, 0xF7, 0xF3), (0xF2, 0xC4, 0xC0), (0x3A, 0x2A, 0x24)
src = sys.argv[1] if len(sys.argv) > 1 else "Bellas-Brand-Package/01-Logos/Primary-Badge/PNG/bellas-primary-color.png"


def arch(w, h, r):
    """Mask for an arch: a full semicircle on top, rounded corners at the bottom."""
    m = Image.new("L", (w * 4, h * 4), 0)
    d = ImageDraw.Draw(m)
    d.ellipse((0, 0, w * 4, w * 4), fill=255)
    d.rounded_rectangle((0, w * 2, w * 4, h * 4), radius=r * 4, fill=255)
    return m.resize((w, h), Image.LANCZOS)


canvas = Image.new("RGB", (1200, 630), OFFWHITE)
glow = Image.new("L", (1200, 630), 0)
ImageDraw.Draw(glow).ellipse((620, -160, 1360, 640), fill=255)
glow = glow.filter(ImageFilter.GaussianBlur(120)).point(lambda v: int(v * 0.55))
canvas = Image.composite(Image.new("RGB", canvas.size, BLUSH), canvas, glow)

badge = Image.open(src).convert("RGBA")
h = 520
w = round(badge.width * h / badge.height)
badge = badge.resize((w, h), Image.LANCZOS)
canvas.paste(badge, (320 - w // 2, 55), badge)

hero = Image.open("salon/static/salon/img/hero-753.webp").convert("RGB")
aw, ah, ax, ay = 400, 540, 720, 45
s = max(aw / hero.width, ah / hero.height)
hero = hero.resize((round(hero.width * s), round(hero.height * s)), Image.LANCZOS)
hero = hero.crop(((hero.width - aw) // 2, 0, (hero.width - aw) // 2 + aw, ah))
ring = arch(aw + 40, ah + 40, 40)
hole = Image.new("L", ring.size, 0)
hole.paste(arch(aw + 36, ah + 36, 38), (2, 2))
ring = ImageChops.subtract(ring, hole).point(lambda v: int(v * 0.35))
canvas.paste(Image.new("RGB", ring.size, COCOA), (ax - 34, ay - 10), ring)
canvas.paste(hero, (ax, ay), arch(aw, ah, 28))

canvas.save("salon/static/salon/img/og-image.jpg", quality=86, optimize=True, progressive=True)
print("Wrote salon/static/salon/img/og-image.jpg")
