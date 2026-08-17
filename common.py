import re
import time

import requests

TOKEN_RE = re.compile(r"[a-z0-9]+")

HTTP_HEADERS = {"User-Agent": "Mozilla/5.0 (crypto-rag)"}
HTTP_TIMEOUT = 10


def http_get(url, params=None, retries=3, timeout=HTTP_TIMEOUT, wait=30):
    """GET JSON dengan timeout, retry ringan, dan handling rate-limit (429).

    Melempar exception hanya setelah semua percobaan gagal, sehingga pemanggil
    bisa menangani per-sumber tanpa menjatuhkan seluruh jawaban.
    """
    last_err = None
    for i in range(retries):
        try:
            r = requests.get(url, params=params, headers=HTTP_HEADERS, timeout=timeout)
        except requests.RequestException as e:
            last_err = e
            time.sleep(1.5)
            continue
        if r.status_code == 200:
            return r.json()
        if r.status_code == 429:
            # rate limited: backoff singkat lalu coba lagi (kecuali percobaan terakhir)
            if i < retries - 1:
                time.sleep(min(wait, 5 * (i + 1)))
                continue
            last_err = RuntimeError(f"429 rate limited: {url}")
            break
        last_err = RuntimeError(f"HTTP {r.status_code}: {r.text[:150]}")
        time.sleep(1)
    raise last_err or RuntimeError(f"gagal GET {url}")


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
