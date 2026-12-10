"""Rebuild the 1200 x 630 link-preview image from the primary badge on off-white.
Usage: .venv/bin/pip install Pillow && .venv/bin/python scripts/make_og_image.py path/to/bellas-primary-color.png
"""
import sys

from PIL import Image

src = sys.argv[1] if len(sys.argv) > 1 else "Bellas-Brand-Package/01-Logos/Primary-Badge/PNG/bellas-primary-color.png"
badge = Image.open(src).convert("RGBA")
canvas = Image.new("RGB", (1200, 630), (0xFB, 0xF7, 0xF3))  # off-white
h = 540
w = round(badge.width * h / badge.height)
badge = badge.resize((w, h), Image.LANCZOS)
canvas.paste(badge, ((1200 - w) // 2, (630 - h) // 2), badge)
canvas.save("salon/static/salon/img/og-image.jpg", quality=88)
print("Wrote salon/static/salon/img/og-image.jpg")
