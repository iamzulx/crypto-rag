import re
import time

import requests

TOKEN_RE = re.compile(r"[a-z0-9]+")

HTTP_HEADERS = {"User-Agent": "Mozilla/5.0 (crypto-rag)"}
HTTP_TIMEOUT = 10

# Session global: connection pooling + keep-alive supaya request berikutnya
# tidak bayar handshake TCP/TLS penuh (request pertama selalu lebih lambat).
_SESSION = requests.Session()
_SESSION.headers.update(HTTP_HEADERS)
_SESSION.mount("https://", requests.adapters.HTTPAdapter(
    pool_connections=8, pool_maxsize=16, max_retries=0
))
_SESSION.mount("http://", requests.adapters.HTTPAdapter(
    pool_connections=8, pool_maxsize=16, max_retries=0
))


def http_get(url, params=None, retries=3, timeout=HTTP_TIMEOUT, wait=30, fast=False):
    """GET JSON dengan timeout, retry ringan, dan handling rate-limit (429).

    Memakai session global (connection pooling) agar koneksi ke host yang sama
    di-reuse — menghindari handshake ulang per panggilan.

    - fast=False (default): retry + backoff untuk job batch (fetch data).
    - fast=True: fail-fast (retries=1, tanpa backoff) untuk query realtime —
      lebih baik cepat gagal lalu pakai fallback daripada menunggu backoff lama.
    """
    if fast:
        retries = 1
        wait = 0
    last_err = None
    for i in range(retries):
        try:
            r = _SESSION.get(url, params=params, timeout=timeout)
        except requests.RequestException as e:
            last_err = e
            if not fast:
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
        if not fast:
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


def trend_text(hist):
    """Ringkasan tren market cap 30 hari dari dict history {market_caps: [[t,v],...]}."""
    if not hist:
        return ""
    mcs = [v for _, v in hist.get("market_caps", [])]
    if not mcs:
        return ""
    first, last = mcs[0], mcs[-1]
    hi, lo = max(mcs), min(mcs)
    pct = ((last - first) / first * 100) if first else 0
    return (
        f"histori market cap 30 hari terakhir: awal {fmt_big(first)}, tertinggi {fmt_big(hi)}, "
        f"terendah {fmt_big(lo)}, terakhir {fmt_big(last)}, perubahan selama 30 hari {pct:+.1f}%"
    )
