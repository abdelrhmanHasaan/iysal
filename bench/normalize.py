"""Text and number normalisation shared by every engine and every metric.

Two levels are used throughout the benchmark:

  light(x)  -- digits folded to ASCII, whitespace collapsed, surrounding
               currency/punctuation trimmed.  This is what "exact match" uses,
               because a correct reading that differs only in a stray space is
               not a different reading.
  norm(x)   -- light(x) plus Arabic orthographic folding (alef/hamza forms,
               ta marbuta, alef maqsura, tashkeel, tatweel), punctuation
               removal and case folding.  This is what "normalised match" uses.
"""
import re
import unicodedata

ARABIC_INDIC = {ord(c): str(i) for i, c in enumerate("٠١٢٣٤٥٦٧٨٩")}
EXTENDED_ARABIC_INDIC = {ord(c): str(i) for i, c in enumerate("۰۱۲۳۴۵۶۷۸۹")}

TASHKEEL = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]")
TATWEEL = "\u0640"
ZERO_WIDTH = re.compile(r"[\u200B-\u200F\u202A-\u202E\uFEFF]")

# currency words that carry no field information
CURRENCY = re.compile(
    r"(جنيه|جنيهاً|جنيها|ج\.م|ج‌م|EGP|L\.E|LE|E£|ريال|SAR)\b", re.IGNORECASE
)

AR_FOLD = {
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ا": "ا",
    "ى": "ي", "ئ": "ي", "ؤ": "و", "ة": "ه",
}


def fold_digits(s: str) -> str:
    s = s.translate(ARABIC_INDIC).translate(EXTENDED_ARABIC_INDIC)
    return s.replace("\u066B", ".").replace("\u066C", "")


def strip_marks(s: str) -> str:
    s = TASHKEEL.sub("", s)
    s = s.replace(TATWEEL, "")
    return ZERO_WIDTH.sub("", s)


def light(s) -> str:
    if s is None:
        return ""
    s = fold_digits(str(s))
    s = unicodedata.normalize("NFKC", s)
    s = ZERO_WIDTH.sub("", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = s.strip(" .,:;*-=_|/\\·•")
    return s


def norm(s) -> str:
    s = light(s)
    s = strip_marks(s)
    s = "".join(AR_FOLD.get(ch, ch) for ch in s)
    s = CURRENCY.sub(" ", s)
    # remove punctuation but keep decimal points inside numbers
    s = re.sub(r"[^\w\s.]", " ", s)
    s = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", s)
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


NUM_RE = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:[.,]\d+)?")


def numbers_in(s: str):
    """All numbers on a line, as floats, in reading order. Arabic separators handled."""
    if s is None:
        return []
    s = fold_digits(s)
    out = []
    for m in NUM_RE.finditer(s):
        tok = m.group(0)
        # "1,234" is a thousands separator, "1,50" is a decimal comma
        if "," in tok and "." not in tok:
            head, _, tail = tok.rpartition(",")
            tok = head.replace(",", "") + ("." + tail if len(tail) != 3 else tail)
        tok = tok.replace(",", "")
        try:
            out.append(float(tok))
        except ValueError:
            pass
    return out


def money(x) -> str:
    """Canonical 2dp string for a monetary value, or ''."""
    if x is None:
        return ""
    try:
        return f"{float(x):.2f}"
    except (TypeError, ValueError):
        return ""


def same_money(a, b, tol=0.005) -> bool:
    if a is None or b is None:
        return False
    try:
        return abs(float(a) - float(b)) <= tol
    except (TypeError, ValueError):
        return False


def iso_date(s):
    """Best-effort ISO date from an Egyptian receipt date string, or None.

    Egyptian receipts print dd/mm/yyyy far more often than mm/dd/yyyy, so an
    ambiguous a/b/c is read as day/month/year. Two-digit years are 2000s.
    """
    if not s:
        return None
    s = fold_digits(str(s))
    m = re.search(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        return _mk(y, mo, d)
    m = re.search(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})", s)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if y < 100:
            y += 2000
        return _mk(y, mo, d)
    return None


def _mk(y, mo, d):
    if not (1 <= mo <= 12 and 1 <= d <= 31):
        return None
    return f"{y:04d}-{mo:02d}-{d:02d}"
