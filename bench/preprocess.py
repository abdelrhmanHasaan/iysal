"""Shared image preprocessing.

Both engines get the same two conditions so the comparison is like for like:

  native -- the image exactly as it is in the corpus
  prep   -- trim the near-white page margin, then scale the receipt so its long
            side lands in [1400, 2200] px. Egyptian receipts arrive as phone
            photos of a small slip on a large page; without the trim, most of
            the sensor is spent on the desk.
"""
from PIL import Image, ImageOps

MIN_SIDE, MAX_SIDE = 1400, 2200


def to_gray(im):
    return im.convert("L")


def trim(im, threshold=235, pad=6):
    """Crop to the bounding box of pixels darker than `threshold`."""
    g = to_gray(im)
    w, h = g.size
    px = g.load()
    step = max(1, min(w, h) // 400)
    xs, ys = [], []
    for y in range(0, h, step):
        for x in range(0, w, step):
            if px[x, y] < threshold:
                xs.append(x)
                ys.append(y)
    if not xs:
        return im
    box = (max(0, min(xs) - pad), max(0, min(ys) - pad),
           min(w, max(xs) + pad), min(h, max(ys) + pad))
    if (box[2] - box[0]) < 40 or (box[3] - box[1]) < 40:
        return im
    return im.crop(box)


def scale_to(im, lo=MIN_SIDE, hi=MAX_SIDE):
    w, h = im.size
    long_side = max(w, h)
    if lo <= long_side <= hi:
        return im
    f = (lo / long_side) if long_side < lo else (hi / long_side)
    return im.resize((max(1, int(w * f)), max(1, int(h * f))), Image.LANCZOS)


def prepare(im, condition):
    if condition == "native":
        return im
    if condition == "prep":
        im = trim(im)
        im = scale_to(im)
        im = ImageOps.autocontrast(to_gray(im), cutoff=1)
        return im
    raise ValueError(f"unknown condition {condition!r}")
