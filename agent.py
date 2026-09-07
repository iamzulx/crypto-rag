"""Tool-calling agent (OpenAI-compatible, StepFun sebagai backend).

Cara kerja: berikan LLM daftar tool dengan deskripsi, biarkan dia memilih tool
yang tepat (bisa lebih dari satu secara berurutan). Cocok untuk query yang:
- multi-langkah ("bandingkan funding BTC dengan TVL Aave")
- tidak cocok di satu kategori jelas
- menggabungkan konsep + data live ("kalau gas ETH murah, apa implikasinya?")

Bukan pengganti router regex (yang instan & gratis), tapi PENDAMPING:
- query jelas    -> router regex (default)
- query ambigu/kompleks -> agent
"""

import json

import requests

import market
import onchain
import realtime

# OpenAI-compatible tool schema (StepFun support function calling)
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_price",
            "description": "Harga realtime sebuah koin dari beberapa bursa (Binance, OKX, Bybit, KuCoin, Kraken, Coinbase) plus CoinGecko fallback. Return harga USD, perubahan 24j, dan volume.",
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {"type": "string", "description": "Simbol koin uppercase, mis. BTC, ETH, SOL, PEPE"}
                },
                "required": ["symbol"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_funding_oi",
            "description": "Funding rate, mark price, dan open interest dari Binance Futures (derivatif perpetual). Mendeteksi sentimen long/short dan ukuran posisi leverage.",
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {"type": "string", "description": "Simbol koin uppercase"}
                },
                "required": ["symbol"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_tvl",
            "description": "Total Value Locked (TVL) sebuah protokol DeFi (mis. Aave, Uniswap, Lido) atau per blockchain.",
            "parameters": {
                "type": "object",
                "properties": {
                    "slug": {"type": "string", "description": "Nama protokol atau 'per chain' untuk TVL blockchain"}
                },
                "required": ["slug"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_market_overview",
            "description": "Ringkasan pasar crypto global: total market cap, dominasi BTC/ETH, volume 24 jam, perubahan 24j.",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_fear_greed",
            "description": "Fear & Greed Index sentimen pasar (0-100) plus tren historis.",
            "parameters": {
                "type": "object",
                "properties": {
                    "with_history": {"type": "boolean", "description": "Tampilkan tren historis 8 periode"}
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_top_movers",
            "description": "Top gainer atau loser 24 jam dari Binance (pair USDT dengan volume signifikan).",
            "parameters": {
                "type": "object",
                "properties": {
                    "direction": {"type": "string", "enum": ["gainers", "losers"], "description": "gainers atau losers"}
                },
                "required": ["direction"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_btc_onchain",
            "description": "Fee real-time (sat/vB), mempool (tx pending), hashrate jaringan, transaksi/hari, total BTC beredar, market cap, dan difficulty/halving countdown.",
            "parameters": {
                "type": "object",
                "properties": {
                    "aspect": {
                        "type": "string",
                        "enum": ["fees", "mempool", "network", "halving", "all"],
                        "description": "Aspek yang ditampilkan (default: all)"
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_eth_gas",
            "description": "Gas fee Ethereum real-time (EIP-1559): gas price, base fee, dan priority fee dalam gwei.",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_stablecoin_supply",
            "description": "Total supply stablecoin dan per stablecoin (USDT, USDC, DAI, dll) dari DefiLlama.",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_dex_volume",
            "description": "Volume DEX 24 jam (total + perubahan) plus per DEX (Uniswap, PancakeSwap, dll).",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_solana_supply",
            "description": "Supply SOL: circulating, non-circulating, total (lamports -> SOL).",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_category_coins",
            "description": "Daftar koin teratas dalam sebuah kategori/tema (defi, meme, ai, gaming, stablecoin, layer-1, rwa, dll.) beserta simbol, market cap, dan harga. Pakai ini dulu bila pertanyaan menyebut kategori, sebelum memanggil tool lain untuk simbol tertentu.",
            "parameters": {
                "type": "object",
                "properties": {
                    "category": {"type": "string", "description": "Nama kategori, mis. defi, meme, ai, gaming, stablecoin"}
                },
                "required": ["category"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "explain_concept",
            "description": "Penjelasan konsep crypto (staking, DeFi, AMM, slippage, dsb.) dari korpus pengetahuan. Return teks penjelasan.",
            "parameters": {
                "type": "object",
                "properties": {
                    "concept": {"type": "string", "description": "Istilah/konsep yang dijelaskan"}
                },
                "required": ["concept"]
            }
        }
    },
]

SYSTEM = (
    "Kamu adalah router tool untuk asisten crypto. Tugasmu: memilih dan memanggil "
    "tool yang tepat (bisa lebih dari satu) untuk menjawab pertanyaan user. "
    "Panggil hanya tool yang relevan. Untuk pertanyaan opini/prediksi/nasihat investasi, "
    "JANGAN panggil tool apapun dan jawab langsung dengan penolakan sopan. "
    "Untuk pertanyaan konsep, gunakan explain_concept."
)


def _cfg(key, default=None):
    import os
    from pathlib import Path
    val = os.environ.get(key)
    if val:
        return val
    cfg_path = Path(__file__).parent / "config.json"
    if cfg_path.exists():
        try:
            return json.loads(cfg_path.read_text()).get(key, default)
        except Exception:
            return default
    return default


_EMB_CACHE = None


def _get_embedder():
    global _EMB_CACHE
    if _EMB_CACHE is None:
        import warnings
        warnings.filterwarnings("ignore")
        from fastembed import TextEmbedding
        _EMB_CACHE = TextEmbedding(model_name="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
                                   cache_dir="data/models", threads=4)
        list(_EMB_CACHE.embed(["warmup"]))
    return _EMB_CACHE


def _exec(name, args):
    """Jalankan tool dan return (data, error_string)."""
    try:
        if name == "get_price":
            sym = (args.get("symbol") or "").upper()
            res = realtime.cached_fetch_all(sym, None, None)
            cmp = realtime.compare(res)
            if not cmp:
                return None, f"tidak ada data harga untuk {sym}"
            return {
                "symbol": sym,
                "avg": cmp["avg"],
                "cheapest": cmp["cheapest"],
                "priciest": cmp["priciest"],
                "spread_pct": cmp["spread_pct"],
                "change_24h": cmp["prices"].get("Binance", {}).get("change_pct"),
            }, None
        if name == "get_funding_oi":
            sym = (args.get("symbol") or "").upper()
            d = market.cached_derivatives(sym)
            return {
                "symbol": sym,
                "funding_pct_per_8h": d["funding_pct"],
                "annualized_pct": d["funding_annual_pct"],
                "mark_price": d["mark_price"],
                "open_interest_usd": d["open_interest_usd"],
            }, None
        if name == "get_tvl":
            slug = args.get("slug") or ""
            if slug.lower() in ("per chain", "chain", "chains"):
                chains = market.cached_chains_tvl(10)
                return {"per_chain": chains}, None
            tvl = market.cached_protocol_tvl(slug)
            return {"slug": slug, "tvl_usd": tvl}, None
        if name == "get_market_overview":
            g = market.cached_global_overview()
            return g, None
        if name == "get_fear_greed":
            limit = 8 if args.get("with_history") else 1
            return market.cached_fear_greed(limit), None
        if name == "get_top_movers":
            d = market.cached_top_movers(args.get("direction", "gainers"), 5)
            return {"direction": args.get("direction"), "rows": d}, None
        if name == "get_btc_onchain":
            aspect = args.get("aspect", "all")
            out = {}
            if aspect in ("fees", "all"):
                out["fees"] = onchain.cached_btc_fees()
            if aspect in ("mempool", "all"):
                out["mempool"] = onchain.cached_btc_mempool()
            if aspect in ("network", "all"):
                out["network"] = onchain.cached_btc_network()
            if aspect in ("halving", "all"):
                out["halving"] = onchain.cached_btc_difficulty()
            return out, None
        if name == "get_eth_gas":
            return onchain.cached_eth_gas(), None
        if name == "get_stablecoin_supply":
            return onchain.cached_stablecoin_supply(), None
        if name == "get_dex_volume":
            return onchain.cached_dex_volume(), None
        if name == "get_category_coins":
            from pathlib import Path
            idx = json.loads(Path("data/index.json").read_text())
            cat = (args.get("category") or "").lower()
            rows = []
            for d in idx.get("docs", []):
                cats = " ".join(d.get("categories") or []).lower()
                if cat and cat not in cats:
                    continue
                m = d.get("meta") or {}
                rows.append({
                    "symbol": (m.get("symbol") or "").upper(),
                    "name": m.get("name"),
                    "market_cap": m.get("market_cap"),
                    "price": m.get("current_price"),
                    "rank": m.get("market_cap_rank"),
                })
            rows.sort(key=lambda r: r["market_cap"] or 0, reverse=True)
            return {"category": cat, "coins": rows[:10]}, None
        if name == "get_solana_supply":
            return onchain.cached_solana_supply(), None
        if name == "explain_concept":
            # ambil penjelasan dari korpus pengetahuan
            concept = args.get("concept") or ""
            try:
                import rag
                hits = rag.knowledge_search(_get_embedder(), f"apa itu {concept}", k=2)
                if hits:
                    return {"concept": concept, "explanation": hits[0][1]["text"]}, None
            except Exception:
                pass
            return {"concept": concept, "explanation": None}, None
        return None, f"tool {name} tidak dikenal"
    except Exception as e:
        return None, f"{type(e).__name__}: {str(e)[:120]}"


# Pool global untuk eksekusi tool paralel (reuse, tidak dibuat per query)
_TOOL_POOL = None
_TOOL_POOL_LOCK = __import__("threading").Lock()
_POOL_SIZE = 6


def _get_tool_pool():
    global _TOOL_POOL
    with _TOOL_POOL_LOCK:
        if _TOOL_POOL is None:
            _TOOL_POOL = __import__("concurrent.futures", fromlist=["ThreadPoolExecutor"]).ThreadPoolExecutor(
                max_workers=_POOL_SIZE, thread_name_prefix="tool")
        return _TOOL_POOL


def _exec_tools_parallel(tool_calls):
    """Eksekusi daftar tool_calls secara paralel.

    Return list dict hasil dengan urutan sama seperti input, termasuk
    pesan 'tool' siap ditempel ke messages.
    """
    prepared = []
    for tc in tool_calls:
        name = tc["function"]["name"]
        try:
            args = json.loads(tc["function"].get("arguments") or "{}")
        except Exception:
            args = {}
        prepared.append((tc, name, args))

    pool = _get_tool_pool()
    futures = {pool.submit(_exec, name, args): (tc, name, args) for tc, name, args in prepared}
    results = []
    for fut, (tc, name, args) in futures.items():
        data, err = fut.result()
        content = json.dumps(data, default=str, ensure_ascii=False) if data is not None else (err or "no data")
        results.append({
            "name": name,
            "args": args,
            "data": data,
            "error": err,
            "tool_message": {
                "role": "tool",
                "tool_call_id": tc["id"],
                "name": name,
                "content": content[:800],
            },
        })
    return results


def _format_tool_results(results):
    """Render hasil tool call ringkas untuk pesan ke LLM."""
    lines = []
    for r in results:
        lines.append(f"[{r['name']}] " + json.dumps(r["data"], default=str, ensure_ascii=False)[:600])
        if r.get("error"):
            lines.append(f"[{r['name']}] ERROR: {r['error']}")
    return "\n".join(lines)


def available():
    return bool(_cfg("OPENAI_API_KEY") or _cfg("OPENAI_BASE_URL"))


def run(question, max_rounds=3, max_total_calls=12, model=None):
    """Jalankan tool-calling agent. Return (text, latency_seconds, n_calls)."""
    import time
    base = _cfg("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    key = _cfg("OPENAI_API_KEY", "sk-no-key")
    model = model or _cfg("OPENAI_MODEL", "gpt-4o-mini")

    t0 = time.time()
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": question},
    ]
    tool_results_all = []
    for rnd in range(max_rounds):
        r = requests.post(
            f"{base}/chat/completions",
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json={
                "model": model,
                "messages": messages,
                "tools": TOOLS,
                "tool_choice": "auto",
                "temperature": 0.0,
            },
            timeout=30,
        )
        r.raise_for_status()
        msg = r.json()["choices"][0]["message"]
        tool_calls = msg.get("tool_calls") or []
        # Round terakhir atau sudah melewati batas: paksa jawaban akhir tanpa tool
        if not tool_calls or rnd == max_rounds - 1 or len(tool_results_all) >= max_total_calls:
            if not tool_calls:
                return msg.get("content", "").strip(), time.time() - t0, len(tool_results_all)
            # minta LLM menyusun jawaban dari hasil tool yang sudah ada
            messages.append(msg)
            remaining = tool_calls[:max(0, max_total_calls - len(tool_results_all))]
            par = _exec_tools_parallel(remaining)
            for res in par:
                messages.append(res["tool_message"])
                tool_results_all.append(res)
            # final answer request tanpa tools
            messages.append({"role": "user", "content": "Sekarang susun jawaban akhir yang ringkas untuk pertanyaan user dari hasil tool di atas."})
            r2 = requests.post(
                f"{base}/chat/completions",
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                json={"model": model, "messages": messages, "temperature": 0.0},
                timeout=30,
            )
            r2.raise_for_status()
            return r2.json()["choices"][0]["message"]["content"].strip(), time.time() - t0, len(tool_results_all)
        # Eksekusi tool PARALEL lalu lanjut ke round berikutnya
        messages.append(msg)
        remaining = tool_calls[:max(0, max_total_calls - len(tool_results_all))]
        par = _exec_tools_parallel(remaining)
        for res in par:
            messages.append(res["tool_message"])
            tool_results_all.append(res)
    # Fallback: format hasil tool yang sudah dikumpulkan
    return "Data yang dikumpulkan:\n" + _format_tool_results(tool_results_all), time.time() - t0, len(tool_results_all)
