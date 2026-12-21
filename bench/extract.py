"""Rule-based field extraction from OCR text lines.

One extractor, shared by every engine. The benchmark measures the pipeline a
person would actually deploy (OCR -> rules -> fields), so the extractor is
fixed and identical across engines; nothing here is tuned per engine or per
receipt. Where a rule cannot decide it returns None instead of guessing: a
missing field is a miss, a guessed field is a lie.
"""
import re

from .normalize import fold_digits, iso_date, light, norm, numbers_in

# --- label lexicons -------------------------------------------------------
# Lines whose label means "the amount the customer pays".
TOTAL_LABELS = (
    "الاجمالي", "الاجمالى", "المجموع", "مجموع", "المطلوب", "المستحق",
    "صافي", "الصافي", "المبلغ", "اجمالي الفاتورة", "اجمالي الطلب",
    "المجموع الكلي", "الاجمالي النهائي", "المطلوب سداده",
    "total", "grand total", "net total", "net amount", "amount due",
    "amount payable", "balance due", "total amount",
)
# Lines that mention an amount but are not the total.
TOTAL_NOT = (
    "قبل الضريبه", "قبل الضريبة", "المدفوع", "المدفوعه", "الباقي", "الباقى",
    "تغيير", "المسترجع", "نقدي", "الدفع", "المتبقي", "الخصم", "خصم",
    "الرصيد", "المتاح", "الفكه", "الفكة",
    "paid", "change", "cash", "sub total", "subtotal", "discount",
    "tendered", "balance", "available",
)
VAT_LABELS = (
    "ضريبة القيمة المضافة", "ضريبة المبيعات", "ض.ق.م", "ض ق م", "ضريبة", "ضريبه",
    "vat", "value added tax", "sales tax",
)
# "الرقم الضريبي" is the shop's tax registration number, not the tax amount.
VAT_NOT = (
    "قبل الضريبه", "قبل الضريبة", "before tax", "excl", "subtotal", "sub total",
    "الرقم الضريبي", "الرقم الضريبى", "رقم ضريبي", "رقم التسجيل الضريبي",
    "ضريبي", "tax no", "tax reg", "tax id", "trn", "vat no", "vat reg",
)
DATE_LABELS = ("التاريخ", "تاريخ", "date")
PERIOD_LABELS = ("شهر", "period", "دورة", "عن شهر")

HEADER_WORDS = (
    "فاتورة", "ايصال", "إيصال", "بوليصة", "بيان", "كشف", "سند", "مذكرة",
    "invoice", "receipt", "bill", "tax invoice", "statement",
)
# Metadata lines that can never be a shop name.
META_WORDS = (
    "رقم", "هاتف", "تليفون", "موبايل", "تاريخ", "وقت", "ساعه", "كاشير",
    "البائع", "المستخدم", "الماكينه", "التفويض", "صفحة",
    "phone", "tel", "date", "time", "cashier", "user", "no.", "invoice",
)
ADDRESS_WORDS = (
    "شارع", "ميدان", "بجوار", "امام", "طريق", "محافظه", "مركز", "قرية",
    "الاسكندريه", "القاهره", "الجيزه", "فرع",
    "street", "road", "branch", "floor",
)
PHONE_RE = re.compile(r"(?:\+?20|0)?1[0125]\d{8}\b|^0\d{1,2}[- ]?\d{7,8}$")
DIGITS_ONLY = re.compile(r"^[\d\s.,:/()\-]+$")


def _has(line, words):
    """Word-aware containment: short tokens must match a whole word.

    A bare substring test on Arabic is a trap - "ش" (street) is a letter inside
    half the vocabulary - so single-word tokens are matched on boundaries.
    """
    n = norm(line)
    for w in words:
        wn = norm(w)
        if not wn:
            continue
        if len(wn) <= 3 and re.fullmatch(r"[a-z.]+", wn):
            if re.search(rf"(?<![a-z]){re.escape(wn)}(?![a-z])", n):
                return True
        elif wn in n:
            return True
    return False


def _is_label(line, labels, not_labels=()):
    if not _has(line, labels):
        return False
    if not_labels and _has(line, not_labels):
        return False
    return True


def _is_bare_number(line):
    t = light(line)
    return bool(t) and bool(DIGITS_ONLY.match(fold_digits(t)))


def _amount_on(line):
    """Last number on a line, ignoring a number that is really a percentage."""
    f = fold_digits(line)
    kept = []
    for m in re.finditer(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:[.,]\d+)?", f):
        if re.match(r"\s*(%|٪)", f[m.end():]):
            continue
        kept.append(m.group(0))
    if not kept:
        return None
    from .normalize import numbers_in as _n
    vals = _n(kept[-1])
    return vals[-1] if vals else None


def _labelled_amount(lines, labels, not_labels):
    """Find a labelled amount, allowing the number to sit on the next line."""
    for i in range(len(lines) - 1, -1, -1):
        line = lines[i]
        if not _is_label(line, labels, not_labels):
            continue
        v = _amount_on(line)
        if v is not None:
            return {"value": v, "raw": light(line), "line": line}
        for j in (i + 1, i + 2):
            if j < len(lines) and _is_bare_number(lines[j]):
                return {"value": numbers_in(lines[j])[-1], "raw": light(lines[j]), "line": lines[j]}
    return None


def extract_total(lines):
    return _labelled_amount(lines, TOTAL_LABELS, TOTAL_NOT)


RATE_LINE = re.compile(r"^\s*(?:ضريبة[^\d]*)?14\s*(?:%|٪)")


def extract_vat(lines):
    hit = _labelled_amount(lines, VAT_LABELS, VAT_NOT)
    if hit:
        return hit
    # Egyptian standard VAT is 14%. Receipts often print "14% 25.87" with no
    # label at all, so a bare 14% line carrying a second number is read as VAT.
    for line in reversed(lines):
        if RATE_LINE.match(fold_digits(line)):
            v = _amount_on(line)
            if v is not None:
                return {"value": v, "raw": light(line), "line": line}
    return None


def extract_date(lines):
    for line in lines:
        if _is_label(line, DATE_LABELS) and not _has(line, PERIOD_LABELS):
            d = iso_date(line)
            if d:
                return {"iso": d, "raw": light(line), "line": line}
    for line in lines:
        if _has(line, PERIOD_LABELS) or _has(line, ("الوقت", "time", "ساعه")):
            continue
        d = iso_date(line)
        if d:
            return {"iso": d, "raw": light(line), "line": line}
    return None


def extract_merchant(lines):
    for line in lines[:8]:
        t = light(line)
        if len(norm(t)) < 3:
            continue
        if DIGITS_ONLY.match(fold_digits(t)):
            continue
        if PHONE_RE.search(fold_digits(t)):
            continue
        if _has(t, META_WORDS):
            continue
        if _has(t, ADDRESS_WORDS) and len(norm(t)) > 14:
            continue
        if _has(t, HEADER_WORDS) and len(norm(t)) < 40:
            continue
        return {"raw": t, "line": line}
    return None


# name + three numbers on one line
TAIL3 = re.compile(r"^(?P<name>.*?)[\s\-|]*(?P<n1>\d+(?:\.\d+)?)\s+(?P<n2>\d+(?:\.\d+)?)\s+(?P<n3>\d+(?:\.\d+)?)\s*$")
# name + "qty x price" on one line
TAILX = re.compile(r"^(?P<name>.*?)[\s\-|]*(?P<n1>\d+)\s*[xX×*]\s*(?P<n2>\d+(?:\.\d+)?)\s*$")
# name + two numbers on one line
TAIL2 = re.compile(r"^(?P<name>.*?)[\s\-|]*(?P<n1>\d+(?:\.\d+)?)\s+(?P<n2>\d+(?:\.\d+)?)\s*$")
# a numbers-only line: optional code, then "qty x price" or three numbers
ONLY_X = re.compile(r"^(?:\S+\s+)?(?P<n1>\d+)\s*[xX×*]\s*(?P<n2>\d+(?:\.\d+)?)$")
ONLY_3 = re.compile(r"^(?:\S+\s+)?(?P<n1>\d+(?:\.\d+)?)\s+(?P<n2>\d+(?:\.\d+)?)\s+(?P<n3>\d+(?:\.\d+)?)$")

LABELISH = TOTAL_LABELS + VAT_LABELS + TOTAL_NOT + VAT_NOT + DATE_LABELS


UNITS = ("قطعة", "قطع", "كجم", "كيلو", "علبة", "عبوة", "كيس", "لتر", "متر",
         "وحدة", "حبة", "زجاجة", "أنبوبة", "انبوبة", "باكو", "دستة")


def _clean_name(s):
    s = light(s)
    s = re.sub(r"^\S*\d{4,}\s+", "", s)  # leading product code
    s = s.strip(" -|.")
    for u in UNITS:
        if s.endswith(" " + u):
            s = s[: -len(u) - 1].strip()
    return s


def extract_items(lines):
    """Item rows, from the two layouts Egyptian receipts actually use.

    Single-line:  <name> <qty> <unit price> <amount>   or   <name> <qty> x <price>
    Two-line:     <name>            (a narrow thermal slip cannot fit both)
                  <code> <qty> x <price>
    """
    items = []

    def prev_name(idx):
        if idx <= 0:
            return None
        name = _clean_name(lines[idx - 1])
        if len(norm(name)) < 2 or _has(name, LABELISH) or _is_bare_number(name):
            return None
        return name

    for idx, line in enumerate(lines):
        t = fold_digits(light(line))
        if _has(t, LABELISH):
            continue
        m = TAIL3.match(t)
        if m and len(norm(m.group("name"))) >= 2:
            items.append({"name": _clean_name(m.group("name")), "qty": float(m.group("n1")),
                          "unit_price": float(m.group("n2")), "amount": float(m.group("n3"))})
            continue
        m = TAILX.match(t)
        if m:
            name = m.group("name").strip()
            if DIGITS_ONLY.match(name):
                name = prev_name(idx)
            if name and len(norm(name)) >= 2:
                q, pp = float(m.group("n1")), float(m.group("n2"))
                items.append({"name": _clean_name(name), "qty": q,
                              "unit_price": pp, "amount": round(q * pp, 2)})
                continue
        m = TAIL2.match(t)
        if m and len(norm(m.group("name"))) >= 2:
            a, b = float(m.group("n1")), float(m.group("n2"))
            items.append({"name": _clean_name(m.group("name")),
                          "qty": a if a == int(a) and 0 < a <= 99 else None,
                          "unit_price": None, "amount": b})
            continue
        m = ONLY_X.match(t) or ONLY_3.match(t)
        if m:
            name = prev_name(idx)
            if name:
                if m.re is ONLY_X:
                    q, pp = float(m.group("n1")), float(m.group("n2"))
                    items.append({"name": name, "qty": q, "unit_price": pp,
                                  "amount": round(q * pp, 2)})
                else:
                    items.append({"name": name, "qty": float(m.group("n1")),
                                  "unit_price": float(m.group("n2")),
                                  "amount": float(m.group("n3"))})
    return items


def extract(lines):
    lines = [l for l in (light(x) for x in lines) if l]
    return {
        "merchant": extract_merchant(lines),
        "date": extract_date(lines),
        "total": extract_total(lines),
        "vat": extract_vat(lines),
        "items": extract_items(lines),
    }
