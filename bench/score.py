"""Per-field scoring.

Every field is scored twice:

  exact -- the surface form agrees: same characters after folding Arabic-Indic
           digits to ASCII and collapsing whitespace. "520.00" vs "520.0" and
           "الإجمالي" vs "الاجمالي" both fail here.
  norm  -- the meaning agrees: numbers compared as numbers, Arabic folded
           (alef/hamza forms, ta marbuta, alef maqsura, tashkeel), punctuation
           and currency words dropped, dates compared as ISO dates.

Reporting both is the point: a pipeline that only ever gets the number right
but drops the decimal places is not the same product as one that gets both, and
one aggregate accuracy hides that.
"""
import re

from .normalize import fold_digits, light, money, norm, same_money

FIELDS = ("merchant", "date", "total", "vat", "items")

DATE_TOKEN = re.compile(r"\d{1,4}[-/.]\d{1,2}[-/.]\d{2,4}")


def _date_token(s):
    if not s:
        return ""
    m = DATE_TOKEN.search(fold_digits(s))
    return m.group(0) if m else ""


def score_scalar(pred, gold, field):
    """pred: extraction dict or None. gold: {"raw": str, "value"/"iso": ...}"""
    out = {"exact": None, "norm": None}
    if gold is None:
        return out
    if field in ("total", "vat"):
        gval = gold.get("value")
        if field == "vat" and (gval is None or gval == 0):
            # No VAT was printed on the receipt: "absent" is the right answer.
            ok = pred is None or same_money(pred.get("value"), 0)
            out["exact"] = ok
            out["norm"] = ok
            out["gold_absent"] = True
            return out
        if pred is None:
            out["exact"] = out["norm"] = False
            return out
        out["exact"] = light(money(pred.get("value"))) == light(money(gval))
        out["norm"] = same_money(pred.get("value"), gval)
        return out
    if field == "date":
        if pred is None:
            out["exact"] = out["norm"] = False
            return out
        out["exact"] = _date_token(pred.get("raw")) == _date_token(gold.get("raw"))
        out["norm"] = pred.get("iso") is not None and pred.get("iso") == gold.get("iso")
        return out
    if field == "merchant":
        if pred is None:
            out["exact"] = out["norm"] = False
            return out
        p, g = light(pred.get("raw")), light(gold.get("raw"))
        out["exact"] = p == g
        np_, ng = norm(p), norm(g)
        out["norm"] = bool(np_) and (np_ == ng or (len(np_) > 4 and (np_ in ng or ng in np_)))
        return out
    raise ValueError(field)


def _match_items(pred_items, gold_items, key):
    """Greedy one-to-one matching of predicted rows to gold rows."""
    used = set()
    pairs = []
    for gi, g in enumerate(gold_items):
        for pi, p in enumerate(pred_items):
            if pi in used:
                continue
            if key(p, g):
                pairs.append((gi, pi))
                used.add(pi)
                break
    return pairs


def _names(g):
    """Every printed name a gold item is allowed to appear as.

    The corpus records an Arabic and an English name per item and some layouts
    print the English one, so matching only the Arabic name would score a
    correct reading as a miss.
    """
    out = []
    for k in ("name", "name_en"):
        v = g.get(k)
        if v:
            out.append(v)
    return out or [""]


def _item_key_exact(p, g):
    return (any(light(p.get("name")) == light(n) for n in _names(g))
            and _qty_eq(p.get("qty"), g.get("qty"))
            and same_money(p.get("unit_price"), g.get("unit_price")))


def _item_key_norm(p, g):
    return (any(norm(p.get("name")) == norm(n) for n in _names(g))
            and _qty_eq(p.get("qty"), g.get("qty"))
            and same_money(p.get("unit_price"), g.get("unit_price")))


def _name_key_norm(p, g):
    return any(norm(p.get("name")) == norm(n) for n in _names(g))


def _qty_eq(a, b):
    try:
        return abs(float(a) - float(b)) < 1e-6
    except (TypeError, ValueError):
        return False


def score_items(pred_items, gold_items):
    """Row-level P/R/F1 for exact and normalised item rows, plus sub-field rates."""
    pred_items = pred_items or []
    n_gold, n_pred = len(gold_items), len(pred_items)
    res = {"gold_rows": n_gold, "pred_rows": n_pred}

    ex = _match_items(pred_items, gold_items, _item_key_exact)
    nm = _match_items(pred_items, gold_items, _item_key_norm)
    for tag, pairs in (("exact", ex), ("norm", nm)):
        tp = len(pairs)
        prec = tp / n_pred if n_pred else 0.0
        rec = tp / n_gold if n_gold else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
        res[tag] = {"precision": prec, "recall": rec, "f1": f1, "tp": tp}
    # sub-fields among rows whose name matched
    name_pairs = _match_items(pred_items, gold_items, _name_key_norm)
    res["name_matched"] = len(name_pairs)
    res["qty_ok"] = sum(1 for gi, pi in name_pairs if _qty_eq(pred_items[pi].get("qty"), gold_items[gi].get("qty")))
    res["price_ok"] = sum(1 for gi, pi in name_pairs
                          if same_money(pred_items[pi].get("unit_price"), gold_items[gi].get("unit_price")))
    return res


def score_record(pred, gold):
    out = {}
    for f in ("merchant", "date", "total", "vat"):
        out[f] = score_scalar(pred.get(f), gold.get(f), f)
    out["items"] = score_items(pred.get("items"), gold.get("items") or [])
    return out
