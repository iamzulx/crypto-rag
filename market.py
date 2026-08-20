"""Data pasar tambahan (keyless): derivatives, sentimen, dan TVL DeFi.

- Funding rate + open interest: Binance Futures (fapi)
- Fear & Greed Index: alternative.me
- TVL protokol/chain: DefiLlama
"""

import concurrent.futures as cf

import cache
from common import http_get

BINANCE_FAPI = "https://fapi.binance.com/fapi/v1"


def _get(url):
    return http_get(url, fast=True)


def _f(v, default=0.0):
    """Konversi ke float dengan aman."""
    try:
        return float(v)
    except (ValueError, TypeError):
        return default


def derivatives(base, quote="USDT"):
    """Funding rate, mark price, dan open interest dari Binance Futures."""
    sym = f"{base}{quote}".upper()

    def _prem():
        return _get(f"{BINANCE_FAPI}/premiumIndex?symbol={sym}")

    def _oi():
        return _get(f"{BINANCE_FAPI}/openInterest?symbol={sym}")

    with cf.ThreadPoolExecutor(max_workers=2) as ex:
        fp, fo = ex.submit(_prem), ex.submit(_oi)
        prem = fp.result()
        oi = fo.result()

    if not isinstance(prem, dict) or "markPrice" not in prem:
        raise ValueError(f"data derivatif tak tersedia untuk {sym}")
    funding = _f(prem.get("lastFundingRate"))
    mark = _f(prem.get("markPrice"))
    oi_contracts = _f(oi.get("openInterest")) if isinstance(oi, dict) else 0.0
    return {
        "symbol": sym,
        "funding_rate": funding,
        "funding_pct": funding * 100,
        "funding_annual_pct": funding * 3 * 365 * 100,  # 3x/hari
        "mark_price": mark,
        "open_interest": oi_contracts,
        "open_interest_usd": oi_contracts * mark,
        "next_funding_time": prem.get("nextFundingTime"),
        "time": oi.get("time") if isinstance(oi, dict) else None,
    }


def cached_derivatives(base, quote="USDT"):
    return cache.cached(f"deriv:{base}", 30, lambda: derivatives(base, quote))


def fear_greed(limit=1):
    resp = _get(f"https://api.alternative.me/fng/?limit={limit}")
    data = (resp or {}).get("data") or []
    if not data:
        raise ValueError("Fear & Greed Index kosong")
    latest = data[0]
    out = {
        "value": int(_f(latest.get("value"))),
        "classification": latest.get("value_classification", "n/a"),
        "timestamp": int(_f(latest.get("timestamp"))),
    }
    if limit > 1:
        out["history"] = [
            {"value": int(_f(d.get("value"))), "classification": d.get("value_classification", "n/a")}
            for d in data
        ]
    return out


def cached_fear_greed(limit=1):
    return cache.cached(f"fng:{limit}", 300, lambda: fear_greed(limit))


def protocol_tvl(slug):
    """TVL sebuah protokol DeFi (mis. 'aave', 'uniswap', 'lido')."""
    val = _get(f"https://api.llama.fi/tvl/{slug}")
    return _f(val)


def cached_protocol_tvl(slug):
    return cache.cached(f"tvl:{slug}", 300, lambda: protocol_tvl(slug))


def chains_tvl(top=10):
    """TVL per chain, diurutkan terbesar."""
    data = _get("https://api.llama.fi/v2/chains")
    if not isinstance(data, list):
        raise ValueError("data chains TVL tak terduga")
    data.sort(key=lambda c: c.get("tvl") or 0, reverse=True)
    return [{"name": c.get("name", "?"), "tvl": c.get("tvl") or 0} for c in data[:top]]


def global_overview():
    """Ringkasan pasar global: total mcap, dominasi BTC/ETH, perubahan 24 jam."""
    resp = _get("https://api.coingecko.com/api/v3/global")
    g = (resp or {}).get("data")
    if not isinstance(g, dict):
        raise ValueError("data global tak tersedia")
    mcap = g.get("total_market_cap") or {}
    vol = g.get("total_volume") or {}
    dom = g.get("market_cap_percentage") or {}
    return {
        "total_mcap_usd": mcap.get("usd"),
        "total_volume_usd": vol.get("usd"),
        "btc_dominance": dom.get("btc"),
        "eth_dominance": dom.get("eth"),
        "mcap_change_24h": g.get("market_cap_change_percentage_24h_usd"),
        "active_cryptos": g.get("active_cryptocurrencies"),
        "updated_at": g.get("updated_at"),
    }


def top_movers(direction="gainers", n=5, min_volume=5_000_000):
    """Top gainer/loser 24 jam dari Binance (pair USDT dengan volume signifikan)."""
    allt = _get("https://api.binance.com/api/v3/ticker/24hr")
    if not isinstance(allt, list):
        raise ValueError("data ticker 24hr tak terduga")
    rows = []
    for t in allt:
        sym = t.get("symbol", "")
        if not sym.endswith("USDT"):
            continue
        vol = _f(t.get("quoteVolume"))
        if vol < min_volume:
            continue
        rows.append({
            "symbol": sym[:-4],
            "change_pct": _f(t.get("priceChangePercent")),
            "price": _f(t.get("lastPrice")),
            "volume_usd": vol,
        })
    rows.sort(key=lambda r: r["change_pct"], reverse=(direction == "gainers"))
    return rows[:n]


def cached_global_overview():
    return cache.cached("global", 60, global_overview)


def cached_top_movers(direction="gainers", n=5):
    return cache.cached(f"movers:{direction}:{n}", 60, lambda: top_movers(direction, n))


def cached_chains_tvl(top=10):
    return cache.cached(f"chains:{top}", 300, lambda: chains_tvl(top))

