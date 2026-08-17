import re

TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text):
    return TOKEN_RE.findall((text or "").lower())


def fmt_usd(v):
    if v is None:
        return "n/a"
    if v >= 1:
        return f"${v:,.0f}"
    if v >= 0.01:
        return f"${v:,.2f}"
    if v >= 0.0001:
        return f"${v:,.4f}"
    return f"${v:.2e}"


def fmt_big(v):
    if v is None:
        return "n/a"
    for unit, div in (("triliun", 1e12), ("miliar", 1e9), ("juta", 1e6)):
        if v >= div:
            return f"{v / div:.2f} {unit} dolar"
    return f"{v:,.0f} dolar"
