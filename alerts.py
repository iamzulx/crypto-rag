"""Alert harga sederhana: pantau kondisi dan beri tahu saat terpenuhi.

Kondisi didefinisikan sebagai (symbol, operator, target). Dipakai di watch mode
atau perintah alert. Menggunakan harga live (WebSocket bila ada, fallback REST).
"""

import re

# pola pengelompokan ribuan: 65.000 / 1.234.567 / 65,000 (integer part > 0)
_THOUSANDS_DOT = re.compile(r"^[1-9]\d{0,2}(\.\d{3})+$")
_THOUSANDS_COMMA = re.compile(r"^[1-9]\d{0,2}(,\d{3})+$")


def parse_number(raw):
    """Parse angka yang mungkin pakai pemisah ribuan/desimal beragam.

    "65.000" -> 65000 (ribuan Indonesia)   "0.136" -> 0.136 (desimal)
    "65,000" -> 65000 (ribuan Inggris)     "1,5"   -> 1.5   (desimal Indonesia)
    "1.234.567" -> 1234567                 "1.5"   -> 1.5
    """
    s = raw.strip()
    if _THOUSANDS_DOT.match(s):
        return float(s.replace(".", ""))
    if _THOUSANDS_COMMA.match(s):
        return float(s.replace(",", ""))
    # koma tunggal sebagai desimal (gaya Indonesia): "1,5"
    if "," in s and "." not in s:
        return float(s.replace(",", "."))
    # sisanya: buang koma ribuan, titik = desimal
    return float(s.replace(",", ""))


def parse_alert(text):
    """Ekstrak (operator, target) dari teks bahasa alami, atau None.

    Contoh:
      "kabari kalau BTC tembus 65000" -> (">=", 65000)
      "alert ETH di bawah 1800"       -> ("<=", 1800)
      "BTC > 70000"                   -> (">=", 70000)
    """
    up = re.search(r"tembus|capai|sentuh|di ?atas|melebihi|lebih dari|>=?|naik ke", text, re.IGNORECASE)
    down = re.search(r"di ?bawah|kurang dari|turun ke|<=?|jatuh ke", text, re.IGNORECASE)
    op = ">=" if up and not down else "<=" if down else ">="

    m = re.search(r"(\d[\d.,]*)\s*(k|rb|ribu|jt|juta|m)?\b", text, re.IGNORECASE)
    if not m:
        return None
    try:
        num = parse_number(m.group(1))
    except ValueError:
        return None
    unit = (m.group(2) or "").lower()
    if unit in ("k", "rb", "ribu"):
        num *= 1_000
    elif unit in ("jt", "juta", "m"):
        num *= 1_000_000
    return op, num


def check(price, op, target):
    return price >= target if op == ">=" else price <= target
