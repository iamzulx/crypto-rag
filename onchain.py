"""Data on-chain live (keyless): jaringan Bitcoin, mempool/fee, stablecoin supply, Solana.

Sumber:
- Mempool.space  : fee rate BTC, mempool (jumlah tx pending), blok berikutnya
- Blockchain.info: hashrate, transaksi per hari, total fee, market cap
- DefiLlama      : supply stablecoin per aset & total
- Solana RPC     : supply SOL
"""

import requests

import cache

MEMPOOL = "https://mempool.space/api"
BLOCKCHAIN_INFO = "https://api.blockchain.info"
STABLECOINS = "https://stablecoins.llama.fi"
SOLANA_RPC = "https://api.mainnet-beta.solana.com"

_HEADERS = {"User-Agent": "Mozilla/5.0 (crypto-rag onchain)"}


def _get(url, timeout=10):
    r = requests.get(url, headers=_HEADERS, timeout=timeout)
    r.raise_for_status()
    return r.json()


def _post(url, payload, timeout=10):
    r = requests.post(url, json=payload, headers=_HEADERS, timeout=timeout)
    r.raise_for_status()
    return r.json()


def btc_fees():
    """Fee rate BTC real-time (sat/vB): fastest, half-hour, hour, economy."""
    d = _get(f"{MEMPOOL}/v1/fees/recommended")
    return {
        "fastest": d.get("fastestFee"),
        "half_hour": d.get("halfHourFee"),
        "hour": d.get("hourFee"),
        "economy": d.get("economyFee"),
        "minimum": d.get("minimumFee"),
    }


def btc_mempool():
    """Status mempool: jumlah transaksi pending, ukuran, total fee."""
    d = _get(f"{MEMPOOL}/mempool")
    return {
        "tx_count": d.get("count"),
        "vsize": d.get("vsize"),
        "total_fee": d.get("total_fee"),
    }


def btc_network():
    """Statistik jaringan Bitcoin: hashrate, transaksi/hari, market cap, total fee."""
    stats = _get(f"{BLOCKCHAIN_INFO}/stats")
    mcap = None
    total_btc = None
    if stats.get("totalbc"):
        total_btc = stats["totalbc"] / 1e8  # totalbc dalam satoshi
    if stats.get("market_price_usd") and total_btc:
        mcap = stats["market_price_usd"] * total_btc
    return {
        "hashrate_th_s": stats.get("hash_rate"),
        "tx_per_sec": stats.get("n_tx") / 86400 if stats.get("n_tx") else None,
        "tx_daily": stats.get("n_tx"),
        "total_fees_btc": stats.get("total_fees"),
        "market_price_usd": stats.get("market_price_usd"),
        "total_btc": total_btc,
        "market_cap_usd": mcap,
    }


def _sum_dict(vals):
    """Jumlahkan semua nilai numerik dari dict {key: amount}."""
    if isinstance(vals, dict):
        return sum(v for v in vals.values() if isinstance(v, (int, float)))
    if isinstance(vals, list):
        return sum(v for v in vals if isinstance(v, (int, float)))
    return 0


def stablecoin_supply():
    """Supply stablecoin dari DefiLlama: total + per aset teratas."""
    d = _get(f"{STABLECOINS}/stablecoins?includePrices=true")
    assets = d.get("peggedAssets") or []
    rows = []
    for a in assets:
        amt = _sum_dict(a.get("circulating"))
        price = a.get("price")
        supply_usd = amt * price if (price and amt) else 0
        if not supply_usd:
            continue
        rows.append({
            "name": a.get("name"),
            "symbol": a.get("symbol"),
            "supply_usd": supply_usd,
            "peg": a.get("pegType"),
        })
    rows.sort(key=lambda r: r["supply_usd"], reverse=True)
    total = sum(r["supply_usd"] for r in rows)
    return {"total_usd": total, "assets": rows[:8]}


def solana_supply():
    """Supply SOL dari RPC publik (lamports -> SOL)."""
    d = _post(SOLANA_RPC, {"jsonrpc": "2.0", "id": 1, "method": "getSupply"})
    val = (d.get("result") or {}).get("value") or {}
    L = 1e9  # lamports per SOL
    return {
        "circulating": (val.get("circulating") or 0) / L,
        "non_circulating": (val.get("nonCirculating") or 0) / L,
        "total": (val.get("total") or 0) / L,
    }


# ---- cached ----
def cached_btc_fees():
    return cache.cached("onchain:btcfees", 15, btc_fees)


def cached_btc_mempool():
    return cache.cached("onchain:mempool", 15, btc_mempool)


def cached_btc_network():
    return cache.cached("onchain:btcnet", 300, btc_network)


def cached_stablecoin_supply():
    return cache.cached("onchain:stables", 600, stablecoin_supply)


def cached_solana_supply():
    return cache.cached("onchain:solsup", 300, solana_supply)
