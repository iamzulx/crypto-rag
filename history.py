"""Data harga historis (OHLC candle) dari Binance + analisis tren ringkas.

Dipakai untuk pertanyaan seperti "harga BTC seminggu terakhir", "tren ETH
sebulan", dsb. Keyless, memakai endpoint /klines.
"""

import cache
from common import http_get


def klines(base, interval="1d", limit=30, quote="USDT"):
    sym = f"{base}{quote}".upper()
    raw = http_get(f"https://api.binance.com/api/v3/klines?symbol={sym}&interval={interval}&limit={limit}", fast=True)
    if not isinstance(raw, list):
        raise ValueError(f"respons klines tak terduga untuk {sym}")
    out = []
    for c in raw:
        try:
            out.append({
                "time": int(c[0]),
                "open": float(c[1]),
                "high": float(c[2]),
                "low": float(c[3]),
                "close": float(c[4]),
                "volume": float(c[5]),
            })
        except (ValueError, TypeError, IndexError):
            continue
    return out


def cached_klines(base, interval="1d", limit=30, quote="USDT"):
    key = f"klines:{base}:{interval}:{limit}:{quote}"
    return cache.cached(key, 60, lambda: klines(base, interval, limit, quote))


def _sma(values, n):
    if len(values) < n:
        return None
    return sum(values[-n:]) / n


def analyze(candles):
    """Ringkas tren dari deret candle: perubahan, hi/lo, SMA, arah."""
    if not candles:
        return None
    closes = [c["close"] for c in candles]
    first, last = closes[0], closes[-1]
    hi = max(c["high"] for c in candles)
    lo = min(c["low"] for c in candles)
    change_pct = (last - first) / first * 100 if first else 0.0
    sma7 = _sma(closes, 7)
    sma25 = _sma(closes, 25)
    # arah sederhana dari posisi harga vs SMA
    if sma7 and sma25:
        trend = "uptrend" if sma7 > sma25 else "downtrend" if sma7 < sma25 else "sideways"
    else:
        trend = "naik" if change_pct > 1 else "turun" if change_pct < -1 else "sideways"
    return {
        "first": first,
        "last": last,
        "high": hi,
        "low": lo,
        "change_pct": change_pct,
        "sma7": sma7,
        "sma25": sma25,
        "trend": trend,
        "n": len(candles),
        "vol_total": sum(c["volume"] for c in candles),
    }
