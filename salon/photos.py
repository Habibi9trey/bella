"""Turn an uploaded phone photo into two small WebP images for the gallery."""
import hashlib
from io import BytesIO

from PIL import Image, ImageOps

MAX_UPLOAD_MB = 15
MAX_PIXELS = 40_000_000  # about a 48-megapixel phone photo; refuses "image bombs"
RATIO = 4 / 5            # every gallery tile is portrait 4:5
SIZES = {"large": 1200, "small": 600}


class PhotoError(ValueError):
    pass


def process(upload):
    """Return a dict with large/small WebP bytes, size and a short digest.
    Raises PhotoError with a message for the owner if the file can't be used."""
    if upload.size > MAX_UPLOAD_MB * 1024 * 1024:
        raise PhotoError(f"That photo is too big. Please choose one under {MAX_UPLOAD_MB} MB.")
    try:
        with Image.open(upload) as im:
            if im.width * im.height > MAX_PIXELS:
                raise PhotoError("That photo is too big. Please choose a smaller one.")
            im = ImageOps.exif_transpose(im)  # phones store rotation separately; apply it
            im = im.convert("RGB")             # also drops location and other hidden details
    except PhotoError:
        raise
    except Exception:
        raise PhotoError("We couldn't open that file. Please choose a JPG, PNG or WebP photo.")

    # Centre-crop to 4:5, keeping a little more of the top (faces and partings).
    w, h = im.size
    if w / h > RATIO:
        nw = round(h * RATIO)
        im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
    else:
        nh = round(w / RATIO)
        top = round((h - nh) * 0.35)
        im = im.crop((0, top, w, top + nh))

    out = {}
    for key, width in SIZES.items():
        copy = im if im.width <= width else im.resize((width, round(width / RATIO)), Image.LANCZOS)
        buf = BytesIO()
        copy.save(buf, "WEBP", quality=80, method=6)
        out[key] = buf.getvalue()
        if key == "large":
            out["width"], out["height"] = copy.size
    out["digest"] = hashlib.sha256(out["large"]).hexdigest()[:12]
    return out
