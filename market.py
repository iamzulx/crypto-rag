"""Data pasar tambahan (keyless): derivatives, sentimen, dan TVL DeFi.

- Funding rate + open interest: Binance Futures (fapi)
- Fear & Greed Index: alternative.me
- TVL protokol/chain: DefiLlama
"""

import concurrent.futures as cf

import requests

import cache

HEADERS = {"User-Agent": "Mozilla/5.0 (crypto-rag market)"}
TIMEOUT = 10

BINANCE_FAPI = "https://fapi.binance.com/fapi/v1"


def _get(url):
    r = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    return r.json()


def derivatives(base, quote="USDT"):
    """Funding rate, mark price, dan open interest dari Binance Futures."""
    sym = f"{base}{quote}".upper()
    prem, oi = {}, {}

    def _prem():
        return _get(f"{BINANCE_FAPI}/premiumIndex?symbol={sym}")

    def _oi():
        return _get(f"{BINANCE_FAPI}/openInterest?symbol={sym}")

    with cf.ThreadPoolExecutor(max_workers=2) as ex:
        fp, fo = ex.submit(_prem), ex.submit(_oi)
        prem = fp.result()
        oi = fo.result()

    funding = float(prem.get("lastFundingRate", 0))
    mark = float(prem.get("markPrice", 0))
    oi_contracts = float(oi.get("openInterest", 0))
    return {
        "symbol": sym,
        "funding_rate": funding,
        "funding_pct": funding * 100,
        "funding_annual_pct": funding * 3 * 365 * 100,  # 3x/hari
        "mark_price": mark,
        "open_interest": oi_contracts,
        "open_interest_usd": oi_contracts * mark,
        "next_funding_time": prem.get("nextFundingTime"),
        "time": oi.get("time"),
    }


def cached_derivatives(base, quote="USDT"):
    return cache.cached(f"deriv:{base}", 30, lambda: derivatives(base, quote))


def fear_greed(limit=1):
    data = _get(f"https://api.alternative.me/fng/?limit={limit}")["data"]
    latest = data[0]
    out = {
        "value": int(latest["value"]),
        "classification": latest["value_classification"],
        "timestamp": int(latest["timestamp"]),
    }
    if limit > 1:
        out["history"] = [
            {"value": int(d["value"]), "classification": d["value_classification"]}
            for d in data
        ]
    return out


def cached_fear_greed(limit=1):
    return cache.cached(f"fng:{limit}", 300, lambda: fear_greed(limit))


def protocol_tvl(slug):
    """TVL sebuah protokol DeFi (mis. 'aave', 'uniswap', 'lido')."""
    val = _get(f"https://api.llama.fi/tvl/{slug}")
    return float(val)


def cached_protocol_tvl(slug):
    return cache.cached(f"tvl:{slug}", 300, lambda: protocol_tvl(slug))


def chains_tvl(top=10):
    """TVL per chain, diurutkan terbesar."""
    data = _get("https://api.llama.fi/v2/chains")
    data.sort(key=lambda c: c.get("tvl") or 0, reverse=True)
    return [{"name": c["name"], "tvl": c.get("tvl") or 0} for c in data[:top]]


def global_overview():
    """Ringkasan pasar global: total mcap, dominasi BTC/ETH, perubahan 24 jam."""
    g = _get("https://api.coingecko.com/api/v3/global")["data"]
    return {
        "total_mcap_usd": g["total_market_cap"]["usd"],
        "total_volume_usd": g["total_volume"]["usd"],
        "btc_dominance": g["market_cap_percentage"].get("btc"),
        "eth_dominance": g["market_cap_percentage"].get("eth"),
        "mcap_change_24h": g.get("market_cap_change_percentage_24h_usd"),
        "active_cryptos": g.get("active_cryptocurrencies"),
        "updated_at": g.get("updated_at"),
    }


def top_movers(direction="gainers", n=5, min_volume=5_000_000):
    """Top gainer/loser 24 jam dari Binance (pair USDT dengan volume signifikan)."""
    allt = _get("https://api.binance.com/api/v3/ticker/24hr")
    rows = [
        {
            "symbol": t["symbol"][:-4],
            "change_pct": float(t["priceChangePercent"]),
            "price": float(t["lastPrice"]),
            "volume_usd": float(t["quoteVolume"]),
        }
        for t in allt
        if t["symbol"].endswith("USDT") and float(t["quoteVolume"]) >= min_volume
    ]
    rows.sort(key=lambda r: r["change_pct"], reverse=(direction == "gainers"))
    return rows[:n]


def cached_global_overview():
    return cache.cached("global", 60, global_overview)


def cached_top_movers(direction="gainers", n=5):
    return cache.cached(f"movers:{direction}:{n}", 60, lambda: top_movers(direction, n))


def cached_chains_tvl(top=10):
    return cache.cached(f"chains:{top}", 300, lambda: chains_tvl(top))

