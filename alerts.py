"""Alert harga sederhana: pantau kondisi dan beri tahu saat terpenuhi.

Kondisi didefinisikan sebagai (symbol, operator, target). Dipakai di watch mode
atau perintah alert. Menggunakan harga live (WebSocket bila ada, fallback REST).
"""

import re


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
    num = float(m.group(1).replace(".", "").replace(",", ".")) if "," in m.group(1) else float(m.group(1).replace(",", ""))
    unit = (m.group(2) or "").lower()
    if unit in ("k", "rb", "ribu"):
        num *= 1_000
    elif unit in ("jt", "juta", "m"):
        num *= 1_000_000
    return op, num


def check(price, op, target):
    return price >= target if op == ">=" else price <= target
