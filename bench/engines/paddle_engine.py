"""PaddleOCR adapter (PP-OCRv4 Arabic recognition, multilingual detection)."""
import re
import time

NAME = "paddleocr"
_DET_LIMIT = 1600


def available():
    try:
        import paddleocr  # noqa: F401
        return True
    except Exception:
        return False


def version():
    try:
        import paddle, paddleocr
        return f"paddleocr {paddleocr.__version__} / paddle {paddle.__version__}"
    except Exception:
        return "unavailable"


class Engine:
    name = NAME

    def __init__(self, lang="ar", det_limit_side_len=_DET_LIMIT):
        from paddleocr import PaddleOCR
        self.lang = lang
        self.det_limit = det_limit_side_len
        self._ocr = PaddleOCR(use_angle_cls=True, lang=lang, show_log=False,
                              det_limit_side_len=det_limit_side_len)

    def describe(self):
        return {"engine": self.name, "version": version(), "lang": self.lang,
                "det_limit_side_len": self.det_limit, "rec_model": "arabic_PP-OCRv4_rec"}

    def read(self, image_path):
        t0 = time.time()
        res = self._ocr.ocr(str(image_path), cls=True)
        boxes = []
        if res and res[0]:
            for item in res[0]:
                poly, (text, score) = item[0], item[1]
                xs = [p[0] for p in poly]
                ys = [p[1] for p in poly]
                # PP-OCR's Arabic recogniser emits glyphs in visual order, i.e.
                # mirrored. Without this reverse every line is backwards and
                # every field scores zero while the text still looks Arabic.
                boxes.append({"text": to_logical(text), "score": float(score),
                              "x0": min(xs), "x1": max(xs),
                              "y": sum(ys) / len(ys), "h": max(ys) - min(ys)})
        lines = assemble_lines(boxes)
        return {"lines": lines, "raw": "\n".join(lines),
                "boxes": boxes, "seconds": time.time() - t0}


LTR_RUN = re.compile(r"[A-Za-z][A-Za-z0-9.,:/%-]*|[0-9][0-9.,:/%-]*[0-9]|[0-9]")


def to_logical(text):
    """Rebuild logical order from PP-OCR's visual order.

    PP-OCR's Arabic recogniser returns glyphs left-to-right as drawn. Reversing
    the string fixes the Arabic but also mirrors every number and Latin word
    inside it, so each LTR run is reversed back afterwards. Without this a date
    "18/09/2025" comes out as "5202/90/81" and scores zero while looking read.
    """
    return LTR_RUN.sub(lambda m: m.group(0)[::-1], text[::-1])


def assemble_lines(boxes, overlap=0.6):
    """Group word boxes into visual lines, then order each line right-to-left.

    Arabic receipts read right-to-left, so a line joined left-to-right comes out
    with the amount before the item name. Sorting each line by x descending
    restores reading order and keeps the numeric columns in qty/price/amount
    order. Lines themselves are ordered top-to-bottom.
    """
    if not boxes:
        return []
    rows = []
    for b in sorted(boxes, key=lambda b: b["y"]):
        placed = False
        for r in rows:
            if abs(r["y"] - b["y"]) <= overlap * max(r["h"], b["h"] or 1):
                r["items"].append(b)
                n = len(r["items"])
                r["y"] = (r["y"] * (n - 1) + b["y"]) / n
                r["h"] = max(r["h"], b["h"])
                placed = True
                break
        if not placed:
            rows.append({"y": b["y"], "h": b["h"], "items": [b]})
    rows.sort(key=lambda r: r["y"])
    out = []
    for r in rows:
        ordered = [b["text"] for b in sorted(r["items"], key=lambda b: -b["x0"])]
        out.append(" ".join(_fix_ltr_runs([w for w in ordered if w.strip()])))
    return [l for l in out if l.strip()]


LTR_ONLY = re.compile(r"^[\d.,:/%-]+$|^[A-Za-z][A-Za-z0-9.,:/%-]*$")


def _fix_ltr_runs(words):
    """Put runs of number-only / Latin-only boxes back into left-to-right order.

    The line is assembled right-to-left because Arabic reads that way, which
    silently reverses a date written "18/09/2025" into "2025/09/18" - or worse,
    into "25 9 18". Numbers inside Arabic text are LTR islands, so each maximal
    run of them is flipped back.
    """
    out, i = [], 0
    while i < len(words):
        if LTR_ONLY.match(words[i]):
            j = i
            while j < len(words) and LTR_ONLY.match(words[j]):
                j += 1
            out.extend(reversed(words[i:j]))
            i = j
        else:
            out.append(words[i])
            i += 1
    return out
