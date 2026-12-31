import argparse
import json
import math
import re
import sys
import time
import warnings
from collections import defaultdict
from pathlib import Path

import faiss
from fastembed import TextEmbedding

import realtime
import market
import symbols
import stream
import history
import alerts
import portfolio
import onchain
from route_quotes import quote_answer
import llm
from common import TOKEN_RE, tokenize, fmt_usd, fmt_big, trend_text

warnings.filterwarnings("ignore", message=".*mean pooling.*")


TOPIC_WORDS = {
    "stablecoin", "defi", "nft", "gaming", "gamefi", "dex", "layer", "chain",
    "scaling", "bridging", "ai", "artificial", "memecoin", "meme", "privacy",
    "oracle", "index", "launchpad", "exchange", "infrastructure",
    "telegram", "rwa", "tokenisasi", "web3", "metaverse", "lending",
    "staking", "yield", "liquid", "wallet", "payments", "mobile", "depin",
}

TOPIC_CATEGORY = {
    "stablecoin": ["stablecoins"],
    "defi": ["decentralized finance (defi)"],
    "nft": ["nft"],
    "gaming": ["gaming (gamefi)", "gaming"],
    "gamefi": ["gaming (gamefi)", "gambling (gamblefi)"],
    "dex": ["decentralized exchange (dex)"],
    "ai": ["artificial intelligence (ai)"],
    "artificial": ["artificial intelligence (ai)"],
    "meme": ["meme"],
    "memecoin": ["meme"],
    "oracle": ["oracle"],
    "rwa": ["real world assets (rwa)", "tokenized assets (rwa)"],
    "web3": ["web3"],
    "metaverse": ["metaverse"],
    "lending": ["lending/borrowing"],
    "staking": ["liquid staking", "liquid staking tokens"],
    "yield": ["yield farming", "yield aggregator"],
    "wallet": ["wallets"],
    "payments": ["payment solutions"],
    "depin": ["depin"],
    "privacy": ["privacy coins"],
    "layer": ["layer 1 (l1)", "layer 2 (l2)"],
    "infrastructure": ["infrastructure"],
    "exchange": ["exchange-based tokens", "centralized exchange (cex) token"],
}


def ranking_intent(q):
    return re.search(r"terbesar|tertinggi|terkecil|terendah|teratas|top|ranking|peringkat|urutan|paling besar|paling kecil", q, re.IGNORECASE) is not None


def realtime_intent(q):
    return re.search(
        r"realtime|real-time|real time|sekarang|saat ini|terkini|live|"
        r"bandingkan harga|banding harga|beda harga|selisih|spread|arbitrase|arbitrage|"
        r"exchange|bursa|binance|okx|bybit|kucoin|kraken|coinbase",
        q, re.IGNORECASE,
    ) is not None


def deriv_intent(q):
    return re.search(r"funding|open interest|\boi\b|derivatif|derivative|futures|perpetual|perp", q, re.IGNORECASE) is not None


def history_intent(q):
    # tren/riwayat harga dengan rentang waktu -> pakai candle live Binance
    # (kecuali soal market cap, itu ditangani RAG statis)
    if re.search(r"market cap|kapitalisasi|marketcap", q, re.IGNORECASE):
        return False
    has_range = re.search(
        r"\d+\s*(hari|minggu|bulan|jam|day|week|month|hour)|"
        r"seminggu|sebulan|semingguan|sebulanan|kemarin|minggu (lalu|ini)|"
        r"bulan (lalu|ini)|24 jam|7 hari|30 hari|setahun|tahunan",
        q, re.IGNORECASE,
    )
    has_price = re.search(r"harga|price|tren|trend|pergerakan|riwayat|histori|chart|grafik|candle|ohlc", q, re.IGNORECASE)
    return bool(has_range and has_price)



def sentiment_intent(q):
    return re.search(r"fear|greed|takut|serakah|sentimen|sentiment|fng|mood pasar", q, re.IGNORECASE) is not None


def portfolio_intent(q):
    return re.search(r"portfolio|portofolio|holding|aset saya|koin saya|nilai investasi|\bp/?l\b|profit loss|untung rugi ku", q, re.IGNORECASE) is not None


def tvl_intent(q):
    return re.search(r"\btvl\b|total value locked|nilai terkunci|defillama|dana terkunci", q, re.IGNORECASE) is not None


def overview_intent(q):
    return re.search(
        r"overview|ringkasan pasar|kondisi pasar|market cap total|total market cap|"
        r"dominasi|dominance|dominan|kapitalisasi total|total kapitalisasi|"
        r"gambaran pasar|market overview|keadaan pasar",
        q, re.IGNORECASE,
    ) is not None


def movers_intent(q):
    return re.search(
        r"top gainer|top loser|gainer|loser|pump|dump|movers|"
        r"paling naik|paling turun|naik terbanyak|turun terbanyak|melonjak|anjlok",
        q, re.IGNORECASE,
    ) is not None


def onchain_intent(q):
    return re.search(
        r"mempool|fee bitcoin|fee btc|gas fee|gas ethereum|gas eth|fee ethereum|fee eth|"
        r"hashrate|hash rate|transaksi per hari|tx per hari|jaringan bitcoin|bitcoin network|"
        r"onchain|on-chain|stablecoin supply|supply stablecoin|jumlah stablecoin|"
        r"supply sol|solana supply|epoch sol|solana epoch|inflasi sol|"
        r"halving|difficulty|kesulitan (tambang|mining)|dex volume|volume dex|volume defi|"
        r"yield pool|apy pool|yield farming rate|apy terbaik|yield terbaik|"
        r"funding tertinggi|funding terendah|funding rate tertinggi|funding rate terendah|"
        r"protocol fees|pendapatan protokol|fee protokol|revenue protokol",
        q, re.IGNORECASE,
    ) is not None


def orderbook_intent(q):
    return re.search(
        r"order book|orderbook|likuiditas|liquidity|slippage|kedalaman|depth|"
        r"bid ask|beli.*juta|jual.*juta",
        q, re.IGNORECASE,
    ) is not None




def price_of_coin_intent(index, q):
    """True jika user menanyakan HARGA sebuah koin spesifik (bukan market cap/tren/ranking)."""
    if not re.search(r"\bharga\b|\bprice\b|berapa", q, re.IGNORECASE):
        return False
    if re.search(r"market cap|kapitalisasi|tren|histori|riwayat|ath|tertinggi sepanjang|"
                 r"terbesar|terkecil|peringkat|ranking|volume", q, re.IGNORECASE):
        return False
    sym, _ = pick_symbol(index, q)
    return sym is not None



def change_intent(q):
    return re.search(r"naik|turun|gain|loss|anjlok|melonjak", q, re.IGNORECASE) is not None


def price_intent(q):
    return re.search(r"mahal|murah|harga tertinggi|harga terendah|priciest|cheapest", q, re.IGNORECASE) is not None


def price_docs(index, q, k):
    desc = "murah" in q.lower() or "cheapest" in q.lower() or "terendah" in q.lower()
    docs = sorted(index["docs"], key=lambda d: d["meta"].get("current_price") or 0, reverse=not desc)
    return docs[:k]


def trend_intent(q):
    return re.search(r"tren|histori|riwayat|30 hari|perkembangan|naik turun", q, re.IGNORECASE) is not None


def total_intent(q):
    return re.search(r"total|keseluruhan|semua (koin|coin|crypto)|keseluruhan pasar", q, re.IGNORECASE) is not None


COMMON_WORDS = {
    "cap", "and", "or", "the", "for", "on", "in", "at", "end", "one", "two",
    "so", "to", "be", "are", "is", "of", "it", "by", "with", "this", "that",
    "yang", "apa", "dan", "atau", "mana", "di", "ke", "dari", "dengan",
    "untuk", "pada", "ini", "itu", "semua", "koin", "coin", "crypto",
    "kripto", "harga", "pasar", "market", "token", "terbesar", "terkecil",
    "tertinggi", "terendah", "paling", "berapa", "kenapa", "mengapa",
}


def pick_coins(index, q):
    qwords = set(TOKEN_RE.findall(q.lower()))
    qwords_raw = set(TOKEN_RE.findall(q))
    found = []
    for d in index["docs"]:
        m = d["meta"]
        sym = (m.get("symbol") or "").lower()
        name_words = set(TOKEN_RE.findall((m.get("name") or "").lower()))
        sym_topic = sym in TOPIC_WORDS
        sym_hit = sym.upper() in qwords_raw or (
            len(sym) >= 3 and sym not in COMMON_WORDS and not sym_topic and sym in qwords
        )
        single_common = len(name_words) == 1 and next(iter(name_words)) in (COMMON_WORDS | TOPIC_WORDS)
        name_hit = not single_common and bool(name_words) and name_words <= qwords
        if name_hit or sym_hit:
            found.append(d)
    return found


EXCHANGE_NAMES = {"binance", "okx", "bybit", "kucoin", "kraken", "coinbase"}


def pick_symbol(index, q):
    """Tentukan simbol koin (mis. BTC) yang ditanyakan untuk query realtime."""
    sym, name, _ = pick_symbol_id(index, q)
    return sym, name


def pick_symbol_id(index, q):
    """Seperti pick_symbol tapi juga kembalikan CoinGecko id (untuk fallback harga)."""
    coins = pick_coins(index, q)
    if coins:
        coins = sorted(coins, key=_cap, reverse=True)
        m = coins[0]["meta"]
        return m["symbol"].upper(), m["name"], m.get("id")
    qwords_raw = set(TOKEN_RE.findall(q))
    for d in index["docs"]:
        sym = (d["meta"].get("symbol") or "").upper()
        if sym and sym in qwords_raw and sym.lower() not in COMMON_WORDS:
            return sym, d["meta"]["name"], d["meta"].get("id")
    return None, None, None


def pick_exchanges(q):
    ql = q.lower()
    chosen = [n.capitalize() if n != "okx" else "OKX"
              for n in EXCHANGE_NAMES if n in ql]
    fixed = []
    for c in chosen:
        for real in realtime.EXCHANGES:
            if real.lower() == c.lower():
                fixed.append(real)
    return fixed or None


def realtime_answer(index, q, stream_obj=None):
    sym, name, coin_id = pick_symbol_id(index, q)
    if not sym:
        return ("Sebutkan koin yang ingin dicek harganya secara realtime, "
                "mis. 'harga BTC realtime' atau 'bandingkan harga ETH di exchange'.")
    exchanges = pick_exchanges(q)
    results = realtime.cached_fetch_all(sym, exchanges, coin_id)
    cmp = realtime.compare(results)
    if not cmp:
        errs = ""
        if isinstance(results, dict):
            errs = "; ".join(f"{n}: {d['error'][:60]}" for n, d in results.items()
                             if isinstance(d, dict) and d.get("error"))
        return f"Gagal mengambil harga realtime untuk {sym}. {errs}".strip()

    lines = [f"Harga realtime {name} ({sym}) — {cmp['count']} bursa:"]
    if stream_obj is not None:
        px = stream_obj.price(sym)
        if px:
            lines.append(
                f"  [live WS Binance] {realtime.fmt_price(px['price'])} "
                f"(umur {px['age_ms']}ms)"
            )
    ranked = sorted(
        [(n, d) for n, d in cmp["prices"].items()],
        key=lambda x: x[1]["price"],
    )
    for n, d in ranked:
        chg = d.get("change_pct")
        chg_s = f", 24j {chg:+.2f}%" if chg is not None else ""
        vol = d.get("volume")
        vol_s = f", vol {fmt_usd(vol)}" if vol else ""
        lines.append(
            f"- {n}: {realtime.fmt_price(d['price'])} {d['quote']} ({d['latency_ms']}ms){chg_s}{vol_s}"
        )
    lines.append("")
    lines.append(
        f"Termurah: {cmp['cheapest']['exchange']} {realtime.fmt_price(cmp['cheapest']['price'])} | "
        f"Termahal: {cmp['priciest']['exchange']} {realtime.fmt_price(cmp['priciest']['price'])}"
    )
    lines.append(
        f"Selisih (spread): {realtime.fmt_price(cmp['spread_abs'])} ({cmp['spread_pct']:.3f}%) | "
        f"rata-rata {realtime.fmt_price(cmp['avg'])}"
    )
    if cmp["spread_pct"] >= 0.5:
        lines.append(
            f"Peluang arbitrase: beli di {cmp['cheapest']['exchange']}, "
            f"jual di {cmp['priciest']['exchange']} (selisih {cmp['spread_pct']:.2f}%, "
            f"belum termasuk fee & biaya transfer)."
        )
    if cmp.get("errors"):
        lines.append("Tidak tersedia di: " + ", ".join(cmp["errors"].keys()))
    lines.append(f"\n(sumber: bursa live, {_now_str()})")
    return "\n".join(lines)


def _now_str():
    import datetime
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _ts_str(ms):
    import datetime
    if not ms:
        return ""
    return datetime.datetime.fromtimestamp(ms / 1000).strftime("%Y-%m-%d %H:%M:%S")


def _parse_range(q):
    """Tentukan interval & jumlah candle dari rentang waktu di pertanyaan."""
    ql = q.lower()
    m = re.search(r"(\d+)\s*(jam|hour)", ql)
    if m:
        return "1h", min(int(m.group(1)), 168), f"{m.group(1)} jam"
    m = re.search(r"(\d+)\s*(hari|day)", ql)
    if m:
        return "1d", min(int(m.group(1)), 365), f"{m.group(1)} hari"
    m = re.search(r"(\d+)\s*(minggu|week)", ql)
    if m:
        return "1d", min(int(m.group(1)) * 7, 365), f"{m.group(1)} minggu"
    m = re.search(r"(\d+)\s*(bulan|month)", ql)
    if m:
        return "1d", min(int(m.group(1)) * 30, 365), f"{m.group(1)} bulan"
    if re.search(r"24 jam|sehari|hari ini|kemarin", ql):
        return "1h", 24, "24 jam"
    if re.search(r"seminggu|semingguan|7 hari|minggu (lalu|ini)", ql):
        return "1d", 7, "seminggu"
    if re.search(r"sebulan|sebulanan|30 hari|bulan (lalu|ini)", ql):
        return "1d", 30, "sebulan"
    if re.search(r"setahun|tahunan", ql):
        return "1d", 365, "setahun"
    return "1d", 30, "30 hari"


def history_answer(index, q):
    sym, name = pick_symbol(index, q)
    if not sym:
        return "Sebutkan koin untuk data historis, mis. 'harga BTC seminggu terakhir'."
    interval, limit, label = _parse_range(q)
    try:
        candles = history.cached_klines(sym, interval, limit)
    except Exception as e:
        return f"Data historis {sym} tidak tersedia di Binance ({e})."
    a = history.analyze(candles)
    if not a:
        return f"Data historis {sym} kosong."
    arrow = "naik" if a["change_pct"] > 0 else "turun" if a["change_pct"] < 0 else "flat"
    lines = [
        f"Tren harga {name} ({sym}) — {label} terakhir ({a['n']} candle {interval}):",
        f"- Awal: {realtime.fmt_price(a['first'])} → Terakhir: {realtime.fmt_price(a['last'])} ({a['change_pct']:+.2f}%, {arrow})",
        f"- Tertinggi: {realtime.fmt_price(a['high'])} | Terendah: {realtime.fmt_price(a['low'])}",
    ]
    if a["sma7"]:
        sma_line = f"- SMA7: {realtime.fmt_price(a['sma7'])}"
        if a["sma25"]:
            sma_line += f" | SMA25: {realtime.fmt_price(a['sma25'])} → {a['trend']}"
        lines.append(sma_line)
    lines.append(f"\n(sumber: Binance klines, {_now_str()})")
    return "\n".join(lines)


def deriv_answer(index, q):
    sym, name = pick_symbol(index, q)
    if not sym:
        return "Sebutkan koin untuk data derivatif, mis. 'funding rate BTC' atau 'open interest ETH'."
    try:
        d = market.cached_derivatives(sym)
    except Exception as e:
        return f"Data derivatif {sym} tidak tersedia di Binance Futures ({e})."
    fr = d["funding_pct"]
    bias = "long bayar short (sentimen bullish)" if fr > 0 else "short bayar long (sentimen bearish)" if fr < 0 else "netral"
    lines = [
        f"Data derivatif {name} ({sym}) — Binance Futures:",
        f"- Funding rate: {fr:+.4f}% per 8 jam (≈ {d['funding_annual_pct']:+.2f}%/tahun) → {bias}",
        f"- Mark price: {realtime.fmt_price(d['mark_price'])}",
        f"- Open interest: {d['open_interest']:,.0f} {sym.replace('USDT','')} "
        f"({fmt_usd(d['open_interest_usd'])})",
        f"\n(sumber: fapi.binance.com, {_ts_str(d.get('time'))})",
    ]
    return "\n".join(lines)


def sentiment_answer(q):
    limit = 8 if re.search(r"tren|histori|riwayat|minggu|hari", q, re.IGNORECASE) else 1
    try:
        fg = market.cached_fear_greed(limit)
    except Exception as e:
        return f"Fear & Greed Index tidak tersedia ({e})."
    lines = [
        f"Fear & Greed Index: {fg['value']}/100 ({fg['classification']})",
    ]
    if fg.get("history"):
        trend = " → ".join(f"{h['value']}" for h in reversed(fg["history"]))
        lines.append(f"Tren {len(fg['history'])} periode terakhir (lama→baru): {trend}")
    lines.append(f"\n(sumber: alternative.me, {_ts_str(fg['timestamp'] * 1000)})")
    return "\n".join(lines)


def tvl_answer(index, q):
    ql = q.lower()
    if re.search(r"chain|jaringan|blockchain|jaringan mana|per chain", ql):
        try:
            chains = market.cached_chains_tvl(10)
        except Exception as e:
            return f"Data TVL chain tidak tersedia ({e})."
        lines = ["TVL per blockchain (DefiLlama, 10 teratas):"]
        for c in chains:
            lines.append(f"- {c['name']}: {fmt_usd(c['tvl'])}")
        lines.append("\n(sumber: DefiLlama)")
        return "\n".join(lines)
    slug = None
    for word in tokenize(q):
        s = symbols.defillama_slug(word)
        if s:
            slug = s
            break
    if not slug:
        coins = pick_coins(index, q)
        if coins:
            cid = coins[0]["meta"]["id"]
            slug = symbols.defillama_slug(cid) or cid
    if not slug:
        return ("Sebutkan protokol atau chain untuk TVL, mis. 'TVL Aave', "
                "'TVL Uniswap', atau 'TVL per chain'.")
    try:
        tvl = market.cached_protocol_tvl(slug)
    except Exception as e:
        return f"TVL untuk '{slug}' tidak ditemukan di DefiLlama ({e})."
    return f"TVL {slug}: {fmt_usd(tvl)} ({fmt_big(tvl)}).\n\n(sumber: DefiLlama)"


def onchain_answer(q):
    ql = q.lower()
    if re.search(r"stablecoin supply|supply stablecoin|jumlah stablecoin", ql):
        try:
            s = onchain.cached_stablecoin_supply()
        except Exception as e:
            return f"Data supply stablecoin tidak tersedia ({e})."
        lines = [
            f"Total supply stablecoin: {fmt_usd(s['total_usd'])} ({fmt_big(s['total_usd'])}).",
            "Terbesar:",
        ]
        for a in s["assets"]:
            lines.append(
                f"- {a['name']} ({a['symbol']}): {fmt_usd(a['supply_usd'])}"
            )
        lines.append("\n(sumber: DefiLlama, live)")
        return "\n".join(lines)

    if re.search(r"supply sol|solana supply", ql):
        try:
            sol = onchain.cached_solana_supply()
        except Exception as e:
            return f"Data supply SOL tidak tersedia ({e})."
        return (
            f"Supply SOL (Solana):\n"
            f"- Circulating: {sol['circulating']:,.0f} SOL\n"
            f"- Non-circulating: {sol['non_circulating']:,.0f} SOL\n"
            f"- Total: {sol['total']:,.0f} SOL\n"
            f"\n(sumber: Solana RPC, live)"
        )

    if re.search(r"epoch sol|solana epoch|inflasi sol|inflation sol|progress epoch", ql):
        try:
            e = onchain.cached_solana_epoch()
        except Exception as ex:
            return f"Data epoch Solana tidak tersedia ({ex})."
        return (
            f"Epoch Solana:\n"
            f"- Epoch #{e['epoch']} (progress {e['progress_pct']}%)\n"
            f"- Slot: {e['slot_index']:,}/{e['slots_in_epoch']:,}\n"
            f"- Inflasi tahunan: {e['inflation_annual_pct']:.2f}%\n"
            f"\n(sumber: Solana RPC, live)"
        )

    if re.search(r"gas eth|gas ethereum|fee eth|fee ethereum|ethereum gas", ql):
        try:
            g = onchain.cached_eth_gas()
        except Exception as ex:
            return f"Data gas Ethereum tidak tersedia ({ex})."
        return (
            f"Gas Ethereum (EIP-1559):\n"
            f"- Gas price: {g['gas_price_gwei']} gwei\n"
            f"- Base fee: {g['base_fee_gwei']} gwei\n"
            f"- Priority fee (tip): {g['priority_fee_gwei']} gwei\n"
            f"\n(sumber: PublicNode RPC, live)"
        )

    if re.search(r"dex volume|volume dex|volume defi", ql):
        try:
            d = onchain.cached_dex_volume()
        except Exception as ex:
            return f"Data volume DEX tidak tersedia ({ex})."
        chg1 = f"{d['change_1d']:+.1f}%" if d.get("change_1d") is not None else "n/a"
        chg7 = f"{d['change_7d']:+.1f}%" if d.get("change_7d") is not None else "n/a"
        lines = [
            f"Volume DEX 24 jam: {fmt_usd(d['total_24h'])} ({fmt_big(d['total_24h'])}), 1d {chg1}, 7d {chg7}.",
            "Terbesar:",
        ]
        for p in d["top"]:
            c = f" ({p['change_1d']:+.1f}%)" if p.get("change_1d") is not None else ""
            lines.append(f"- {p['name']}: {fmt_usd(p['volume_24h'])}{c}")
        lines.append("\n(sumber: DefiLlama, live)")
        return "\n".join(lines)

    if re.search(r"yield pool|apy pool|yield farming rate|apy terbaik|yield terbaik", ql):
        stable = bool(re.search(r"stablecoin|stable|usdt|usdc|dai", ql))
        try:
            y = onchain.cached_yield_pools(stable_only=stable)
        except Exception as ex:
            return f"Data yield pool tidak tersedia ({ex})."
        label = "stablecoin" if stable else "semua aset"
        lines = [f"Yield pools teratas ({label}, TVL >$10M):"]
        for p in y["pools"]:
            lines.append(
                f"- {p['project']} ({p['symbol']} di {p['chain']}): APY {p['apy']:.2f}%, "
                f"TVL {fmt_usd(p['tvl_usd'])}"
            )
        lines.append("\n(sumber: DefiLlama Yields, live — APY berubah cepat, DYOR)")
        return "\n".join(lines)

    if re.search(r"funding tertinggi|funding terendah|funding rate tertinggi|funding rate terendah", ql):
        try:
            if re.search(r"terendah|negatif|short pay", ql):
                rows = onchain.funding_bottom(5)
                label = "terendah/negatif (short pay long — sentimen bearish ekstrem)"
            else:
                rows = onchain.funding_top(5)
                label = "tertinggi (long pay short — sentimen bullish ekstrem)"
        except Exception as ex:
            return f"Data funding rate tidak tersedia ({ex})."
        lines = [f"Funding rate Binance Futures {label}:"]
        for r in rows:
            lines.append(
                f"- {r['symbol']}: {r['funding_pct']:+.4f}% per 8 jam "
                f"(mark {realtime.fmt_price(r['mark_price'])})"
            )
        lines.append("\n(sumber: Binance Futures, live — funding ekstrem sering mendahului koreksi)")
        return "\n".join(lines)

    if re.search(r"protocol fees|pendapatan protokol|fee protokol|revenue protokol", ql):
        try:
            f = onchain.cached_protocol_fees()
        except Exception as ex:
            return f"Data fee protokol tidak tersedia ({ex})."
        chg1 = f"{f['change_1d']:+.1f}%" if f.get("change_1d") is not None else "n/a"
        lines = [
            f"Total fee protokol 24 jam: {fmt_usd(f['total_24h'])} ({fmt_big(f['total_24h'])}), 1d {chg1}.",
            "Terbesar:",
        ]
        for p in f["top"]:
            c = f" ({p['change_1d']:+.1f}%)" if p.get("change_1d") is not None else ""
            lines.append(f"- {p['name']}: {fmt_usd(p['fees_24h'])}{c}")
        lines.append("\n(sumber: DefiLlama, live)")
        return "\n".join(lines)

    if re.search(r"halving|difficulty|difficult", ql):
        try:
            d = onchain.cached_btc_difficulty()
        except Exception as ex:
            return f"Data difficulty Bitcoin tidak tersedia ({ex})."
        import datetime
        eta = datetime.datetime.fromtimestamp(d["retarget_date"]/1000).strftime("%Y-%m-%d")
        return (
            f"Difficulty Bitcoin:\n"
            f"- Blok saat ini: #{d['current_height']:,}\n"
            f"- Penyesuaian berikutnya: sisa {d['remaining_blocks']} blok "
            f"(~{eta}), estimasi perubahan {d['difficulty_change_pct']:+.2f}%\n"
            f"- Progress: {d['progress_pct']:.1f}%\n"
            f"- Halving berikutnya: sisa {d['halving_blocks_left']:,} blok "
            f"(~{d['halving_blocks_left']/144:.0f} hari)\n"
            f"\n(sumber: Mempool.space, live)"
        )

    # BTC fee / mempool / network
    try:
        fees = onchain.cached_btc_fees()
        mem = onchain.cached_btc_mempool()
        net = onchain.cached_btc_network()
    except Exception as e:
        return f"Data on-chain Bitcoin tidak tersedia ({e})."

    lines = []
    if re.search(r"mempool|fee bitcoin|fee btc|gas fee|biaya", ql):
        lines.append(
            f"Fee Bitcoin real-time (sat/vB): fastest {fees['fastest']}, "
            f"half-hour {fees['half_hour']}, hour {fees['hour']}, economy {fees['economy']}"
        )
        if mem.get("tx_count") is not None:
            lines.append(
                f"Mempool: {mem['tx_count']:,} transaksi pending "
                f"({mem['vsize']/1e6:.1f} MB)"
            )
        lines.append("(sumber: Mempool.space, live)")
    elif re.search(r"hashrate|hash rate|difficulty|kesulitan|jaringan", ql):
        lines.append(
            f"Jaringan Bitcoin:\n"
            f"- Hashrate: {net['hashrate_th_s']/1e9:.0f} EH/s\n"
            f"- Transaksi 24 jam: {net['tx_daily']:,} (~{net['tx_per_sec']:.1f}/detik)\n"
            f"- Total BTC beredar: {net['total_btc']/1e6:.2f} juta BTC\n"
            f"- Market cap: {fmt_usd(net['market_cap_usd'])}\n"
            f"\n(sumber: Blockchain.info, live)"
        )
    else:
        lines.append(
            f"On-chain Bitcoin:\n"
            f"- Hashrate: {net['hashrate_th_s']/1e9:.0f} EH/s\n"
            f"- Transaksi 24 jam: {net['tx_daily']:,}\n"
            f"- Fee real-time: fastest {fees['fastest']} sat/vB, economy {fees['economy']} sat/vB\n"
            f"- Mempool: {mem['tx_count']:,} transaksi pending\n"
            f"\n(sumber: Blockchain.info + Mempool.space, live)"
        )
    return "\n".join(lines)


def overview_answer():
    try:
        g = market.cached_global_overview()
    except Exception as e:
        return f"Ringkasan pasar global tidak tersedia ({e})."
    try:
        fg = market.cached_fear_greed(1)
        fg_s = f"{fg['value']}/100 ({fg['classification']})"
    except Exception:
        fg_s = "n/a"
    chg = g.get("mcap_change_24h")
    chg_s = f"{chg:+.2f}%" if chg is not None else "n/a"
    btc_dom = g.get("btc_dominance")
    eth_dom = g.get("eth_dominance")
    dom_s = (f"{btc_dom:.2f}%" if btc_dom is not None else "n/a") + " | ETH: " + \
            (f"{eth_dom:.2f}%" if eth_dom is not None else "n/a")
    active = g.get("active_cryptos")
    active_s = f"{active:,}" if active else "n/a"
    lines = [
        "Ringkasan pasar crypto global:",
        f"- Total market cap: {fmt_usd(g.get('total_mcap_usd'))} ({fmt_big(g.get('total_mcap_usd'))}), 24j {chg_s}",
        f"- Volume 24 jam: {fmt_usd(g.get('total_volume_usd'))}",
        f"- Dominasi BTC: {dom_s}",
        f"- Koin aktif: {active_s}",
        f"- Fear & Greed: {fg_s}",
        f"\n(sumber: CoinGecko + alternative.me, {_ts_str((g.get('updated_at') or 0) * 1000)})",
    ]
    return "\n".join(lines)


def portfolio_price(index, sym):
    """Harga USD live untuk sebuah simbol (Binance cepat, fallback CoinGecko)."""
    res = realtime.cached_fetch_all(sym, ["Binance"])
    b = res.get("Binance")
    if b and "error" not in b:
        return b["price"]
    coin_id = None
    for d in index["docs"]:
        if (d["meta"].get("symbol") or "").upper() == sym:
            coin_id = d["meta"].get("id")
            break
    res = realtime.cached_fetch_all(sym, None, coin_id)
    cmp = realtime.compare(res)
    return cmp["avg"] if cmp else None


def portfolio_answer(index, q):
    ql = q.lower()
    m = re.search(r"(tambah|add|set|catat)\s+([\d.]+)\s*([a-z]{2,10})(?:\s*(?:harga|@|at)?\s*([\d.,]+))?", ql)
    if m:
        amount = float(m.group(2))
        sym = m.group(3).upper()
        cost = float(m.group(4).replace(",", "")) if m.group(4) else None
        portfolio.add(sym, amount, cost)
        return f"Portfolio diperbarui: {amount:g} {sym}" + (f" @ {realtime.fmt_price(cost)}" if cost else "") + "."
    m = re.search(r"(hapus|remove|del)\s+([a-z]{2,10})", ql)
    if m:
        portfolio.remove(m.group(2).upper())
        return f"{m.group(2).upper()} dihapus dari portfolio."

    val = portfolio.valuate(lambda s: portfolio_price(index, s))
    if not val["rows"]:
        return ("Portfolio kosong. Tambah holding, mis. 'portfolio tambah 0.5 BTC harga 60000' "
                "atau 'portfolio tambah 1000 DOGE'.")
    lines = ["Portfolio kamu:"]
    for r in val["rows"]:
        price_s = realtime.fmt_price(r["price"]) if r["price"] else "n/a"
        value_s = fmt_usd(r["value"]) if r["value"] else "n/a"
        line = f"- {r['symbol']}: {r['amount']:g} @ {price_s} = {value_s}"
        if r["alloc_pct"] is not None:
            line += f" ({r['alloc_pct']:.1f}%)"
        if r["pl_pct"] is not None:
            line += f" | P/L {r['pl_pct']:+.2f}%"
        lines.append(line)
    lines.append(f"\nTotal nilai: {fmt_usd(val['total'])}")
    if val["total_pl"] is not None:
        lines.append(f"Total P/L: {fmt_usd(val['total_pl'])} ({val['total_pl_pct']:+.2f}%) dari modal {fmt_usd(val['total_cost'])}")
    lines.append(f"\n(harga live, {_now_str()})")
    return "\n".join(lines)


def movers_answer(q):
    ql = q.lower()
    want_loser = bool(re.search(r"loser|turun|dump|anjlok", ql))
    direction = "losers" if want_loser else "gainers"
    try:
        rows = market.cached_top_movers(direction, 7)
    except Exception as e:
        return f"Data top movers tidak tersedia ({e})."
    title = "Top loser 24 jam" if want_loser else "Top gainer 24 jam"
    lines = [f"{title} (Binance, pair USDT volume >$5jt):"]
    for r in rows:
        lines.append(
            f"- {r['symbol']}: {r['change_pct']:+.2f}%, harga {realtime.fmt_price(r['price'])}, "
            f"vol {fmt_usd(r['volume_usd'])}"
        )
    lines.append(f"\n(sumber: Binance, {_now_str()})")
    return "\n".join(lines)


def orderbook_answer(index, q):
    sym, name = pick_symbol(index, q)
    if not sym:
        return "Sebutkan koin untuk analisis order book, mis. 'likuiditas BTC' atau 'slippage beli ETH 1 juta'."
    try:
        book = realtime.cached_order_book(sym)
    except Exception as e:
        return f"Order book {sym} tidak tersedia di Binance ({e})."
    lines = [
        f"Order book {name} ({sym}) — Binance spot:",
        f"- Best bid: {realtime.fmt_price(book['best_bid'])} | best ask: {realtime.fmt_price(book['best_ask'])}",
        f"- Spread: {realtime.fmt_price(book['spread'])} ({book['spread_pct']:.4f}%)",
        f"- Likuiditas (order book): beli {fmt_usd(book['bid_liquidity_usd'])} | jual {fmt_usd(book['ask_liquidity_usd'])}",
    ]
    notional = None
    m = re.search(r"(\d[\d.,]*)\s*(juta|jt|million|m)\b", q.lower())
    if m:
        notional = float(m.group(1).replace(",", "")) * 1_000_000
    elif re.search(r"(\d[\d.,]*)\s*(ribu|k)\b", q.lower()):
        mm = re.search(r"(\d[\d.,]*)\s*(ribu|k)\b", q.lower())
        notional = float(mm.group(1).replace(",", "")) * 1_000
    if notional:
        side = "sell" if re.search(r"jual|sell", q.lower()) else "buy"
        est = realtime.estimate_slippage(book, notional, side)
        if est:
            warn = " (likuiditas order book tidak cukup!)" if est["insufficient"] else ""
            lines.append(
                f"- Estimasi market {('jual' if side=='sell' else 'beli')} {fmt_usd(notional)}: "
                f"harga rata-rata {realtime.fmt_price(est['avg_price'])}, "
                f"slippage {est['slippage_pct']:+.4f}%{warn}"
            )
    lines.append(f"\n(sumber: Binance, {_now_str()})")
    return "\n".join(lines)



def _cap(d):
    v = d["meta"].get("market_cap")
    return v if v is not None else 0


def _chg(d):
    v = d["meta"].get("price_change_percentage_24h")
    return v if v is not None else -999


def rank_docs(index, q, k):
    desc = "terkecil" in q.lower() or "terendah" in q.lower() or "paling kecil" in q.lower()
    docs = sorted(index["docs"], key=_cap, reverse=not desc)
    return docs[:k]


def change_docs(index, q, k):
    desc = "turun" in q.lower() or "loss" in q.lower() or "anjlok" in q.lower()
    docs = sorted(index["docs"], key=_chg, reverse=not desc)
    return docs[:k]


def topic_override(q):
    # Hanya untuk permintaan daftar koin per topik ("koin defi terbesar", "koin meme").
    # Query konsep ("apa itu staking", "jelaskan exchange reserve") TIDAK dikenali
    # sebagai topik koin walau mengandung kata topik.
    words = set(TOKEN_RE.findall(q.lower()))
    topic = words & TOPIC_WORDS
    if not topic:
        return False
    kl = q.lower()
    if re.search(r"apa itu|apa sih|jelaskan|cara kerja|bagaimana|pengertian|definisi|maksud|fungsi",
                 kl, re.IGNORECASE):
        if not re.search(r"\bkoin\b|\btoken\b|\bcoin\b", kl):
            return False
    return True


class BM25:
    def __init__(self, docs, k1=1.5, b=0.75):
        self.k1, self.b = k1, b
        self.corpus = [tokenize(d.get("text")) for d in docs]
        self.N = len(self.corpus)
        self.doc_len = [len(t) for t in self.corpus]
        self.avgdl = (sum(self.doc_len) / self.N) if self.N else 0.0
        df = defaultdict(int)
        self.tf = []
        for toks in self.corpus:
            counts = defaultdict(int)
            for t in toks:
                counts[t] += 1
            self.tf.append(counts)
            for t in counts:
                df[t] += 1
        self.idf = {
            t: math.log(1 + (self.N - n + 0.5) / (n + 0.5))
            for t, n in df.items()
        }

    def scores(self, query):
        qtoks = tokenize(query)
        out = [0.0] * self.N
        for t in qtoks:
            idf = self.idf.get(t)
            if idf is None:
                continue
            for i in range(self.N):
                f = self.tf[i].get(t, 0)
                if not f:
                    continue
                denom = f + self.k1 * (1 - self.b + self.b * self.doc_len[i] / self.avgdl)
                out[i] += idf * (f * (self.k1 + 1)) / denom
        return out


def _minmax(vals):
    lo, hi = min(vals), max(vals)
    if hi - lo < 1e-12:
        return [0.0 for _ in vals]
    return [(v - lo) / (hi - lo) for v in vals]


def hybrid_search(index, embedder, faiss_idx, bm25, q, k, pool=40, rrf_k=60):
    """Fusi semantic (FAISS) + keyword (BM25) via Reciprocal Rank Fusion.

    RRF menggabungkan dua ranking berdasarkan posisi (rank), bukan skor mentah,
    jadi tidak perlu menormalisasi/menyetel bobot antar metrik yang skalanya beda.
    """
    emb = list(embedder.embed([q]))[0].astype("float32")
    faiss.normalize_L2(emb.reshape(1, -1))
    n = len(index["docs"])
    sscores, sids = faiss_idx.search(emb.reshape(1, -1), min(pool, n))
    sem_ids = [int(i) for i in sids[0] if i >= 0]

    bm = bm25.scores(q)
    bm_top = sorted(range(n), key=lambda i: bm[i], reverse=True)[:pool]
    bm_top = [i for i in bm_top if bm[i] > 0]

    if not sem_ids and not bm_top:
        return []

    rrf = defaultdict(float)
    for rank, i in enumerate(sem_ids):
        rrf[i] += 1.0 / (rrf_k + rank)
    for rank, i in enumerate(bm_top):
        rrf[i] += 1.0 / (rrf_k + rank)

    qwords = set(tokenize(q))
    fused = []
    for i, base in rrf.items():
        score = base
        d = index["docs"][i]
        cats = set(tokenize(" ".join(d.get("categories") or [])))
        if cats & qwords:
            score += 1.0 / rrf_k
        fused.append((score, d))
    fused.sort(key=lambda x: x[0], reverse=True)
    return fused[:k]


def category_docs(index, q, k):
    qwords = set(tokenize(q))
    topic = qwords & TOPIC_WORDS
    if not topic:
        return []
    asc = "terkecil" in q.lower() or "terendah" in q.lower() or "paling kecil" in q.lower()
    wanted = set()
    for t in topic:
        wanted.update(TOPIC_CATEGORY.get(t, [t]))
    matched = []
    for d in index["docs"]:
        cats = [c.lower() for c in (d.get("categories") or [])]
        if any(w in cats for w in wanted):
            matched.append(d)
    if not matched:
        for d in index["docs"]:
            cat_toks = set(tokenize(" ".join(d.get("categories") or [])))
            if topic & cat_toks:
                matched.append(d)
    matched.sort(key=_cap, reverse=not asc)
    return matched[:k]


def semantic_search(index, embedder, faiss_idx, q, k):
    emb = list(embedder.embed([q]))[0].astype("float32")
    faiss.normalize_L2(emb.reshape(1, -1))
    scores, ids = faiss_idx.search(emb.reshape(1, -1), k)
    qwords = set(TOKEN_RE.findall(q.lower()))
    boosted = []
    for s, i in zip(scores[0], ids[0]):
        if i < 0 or s <= 0:
            continue
        d = index["docs"][i]
        text_words = set(TOKEN_RE.findall((d.get("text") or "").lower()))
        if text_words & qwords:
            s += 0.15
        boosted.append((float(s), d))
    boosted.sort(key=lambda x: x[0], reverse=True)
    return boosted


def rule_answer(hits, question, index, global_mc=None):
    q = question.lower()
    lines = []
    if total_intent(q) and global_mc is not None:
        lines.append(f"Total kapitalisasi pasar seluruh crypto: {fmt_usd(global_mc)} ({fmt_big(global_mc)}).")
        return "\n".join(lines)
    if topic_override(q) and hits:
        topic = ", ".join(sorted(set(tokenize(q)) & TOPIC_WORDS))
        lines.append(f"Koin terkait '{topic}' (diurutkan berdasarkan market cap):")
        for h in hits:
            m = h["meta"]
            cats = ", ".join((h.get("categories") or [])[:3])
            extra = f" [{cats}]" if cats else ""
            lines.append(
                f"- {m['name']} ({m['symbol'].upper()}): market cap {fmt_usd(m['market_cap'])}, "
                f"harga {fmt_usd(m['current_price'])}, peringkat #{m['market_cap_rank']}{extra}"
            )
        return "\n".join(lines)
    if trend_intent(q) and len(hits) == 1 and hits[0].get("history"):
        m = hits[0]["meta"]
        lines.append(f"{m['name']} ({m['symbol'].upper()}): {trend_text(hits[0]['history'])}.")
        return "\n".join(lines)
    if len(hits) == 1:
        m = hits[0]["meta"]
        ch = m.get("price_change_percentage_24h")
        chs = f"{ch:+.2f}%" if ch is not None else "n/a"
        lines.append(
            f"{m['name']} ({m['symbol'].upper()}) menempati peringkat #{m['market_cap_rank']} "
            f"dengan kapitalisasi pasar {fmt_usd(m['market_cap'])} ({fmt_big(m['market_cap'])}), "
            f"harga {fmt_usd(m['current_price'])}, volume 24 jam {fmt_usd(m['total_volume'])}, "
            f"perubahan 24 jam {chs}."
        )
        if m.get("ath") is not None:
            lines.append(f"Harga tertinggi sepanjang masa: {fmt_usd(m['ath'])}.")
        if hits[0].get("history"):
            lines.append(trend_text(hits[0]["history"]) + ".")
    elif re.search(r"(atau|dan|banding|mana)", q) and len(hits) <= 3:
        ranked = sorted(hits, key=_cap, reverse=True)
        for h in ranked:
            m = h["meta"]
            lines.append(
                f"- {m['name']} ({m['symbol'].upper()}): market cap {fmt_usd(m['market_cap'])} "
                f"({fmt_big(m['market_cap'])}), peringkat #{m['market_cap_rank']}"
            )
        a, b = ranked[0]["meta"], ranked[1]["meta"]
        lines.append(
            f"Kesimpulan: {a['name']} ({a['symbol'].upper()}) memiliki kapitalisasi pasar lebih besar "
            f"daripada {b['name']} ({b['symbol'].upper()})."
        )
    elif price_intent(q):
        if "murah" in q or "cheapest" in q:
            lines.append("Koin dengan harga termurah:")
        else:
            lines.append("Koin dengan harga termahal:")
        for h in hits:
            m = h["meta"]
            lines.append(
                f"- {m['name']} ({m['symbol'].upper()}): harga {fmt_usd(m['current_price'])}, "
                f"market cap {fmt_usd(m['market_cap'])}, peringkat #{m['market_cap_rank']}"
            )
    elif change_intent(q):
        lines.append("Koin dengan perubahan harga 24 jam " + ("terbesar turun:" if "turun" in q or "loss" in q or "anjlok" in q else "terbesar naik:"))
        for h in hits:
            m = h["meta"]
            ch = m.get("price_change_percentage_24h")
            chs = f"{ch:+.2f}%" if ch is not None else "n/a"
            lines.append(
                f"- {m['name']} ({m['symbol'].upper()}): {chs}, harga {fmt_usd(m['current_price'])}, "
                f"market cap {fmt_usd(m['market_cap'])}"
            )
    elif ranking_intent(q) and not topic_override(q):
        if "terkecil" in q or "terendah" in q or "paling kecil" in q:
            lines.append("Koin dengan kapitalisasi pasar terkecil:")
        else:
            lines.append("Koin dengan kapitalisasi pasar terbesar:")
        for h in hits:
            m = h["meta"]
            lines.append(
                f"- {m['name']} ({m['symbol'].upper()}): peringkat #{m['market_cap_rank']}, "
                f"market cap {fmt_usd(m['market_cap'])}, harga {fmt_usd(m['current_price'])}"
            )
    else:
        lines.append("Hasil dari data market cap crypto:")
        for h in hits:
            m = h["meta"]
            ch = m.get("price_change_percentage_24h")
            chs = f"{ch:+.2f}%" if ch is not None else "n/a"
            lines.append(
                f"- {m['name']} ({m['symbol'].upper()}): harga {fmt_usd(m['current_price'])}, "
                f"market cap {fmt_usd(m['market_cap'])}, perubahan 24 jam {chs}"
            )
    return "\n".join(lines)


def llm_answer(context, question):
    return llm.synthesize(context, question)


def build_context(hits, global_mc=None):
    parts = []
    if global_mc is not None:
        parts.append(f"TOTAL MARKET CAP SEMUA CRYPTO: {fmt_usd(global_mc)} ({fmt_big(global_mc)}).")
    for i, h in enumerate(hits, 1):
        m = h["meta"]
        ch = m.get("price_change_percentage_24h")
        chs = f"{ch:.2f}%" if ch is not None else "n/a"
        parts.append(
            f"[{i}] {m['name']} ({m['symbol'].upper()}) | peringkat #{m['market_cap_rank']} | "
            f"market cap {fmt_usd(m['market_cap'])} | harga {fmt_usd(m['current_price'])} | "
            f"volume 24 jam {fmt_usd(m['total_volume'])} | perubahan 24 jam {chs}"
        )
        cats = h.get("categories") or []
        if cats:
            parts.append(f"    kategori: {', '.join(cats[:6])}")
        if h.get("history"):
            parts.append(f"    {trend_text(h['history'])}")
        text = (h.get("text") or "")
        desc_lines = [ln for ln in text.split("\n") if len(ln) > 80]
        if desc_lines:
            parts.append(f"    deskripsi: {desc_lines[0][:300]}")
    return "\n".join(parts)


_EMBEDDER = None


def get_embedder(model_name=None):
    """Lazy embedder: dibuat sekali saat pertama kali dibutuhkan."""
    global _EMBEDDER
    if _EMBEDDER is None:
        import warnings
        warnings.filterwarnings("ignore", message=".*mean pooling.*")
        model = model_name or "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
        _EMBEDDER = TextEmbedding(model_name=model, cache_dir=str(Path("data/models").resolve()), threads=4)
        list(_EMBEDDER.embed(["warmup"]))  # warm agar query pertama tidak bayar warm-up
    return _EMBEDDER


def load_index(args, with_embedder=True):
    """Load index koin.

    with_embedder=False untuk jalur non-RAG (watch/realtime/live) — tidak
    memuat model embedding (hemat ~10s startup + 700MB memori).
    """
    idx_path = Path(args.index)
    if not idx_path.exists():
        print("index belum ada. Jalankan dulu: python fetch_data.py && python index.py", file=sys.stderr)
        return None, None, None, None
    payload = json.loads(idx_path.read_text())
    matrix = faiss.read_index(str(args.faiss_out))
    embedder = get_embedder(payload["model"]) if with_embedder else None
    bm25 = BM25(payload["docs"])
    # Korpus pengetahuan dibangun/di-refresh lazy oleh load_knowledge()
    return payload, matrix, embedder, bm25


def global_total():
    try:
        data = json.loads(Path("data/history.json").read_text())
        g = data.get("__global__")
        if g and g.get("market_caps"):
            return g["market_caps"][-1][1]
    except Exception:
        pass
    return None


_KNOWLEDGE = None
_KW_LEXICON = None  # (kw_index, chunk_title_words) — precomputed saat load_knowledge


def load_knowledge_lexicon(chunks):
    """Return (kw_index, chunk_title_words) — inverted index korpus.

    kw_index: word -> set(chunk_idx)   (dari seluruh teks chunk, lowercase)
    chunk_title_words: chunk_idx -> set(words di judul)
    Dibangun sekali (per korpus) lalu di-cache; knowledge_search jadi O(query).
    """
    global _KW_LEXICON
    if _KW_LEXICON is not None:
        return _KW_LEXICON
    if not chunks:
        return None, None
    kw_index = defaultdict(set)
    chunk_title_words = {}
    for i, chunk in enumerate(chunks):
        title_words = set(tokenize(chunk["title"].lower()))
        chunk_title_words[i] = title_words
        for w in set(tokenize(chunk["text"].lower())) | title_words:
            kw_index[w].add(i)
    _KW_LEXICON = (dict(kw_index), chunk_title_words)
    return _KW_LEXICON


def load_knowledge(embedder):
    """Muat korpus pengetahuan (lazy, sekali). Return (chunks, faiss_index) atau None.

    Otomatis rebuild bila ada file knowledge/*.md yang lebih baru dari index.
    """
    global _KNOWLEDGE
    if _KNOWLEDGE is not None:
        return _KNOWLEDGE
    kpath = Path("data/knowledge.json")
    fpath = Path("data/knowledge.faiss")

    # Auto-refresh: rebuild jika korpus berubah (mtime .md > index) atau belum ada
    kdir = Path("knowledge")
    need_build = not kpath.exists() or not fpath.exists()
    if not need_build and kdir.exists():
        md_files = list(kdir.glob("*.md"))
        if md_files:
            newest_md = max(f.stat().st_mtime for f in md_files)
            if newest_md > kpath.stat().st_mtime:
                print("korpus pengetahuan berubah, rebuild index...", file=sys.stderr)
                need_build = True
    if need_build and kdir.exists() and list(kdir.glob("*.md")):
        try:
            import knowledge_index
            knowledge_index.build()
        except Exception as e:
            print(f"gagal rebuild knowledge index: {e}", file=sys.stderr)

    if not kpath.exists() or not fpath.exists():
        _KNOWLEDGE = (None, None)
        return _KNOWLEDGE
    payload = json.loads(kpath.read_text())
    kidx = faiss.read_index(str(fpath))
    chunks = payload["chunks"]
    _KNOWLEDGE = (chunks, kidx)
    # Precompute lexicon di luar lock agar knowledge_search langsung O(query)
    load_knowledge_lexicon(chunks)
    return _KNOWLEDGE


def explain_intent(q):
    # Pertanyaan soal pergerakan harga live ("kenapa BTC turun") bukan konsep
    if re.search(r"(kenapa|mengapa|kok).*(harga|naik|turun|pump|dump|anjlok|melonjak)", q, re.IGNORECASE):
        return False
    return re.search(
        r"\bapa itu\b|\bapa sih\b|\bapa yang dimaksud\b|jelaskan|menjelaskan|penjelasan|"
        r"\bcara kerja\b|bagaimana cara|gimana cara|maksud(nya)?|"
        r"\bapa bedanya\b|\bbeda(nya)?\b|perbedaan|risiko|aman(kah)?|apakah aman|"
        r"\bpengertian\b|\bdefinisi\b|\barti\b|\bfungsi\b|untuk apa|adalah apa|"
        r"\bapa yang terjadi\b|sejarah|kejadian|peristiwa|ceritakan|apa saja|"
        r"\bstabil\b|naik turun|halal|legal|sah\b|boleh",
        q, re.IGNORECASE,
    ) is not None


def _has_coins(index, q):
    return bool(pick_coins(index, q))


def refuse_intent(q):
    """Pertanyaan opini/prediksi/nasihat yang TIDAK boleh dijawab dari data."""
    return re.search(
        r"(anjuran|sarankah|harus beli|boleh beli|baiknya beli|beli atau enggak|"
        r"worth|worth it|untung|gak untung|rugi gak|lebih bagus|bagus mana|"
        r"kapan (naik|turun|pump|dump|bangkit|recover)|prediksi|ramalan|"
        r"nanti (naik|turun|berap|gimana)|bakal naik|akan naik|akan turun|"
        r"target harga|future|masa depan|untuk pemula|paling bagus|bagus gak|"
        r"bagus enggak|aman gak|aman enggak|lebih aman|recommended|rekomendasi)",
        q, re.IGNORECASE,
    ) is not None


def ambiguous_intent(q):
    """Query sangat pendek/umum yang tidak menunjuk koin, topik, atau intent jelas."""
    words = TOKEN_RE.findall(q.lower())
    if len(words) <= 3:
        return True
    return re.search(r"^(berapa|gimana|bagaimana|mana|kapan|apa|kenapa)\b.*$", q, re.IGNORECASE) is not None


def multi_tool_intent(index, q):
    """Deteksi query yang butuh beberapa jenis data sekaligus (agent territory).

    Contoh: "bandingkan funding BTC dan ETH", "TVL Aave vs Uniswap",
    "ringkasan pasar dan top gainer".
    """
    intents = 0
    if re.search(r"funding|open interest", q, re.IGNORECASE):
        intents += 1
    if re.search(r"\btvl\b|total value locked", q, re.IGNORECASE):
        intents += 1
    if re.search(r"harga|price|realtime", q, re.IGNORECASE):
        intents += 1
    if re.search(r"overview|ringkasan|dominasi", q, re.IGNORECASE):
        intents += 1
    if re.search(r"gainer|loser|movers", q, re.IGNORECASE):
        intents += 1
    if re.search(r"supply|mempool|hashrate|gas|halving", q, re.IGNORECASE):
        intents += 1
    # dua koin berbeda disebut + kata banding/vs -> multi
    coins = pick_coins(index, q) if index is not None else []
    syms = {(d["meta"].get("symbol") or "").upper() for d in coins}
    if len(syms) >= 2 and re.search(r"banding|compare|vs|versus|dan|\band\b", q, re.IGNORECASE):
        intents += 1
    # kategori koin (defi/meme/ai) + data spesifik (funding/tvl/harga) -> multi
    words = set(TOKEN_RE.findall(q.lower()))
    if words & TOPIC_WORDS and re.search(r"funding|tvl|harga|price|open interest", q, re.IGNORECASE):
        intents += 1
    return intents >= 2


def knowledge_search(embedder, question, k=3, min_score=0.25):
    chunks, kidx = load_knowledge(embedder)
    if not chunks:
        return []
    emb = list(embedder.embed([question]))[0].astype("float32")
    faiss.normalize_L2(emb.reshape(1, -1))
    n = len(chunks)

    # Stopword ringan supaya keyword overlap fokus ke istilah bermakna
    stop = COMMON_WORDS | {"itu", "apa", "yang", "dan", "atau", "jelaskan", "maksud",
                           "arti", "bedanya", "beda", "cara", "kerja", "kenapa", "mengapa",
                           "adalah", "definisi", "pengertian", "fungsi", "terjadi", "pada"}
    qwords = set(tokenize(question)) - stop
    # Alias ejaan umum (salah ketik populer): kontango->contango, dll.
    SPELL_ALIAS = {
        "kontango": "contango",
        "defi": "defi",
        "portofolio": "portfolio",
        "volatilitas": "volatilitas",
    }
    for miss, correct in SPELL_ALIAS.items():
        if miss in qwords and correct not in qwords:
            qwords.discard(miss)
            qwords.add(correct)

    # ====== Inverted index (precomputed sekali di load_knowledge) ======
    # _KW_INDEX: word -> set(chunk_idx); _CHUNK_TITLE_WORDS: idx -> set(words)
    # Sebelumnya: tokenize semua chunk per query (O(korpus) CPU) — sekarang O(query).
    kw_index, chunk_title_words = load_knowledge_lexicon(chunks)
    if kw_index is None:
        kw_index, chunk_title_words = {}, {}
    word_chunks = {w: sorted(kw_index.get(w, set())) for w in qwords}
    # Istilah langka (<=2 chunk) = kandidat jawaban yang sangat spesifik
    rare = {w for w, idxs in word_chunks.items() if len(idxs) <= 2}
    rare_chunks = {idx for w in rare for idx in word_chunks[w]}

    # 1) Keyword scan via inverted index — hanya chunk yang memuat salah satu qword
    #    yang diproses (bukan seluruh korpus).
    text_hits_by = {}
    for w in qwords:
        for i in word_chunks.get(w, []):
            text_hits_by[i] = text_hits_by.get(i, 0) + 1
    kw_matches = []  # (boost, semantic_score, chunk, i)
    for i, hits_count in text_hits_by.items():
        chunk = chunks[i]
        title_words = chunk_title_words.get(i, set())
        title_hits = len(qwords & title_words)
        boost = 0.5 * title_hits + 0.05 * hits_count
        if i in rare_chunks:
            boost += 1.0
        kw_matches.append((boost, 0.0, chunk, i))

    # 2) Semantic candidates (FAISS)
    sem_pool = min(n, 30)
    scores, ids = kidx.search(emb.reshape(1, -1), sem_pool)

    # Gabungkan: semantic index -> simpan skor, lalu untuk kandidat semantic
    # juga tambahkan boost keyword bila punya.
    sem_idx = {int(i): float(s) for s, i in zip(scores[0], ids[0]) if i >= 0}
    combined = []
    covered = set()
    for boost, _, chunk, i in kw_matches:
        covered.add(i)
        combined.append((boost + sem_idx.get(i, 0.0), sem_idx.get(i, 0.0), chunk))
    for i, s in sem_idx.items():
        if i in covered:
            continue
        chunk = chunks[i]
        title_words = chunk_title_words.get(i, set())
        boost = 0.5 * len(qwords & title_words) + 0.05 * text_hits_by.get(i, 0)
        if i in rare_chunks:
            boost += 1.0
        combined.append((s + boost, s, chunk))

    if not combined:
        return []

    combined.sort(key=lambda x: x[0], reverse=True)
    out = [(max(s, min_score), c) for _, s, c in combined[:k]]
    return out


def knowledge_answer(embedder, index, question, matrix=None, bm25=None, use_llm=None, stream_out=False):
    hits = knowledge_search(embedder, question, k=3)
    if not hits:
        return None

    # Kumpulkan konteks: chunk pengetahuan + data live koin (bila relevan)
    ctx_parts = [f"[pengetahuan] {h[1]['text'].strip()}" for h in hits]
    live_line = None
    sym, name = pick_symbol(index, question)
    if sym:
        try:
            res = realtime.cached_fetch_all(sym, ["Binance"])
            b = res.get("Binance")
            if b and "error" not in b:
                live_line = (
                    f"Data live {name} ({sym}): {realtime.fmt_price(b['price'])} "
                    f"(24j {b['change_pct']:+.2f}%) — sumber Binance, {_now_str()}"
                )
                ctx_parts.append(f"[data live] {live_line}")
        except Exception:
            pass

    if use_llm is None:
        use_llm = llm.available()
    if use_llm:
        if stream_out:
            # cetak token-by-token; guard: fallback hanya bila BELUM ada output
            streamed_any = False
            try:
                for chunk in llm.synthesize_stream("\n\n".join(ctx_parts), question):
                    if chunk:
                        print(chunk, end="", flush=True)
                        streamed_any = True
                print()
                return ""
            except Exception as e:
                print(f"\nLLM stream gagal ({e}), pakai ringkasan ekstraktif.", file=sys.stderr)
                if streamed_any:
                    # output parsial sudah tercetak — jangan dobel jawaban
                    return ""
        else:
            try:
                return llm.synthesize("\n\n".join(ctx_parts), question)
            except Exception as e:
                print(f"LLM synthesis gagal ({e}), pakai ringkasan ekstraktif.", file=sys.stderr)

    # Fallback ekstraktif (tanpa LLM)
    lines = [hits[0][1]["text"].strip()]
    if len(hits) > 1:
        extras = [h[1]["title"] for h in hits[1:] if h[1]["title"] != hits[0][1]["title"]]
        if extras:
            lines.append("\nTopik terkait: " + ", ".join(extras) + ".")
    if live_line:
        lines.append("\n" + live_line)
    lines.append("\n(edukasi, bukan nasihat keuangan — DYOR)")
    return "\n".join(lines)


def route_and_answer(index, matrix, embedder, bm25, question, args, stream_obj=None):
    """Router terpadu: pilih tool/sumber terbaik untuk pertanyaan."""
    # 0a. Pertanyaan opini/prediksi/nasihat -> tolak dengan sopan (anti-opini)
    if refuse_intent(question):
        return ("Saya tidak memberikan nasihat investasi, prediksi harga, atau "
                "rekomendasi beli/jual. Saya bisa bantu dengan data pasar realtime, "
                "tren historis, dan penjelasan konsep — mis. 'harga BTC sekarang' "
                "atau 'tren ETH seminggu terakhir'.")

    quote = quote_answer(question)
    if quote is not None:
        return quote

    # 0b. Pertanyaan konsep/edukasi -> korpus pengetahuan (dengan grounding data live)
    #     Kecuali bila jelas meminta daftar koin per kategori (topic_override).
    if explain_intent(question) and not topic_override(question):
        want_llm = args.llm or (not args.rule and llm.available())
        stream_out = getattr(args, "stream", False) and want_llm
        ans = knowledge_answer(embedder, index, question, matrix, bm25,
                               use_llm=want_llm, stream_out=stream_out)
        if ans is not None:
            return ans

    # 0c. Query multi-tool (gabungan beberapa jenis data) -> agent
    if multi_tool_intent(index, question) and llm.available() and not args.rule:
        try:
            import agent
            text, dt, n = agent.run(question)
            if text:
                return text
        except Exception as e:
            print(f"agent gagal ({e}), pakai router biasa.", file=sys.stderr)

    # 1. Sumber live non-harga (dicek lebih dulu karena kata kunci spesifik)
    if portfolio_intent(question):
        return portfolio_answer(index, question)
    if overview_intent(question):
        return overview_answer()
    if movers_intent(question) and not pick_coins(index, question):
        return movers_answer(question)
    if sentiment_intent(question):
        return sentiment_answer(question)
    if tvl_intent(question):
        return tvl_answer(index, question)
    # On-chain "funding tertinggi/terendah" (daftar, bukan koin spesifik) sebelum deriv
    if re.search(r"funding (rate )?(tertinggi|terendah)", question, re.IGNORECASE):
        return onchain_answer(question)
    if deriv_intent(question):
        return deriv_answer(index, question)
    if orderbook_intent(question):
        return orderbook_answer(index, question)
    if onchain_intent(question):
        return onchain_answer(question)

    # 1b. Tren harga historis (candle) — sebelum realtime agar "harga BTC seminggu" tepat
    if history_intent(question):
        return history_answer(index, question)

    # 2. Harga realtime lintas bursa
    if args.realtime or realtime_intent(question) or price_of_coin_intent(index, question):
        return realtime_answer(index, question, stream_obj)

    # 3. RAG statis (market cap, kategori, tren, dll.)
    global_mc = global_total()
    coins = pick_coins(index, question)
    if topic_override(question):
        hits = category_docs(index, question, args.k)
        if not hits:
            hits = [d for _, d in hybrid_search(index, embedder, matrix, bm25, question, args.k)]
    elif coins:
        hits = coins
    elif total_intent(question):
        hits = []
    elif price_intent(question):
        hits = price_docs(index, question, args.k)
    elif change_intent(question):
        hits = change_docs(index, question, args.k)
    elif ranking_intent(question):
        hits = rank_docs(index, question, args.k)
    else:
        # Ambigu/kompleks -> coba tool-calling agent (bila LLM tersedia & tak --rule)
        agent_want = not args.rule and (args.agent or True) and llm.available()
        if agent_want and (args.agent or not ambiguous_intent(question)):
            try:
                import agent
                text, dt, n = agent.run(question)
                if text:
                    return text
            except Exception as e:
                print(f"agent gagal ({e}), fallback.", file=sys.stderr)
        # Ambigu: pertanyaan umum tanpa koin/topik jelas -> minta klarifikasi
        # alih-alih menebak dan menampilkan koin acak.
        if ambiguous_intent(question):
            return ("Pertanyaan kurang jelas. Coba sebutkan koin atau topik, mis. "
                    "'harga BTC sekarang', 'apa itu stablecoin', 'koin defi terbesar', "
                    "atau 'ringkasan pasar crypto'.")
        pool_k = max(args.k, 15) if args.rerank else args.k
        hits = [d for _, d in hybrid_search(index, embedder, matrix, bm25, question, pool_k)]
        if args.rerank and hits:
            try:
                import rerank as rerank_mod
                hits = rerank_mod.rerank(question, hits, top_k=args.k)
            except Exception as e:
                print(f"rerank gagal ({e}), pakai urutan RRF.", file=sys.stderr)
                hits = hits[:args.k]

    use_llm = args.llm or (not args.rule and llm.available())
    if use_llm:
        try:
            return llm_answer(build_context(hits, global_mc), question)
        except Exception as e:
            print(f"LLM gagal ({e}), pakai generator bawaan.", file=sys.stderr)
    ans = rule_answer(hits, question, index, global_mc)
    if hits and not (coins and not topic_override(question)) and not total_intent(question):
        ans += "\n" + "-" * 40 + "\nDokumen yang di-retrieve:"
        for h in hits:
            m = h["meta"]
            ans += f"\n  - {m['name']} ({m['symbol'].upper()}): market cap {fmt_usd(m['market_cap'])}"
    return ans


def watch_mode(index, tokens, interval=2):
    """Streaming harga live multi-koin di terminal sampai Ctrl+C.

    Dukungan alert: token seperti 'BTC>65000' atau 'ETH<1800' memicu notifikasi
    saat kondisi terpenuhi.
    """
    syms = []
    alert_conds = {}  # symbol -> (op, target)
    for tok in tokens:
        m = re.match(r"([A-Za-z]{2,10})\s*(>=|<=|>|<)\s*([\d.,]+)$", tok)
        if m:
            sym, name = pick_symbol(index, m.group(1))
            if sym:
                op = ">=" if m.group(2) in (">", ">=") else "<="
                alert_conds[sym] = (op, float(m.group(3).replace(",", "")))
                if sym not in [s for s, _ in syms]:
                    syms.append((sym, name))
            continue
        sym, name = pick_symbol(index, tok)
        if sym and sym not in [s for s, _ in syms]:
            syms.append((sym, name))
    if not syms:
        print("Sebutkan koin untuk dipantau, mis. '--watch BTC ETH SOL' atau '--watch BTC>65000'.")
        return
    ps = stream.PriceStream([symbols.binance_symbol(s).lower() for s, _ in syms])
    ps.start()
    if not ps.wait_ready(6):
        print("Gagal terhubung ke stream Binance.")
        ps.stop()
        return
    names = ", ".join(f"{n} ({s})" for s, n in syms)
    print(f"Memantau {names} live via Binance WebSocket. Ctrl+C untuk berhenti.")
    if alert_conds:
        conds = ", ".join(f"{s} {op} {realtime.fmt_price(t)}" for s, (op, t) in alert_conds.items())
        print(f"Alert aktif: {conds}")
    print()
    last = {}
    rest_fallback = {}
    fired = set()
    t_start = time.time()
    try:
        while True:
            cells = []
            for s, _ in syms:
                px = ps.price(s)
                cur = None
                if not px:
                    # WS belum ada tick (koin volume rendah / delisted): fallback REST setelah 3s
                    if time.time() - t_start > 3:
                        rp = rest_fallback.get(s)
                        if rp is None or time.time() - rp[1] > 5:
                            try:
                                d = realtime.binance(s)
                                rest_fallback[s] = (d["price"], time.time())
                                rp = rest_fallback[s]
                            except Exception:
                                rp = None
                        if rp:
                            cur = rp[0]
                            cells.append(f"{s}: {realtime.fmt_price(cur)} (REST)")
                    if cur is None:
                        cells.append(f"{s}: ...")
                else:
                    prev = last.get(s)
                    cur = px["price"]
                    arrow = "=" if prev is None else ("▲" if cur > prev else "▼" if cur < prev else "=")
                    last[s] = cur
                    cells.append(f"{s}: {realtime.fmt_price(cur)} {arrow}")
                # cek alert
                if cur is not None and s in alert_conds and s not in fired:
                    op, target = alert_conds[s]
                    if alerts.check(cur, op, target):
                        fired.add(s)
                        print(f"\n🔔 ALERT: {s} {op} {realtime.fmt_price(target)} tercapai! "
                              f"harga sekarang {realtime.fmt_price(cur)}")
            print("\r" + " | ".join(cells) + "    ", end="", flush=True)
            time.sleep(interval)
    except KeyboardInterrupt:
        print("\nberhenti.")
    finally:
        ps.stop()


def chat_mode(index, matrix, embedder, bm25, args):
    """Mode percakapan interaktif dengan memori koin terakhir untuk follow-up."""
    print("crypto-rag chat. Ketik pertanyaan, 'keluar' untuk berhenti.")
    if llm.available() and not args.rule:
        print("(LLM synthesis aktif)")
    last_symbol = None
    while True:
        try:
            q = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nsampai jumpa.")
            break
        if not q:
            continue
        if q.lower() in ("keluar", "exit", "quit", "q"):
            print("sampai jumpa.")
            break

        # Follow-up: bila tak ada koin di pertanyaan tapi ada koin terakhir,
        # dan pertanyaan tampak merujuk implisit ("harganya", "gimana", dst.)
        sym, _ = pick_symbol(index, q)
        effective_q = q
        if not sym and last_symbol and re.search(
            r"\b(nya|itu|tadi|tsb|dia|harganya|gimana|bagaimana|kalau|berapa)\b", q, re.IGNORECASE
        ):
            effective_q = f"{q} {last_symbol}"

        try:
            ans = route_and_answer(index, matrix, embedder, bm25, effective_q, args)
        except Exception as e:
            print(f"error: {e}")
            continue
        print(ans)

        # Perbarui memori koin terakhir
        new_sym, _ = pick_symbol(index, effective_q)
        if new_sym:
            last_symbol = new_sym


def main():
    ap = argparse.ArgumentParser(description="RAG crypto: RAG statis + data pasar realtime lintas bursa")
    ap.add_argument("question", nargs="*", help="pertanyaan, mis. 'koin apa market cap terbesar?' atau daftar koin untuk --watch")
    ap.add_argument("--index", default="data/index.json")
    ap.add_argument("--data", default="data/coins.json")
    ap.add_argument("--history", default="data/history.json")
    ap.add_argument("--faiss-out", default="data/faiss.index")
    ap.add_argument("--k", type=int, default=5, help="jumlah dokumen yang di-retrieve")
    ap.add_argument("--llm", action="store_true", help="paksa pakai generator LLM")
    ap.add_argument("--rule", action="store_true", help="paksa pakai generator rule-based")
    ap.add_argument("--realtime", action="store_true", help="paksa mode harga realtime lintas exchange")
    ap.add_argument("--rerank", action="store_true", help="pakai cross-encoder reranker (lebih presisi, lebih lambat)")
    ap.add_argument("--watch", action="store_true", help="pantau harga live streaming di terminal (bisa multi-koin: --watch BTC ETH SOL)")
    ap.add_argument("--live", action="store_true", help="tampilkan harga live WS Binance di jawaban realtime")
    ap.add_argument("--chat", action="store_true", help="mode percakapan interaktif dengan memori konteks")
    ap.add_argument("--stream", action="store_true", help="tampilkan jawaban LLM token-by-token (streaming)")
    ap.add_argument("--agent", action="store_true", help="paksa pakai tool-calling agent untuk query kompleks")
    args = ap.parse_args()

    tokens = args.question
    question = " ".join(tokens).strip()

    # Tanpa argumen -> masuk mode chat interaktif
    if not question and not args.watch:
        args.chat = True

    # Lazy embedder: --watch dan --realtime tidak butuh model embedding
    need_rag = not (args.watch or args.realtime)
    index, matrix, embedder, bm25 = load_index(args, with_embedder=need_rag)
    if index is None:
        return

    if args.chat:
        chat_mode(index, matrix, embedder, bm25, args)
        return

    if args.watch:
        if not question:
            print("sebutkan koin, mis. --watch BTC ETH")
            return
        watch_mode(index, tokens)
        return

    stream_obj = None
    if args.live:
        sym, _ = pick_symbol(index, question)
        if sym:
            stream_obj = stream.PriceStream([symbols.binance_symbol(sym).lower()])
            stream_obj.start()
            stream_obj.wait_ready(4)

    try:
        print("=" * 60)
        ans = route_and_answer(index, matrix, embedder, bm25, question, args, stream_obj)
        if ans:
            print(ans)
        print("=" * 60)
    finally:
        if stream_obj is not None:
            stream_obj.stop()


if __name__ == "__main__":
    main()