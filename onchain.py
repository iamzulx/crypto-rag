"""Data on-chain live (keyless): jaringan Bitcoin, mempool/fee, stablecoin supply, Solana, Ethereum, DEX, yields, funding rates, protocol fees.

Sumber:
- Mempool.space  : fee rate BTC, mempool, difficulty adjustment, halving
- Blockchain.info: hashrate, transaksi per hari, market cap
- DefiLlama      : supply stablecoin, DEX volume 24h, yields (APY pools), protocol fees
- Binance Futures: funding rate semua simbol (top/bottom), OI
- Solana RPC     : supply, epoch, inflasi
- PublicNode RPC : gas fee Ethereum (EIP-1559)
"""

import requests

import cache
from common import http_get

MEMPOOL = "https://mempool.space/api"
BLOCKSTREAM = "https://blockstream.info/api"  # fallback Mempool (Esplora mirror)
BLOCKCHAIN_INFO = "https://api.blockchain.info"
STABLECOINS = "https://stablecoins.llama.fi"
DEFILLAMA = "https://api.llama.fi"
SOLANA_RPC = "https://api.mainnet-beta.solana.com"
ETH_RPC = "https://ethereum-rpc.publicnode.com"
ETH_RPC_FALLBACKS = ["https://eth.drpc.org", "https://eth-mainnet.public.blastapi.io"]

_HEADERS = {"User-Agent": "Mozilla/5.0 (crypto-rag onchain)"}


def _get(url, timeout=10):
    return http_get(url, timeout=timeout, retries=2, fast=True)


def _post(url, payload, timeout=10):
    r = requests.post(url, json=payload, headers=_HEADERS, timeout=timeout)
    r.raise_for_status()
    return r.json()


def _wei2gwei(v):
    try:
        return round(int(v, 16) / 1e9, 2)
    except (ValueError, TypeError):
        return None


def btc_fees():
    """Fee rate BTC real-time (sat/vB): fastest, half-hour, hour, economy.

    Fallback: Mempool.space -> Blockstream.info (fee-estimates Esplora).
    """
    try:
        d = _get(f"{MEMPOOL}/v1/fees/recommended")
        return {
            "fastest": d.get("fastestFee"),
            "half_hour": d.get("halfHourFee"),
            "hour": d.get("hourFee"),
            "economy": d.get("economyFee"),
            "minimum": d.get("minimumFee"),
        }
    except Exception:
        # Fallback: Blockstream fee-estimates {conf_target: sat/vB}
        d = _get(f"{BLOCKSTREAM}/fee-estimates")
        # conf 1=fastest, 5~half hour, 25~hour, 100~economy
        return {
            "fastest": round(d.get("1", 0) or 0),
            "half_hour": round(d.get("5", 0) or 0),
            "hour": round(d.get("25", 0) or 0),
            "economy": round(d.get("100", 0) or 0),
            "minimum": round(d.get("100", 0) or 0),
        }


def btc_mempool():
    """Status mempool: jumlah transaksi pending, ukuran, total fee.

    Fallback: Mempool.space -> Blockstream.info.
    """
    try:
        d = _get(f"{MEMPOOL}/mempool")
    except Exception:
        d = _get(f"{BLOCKSTREAM}/mempool")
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


def btc_difficulty():
    """Difficulty adjustment Bitcoin: progress, perubahan estimasi, sisa blok, halving.

    Fallback: Mempool.space -> Blockstream.info (hitung manual dari blok height).
    """
    HALVING_BLOCK = 1_050_000
    ADJUSTMENT_INTERVAL = 2016
    # ambil blok height (fallback juga)
    try:
        tip = _get(f"{MEMPOOL}/blocks/tip/height")
    except Exception:
        tip = _get(f"{BLOCKSTREAM}/blocks/tip/height")
    tip = int(tip)
    remain_adjust = ADJUSTMENT_INTERVAL - (tip % ADJUSTMENT_INTERVAL)
    try:
        d = _get(f"{MEMPOOL}/v1/difficulty-adjustment")
        return {
            "progress_pct": d.get("progressPercent"),
            "difficulty_change_pct": d.get("difficultyChange"),
            "remaining_blocks": d.get("remainingBlocks"),
            "retarget_date": d.get("estimatedRetargetDate"),
            "current_height": tip,
            "halving_blocks_left": HALVING_BLOCK - tip,
        }
    except Exception:
        # Hitung manual: progress = posisi dalam periode 2016 blok
        progress = round((tip % ADJUSTMENT_INTERVAL) / ADJUSTMENT_INTERVAL * 100, 1)
        return {
            "progress_pct": progress,
            "difficulty_change_pct": None,
            "remaining_blocks": remain_adjust,
            "retarget_date": None,
            "current_height": tip,
            "halving_blocks_left": HALVING_BLOCK - tip,
        }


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


def dex_volume():
    """Volume DEX 24 jam + perubahan dari DefiLlama."""
    d = _get(f"{DEFILLAMA}/overview/dexs?excludeTotalDataChart=true"
             f"&excludeTotalDataChartBreakdown=true&dataType=dailyVolume")
    protocols = sorted(
        [p for p in (d.get("protocols") or []) if p.get("total24h")],
        key=lambda p: p.get("total24h", 0), reverse=True,
    )[:8]
    return {
        "total_24h": d.get("total24h"),
        "change_1d": d.get("change_1d"),
        "change_7d": d.get("change_7d"),
        "top": [{
            "name": p.get("name"),
            "volume_24h": p.get("total24h"),
            "change_1d": p.get("change_1d"),
        } for p in protocols],
    }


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


def solana_epoch():
    """Epoch Solana: nomor, sisa slot, dan tingkat inflasi tahunan."""
    d = _post(SOLANA_RPC, {"jsonrpc": "2.0", "id": 1, "method": "getEpochInfo"})
    inf = _post(SOLANA_RPC, {"jsonrpc": "2.0", "id": 1, "method": "getInflationRate"})
    e = (d.get("result") or {})
    i = (inf.get("result") or {})
    slots = e.get("slotsInEpoch") or 1
    return {
        "epoch": e.get("epoch"),
        "slot_index": e.get("slotIndex"),
        "slots_in_epoch": e.get("slotsInEpoch"),
        "progress_pct": round(e.get("slotIndex", 0) / slots * 100, 1),
        "inflation_annual_pct": round((i.get("total") or 0) * 100, 2),
    }


def eth_gas():
    """Gas fee Ethereum (EIP-1559): gas price, base fee, priority tip.

    Fallback chain: PublicNode -> drpc -> blastapi (semua keyless).
    """
    for rpc in [ETH_RPC] + ETH_RPC_FALLBACKS:
        try:
            gp = _post(rpc, {"jsonrpc": "2.0", "id": 1, "method": "eth_gasPrice", "params": []})
            r_gp = (gp.get("result") or "")
            if not r_gp:
                continue
            fh = _post(rpc, {"jsonrpc": "2.0", "id": 1, "method": "eth_feeHistory",
                             "params": ["4", "latest", [50]]})
            r_fh = (fh.get("result") or {})
            base = (r_fh.get("baseFeePerGas") or ["0"])[-1]
            reward = (r_fh.get("reward") or [["0"]])[-1][0]
            return {
                "gas_price_gwei": _wei2gwei(r_gp),
                "base_fee_gwei": _wei2gwei(base),
                "priority_fee_gwei": _wei2gwei(reward),
            }
        except Exception:
            continue
    raise RuntimeError("semua Ethereum RPC tidak tersedia")


def _sum_dict(vals):
    """Jumlahkan semua nilai numerik dari dict {key: amount}."""
    if isinstance(vals, dict):
        return sum(v for v in vals.values() if isinstance(v, (int, float)))
    if isinstance(vals, list):
        return sum(v for v in vals if isinstance(v, (int, float)))
    return 0


# ---- cached ----
def cached_btc_fees():
    return cache.cached("onchain:btcfees", 15, btc_fees)


def cached_btc_mempool():
    return cache.cached("onchain:mempool", 15, btc_mempool)


def cached_btc_network():
    return cache.cached("onchain:btcnet", 300, btc_network)


def cached_btc_difficulty():
    return cache.cached("onchain:btcdiff", 300, btc_difficulty)


def cached_stablecoin_supply():
    return cache.cached("onchain:stables", 600, stablecoin_supply)


def cached_solana_supply():
    return cache.cached("onchain:solsup", 300, solana_supply)


def cached_solana_epoch():
    return cache.cached("onchain:solepoch", 300, solana_epoch)


def cached_eth_gas():
    return cache.cached("onchain:ethgas", 15, eth_gas)


def cached_dex_volume():
    return cache.cached("onchain:dexvol", 300, dex_volume)


# ---------- FUNDING RATE MULTI-SYMBOL (Binance Futures) ----------

BINANCE_FAPI = "https://fapi.binance.com/fapi/v1"


def funding_all():
    """Funding rate semua simbol Binance Futures + open interest (top/bottom)."""
    d = _get(f"{BINANCE_FAPI}/premiumIndex")
    rows = []
    for x in d:
        if not x.get("symbol", "").endswith("USDT"):
            continue
        try:
            rate = float(x.get("lastFundingRate", 0)) * 100
        except (ValueError, TypeError):
            continue
        rows.append({
            "symbol": x["symbol"][:-4],
            "funding_pct": rate,
            "mark_price": float(x.get("markPrice", 0)),
        })
    rows.sort(key=lambda r: r["funding_pct"], reverse=True)
    return rows


def cached_funding_all():
    return cache.cached("onchain:fundingall", 60, funding_all)


def funding_top(n=5):
    """Simbol dengan funding rate tertinggi (long pay short, sentimen bullish ekstrem)."""
    rows = cached_funding_all()
    return [r for r in rows if r["funding_pct"] > 0][:n]


def funding_bottom(n=5):
    """Simbol dengan funding rate terendah/negatif (short pay long, sentimen bearish)."""
    rows = cached_funding_all()
    return [r for r in rows if r["funding_pct"] < 0][::-1][:n]


# ---------- YIELD POOLS (DefiLlama) ----------

YIELDS = "https://yields.llama.fi"


def yield_pools(stable_only=False, top=8):
    """APY pool DeFi teratas dari DefiLlama (opsional: hanya stablecoin)."""
    d = _get(f"{YIELDS}/pools")
    pools = d.get("data") or []
    rows = []
    for p in pools:
        tvl = p.get("tvlUsd") or 0
        apy = p.get("apy") or 0
        if tvl < 10_000_000:  # filter pool kecil
            continue
        if stable_only and not p.get("stablecoin"):
            continue
        rows.append({
            "project": p.get("project"),
            "chain": p.get("chain"),
            "symbol": p.get("symbol"),
            "apy": round(apy, 2),
            "tvl_usd": tvl,
        })
    rows.sort(key=lambda r: r["tvl_usd"], reverse=True)
    return {"total_pools": len(rows), "pools": rows[:top]}


def cached_yield_pools(stable_only=False, top=8):
    key = f"onchain:yields:{int(stable_only)}:{top}"
    return cache.cached(key, 600, lambda: yield_pools(stable_only, top))


# ---------- PROTOCOL FEES (DefiLlama) ----------

def protocol_fees(top=8):
    """Pendapatan/fee protokol 24 jam dari DefiLlama."""
    d = _get(f"{DEFILLAMA}/overview/fees?excludeTotalDataChart=true"
             f"&excludeTotalDataChartBreakdown=true")
    protocols = sorted(
        [p for p in (d.get("protocols") or []) if p.get("total24h")],
        key=lambda p: p.get("total24h", 0), reverse=True,
    )[:top]
    return {
        "total_24h": d.get("total24h"),
        "change_1d": d.get("change_1d"),
        "top": [{
            "name": p.get("name"),
            "fees_24h": p.get("total24h"),
            "change_1d": p.get("change_1d"),
        } for p in protocols],
    }


def cached_protocol_fees(top=8):
    return cache.cached("onchain:protfees", 300, lambda: protocol_fees(top))
