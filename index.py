import argparse
import json
import warnings
from pathlib import Path

import numpy as np
import faiss
from fastembed import TextEmbedding

from common import TOKEN_RE, tokenize, fmt_usd, fmt_big

warnings.filterwarnings("ignore", message=".*mean pooling.*")

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
DIM = 384


def trend_summary(history):
    mcs = [v for _, v in history.get("market_caps", [])]
    if not mcs:
        return ""
    first, last = mcs[0], mcs[-1]
    hi, lo = max(mcs), min(mcs)
    pct = ((last - first) / first * 100) if first else 0
    return (
        f"histori market cap 30 hari terakhir: awal {fmt_big(first)}, "
        f"tertinggi {fmt_big(hi)}, terendah {fmt_big(lo)}, terakhir {fmt_big(last)}, "
        f"perubahan selama 30 hari {pct:+.1f}%"
    )


def doc_text(coin, history, meta=None):
    meta = meta or {}
    parts = []
    if coin.get("name") and coin.get("symbol"):
        parts.append(f"{coin['name']} ({coin['symbol'].upper()}) adalah cryptocurrency")
    cats = meta.get("categories") or coin.get("categories") or []
    if cats:
        parts.append("kategori: " + ", ".join(cats[:12]))
    desc = (meta.get("description") or coin.get("description") or "").strip()
    if desc:
        parts.append(desc[:1500])
    if coin.get("market_cap_rank") is not None:
        parts.append(f"peringkat pasar (rank): #{coin['market_cap_rank']}")
    if coin.get("market_cap") is not None:
        parts.append(f"kapitalisasi pasar (market cap): {fmt_usd(coin['market_cap'])} ({fmt_big(coin['market_cap'])})")
    if coin.get("current_price") is not None:
        parts.append(f"harga: {fmt_usd(coin['current_price'])}")
    if coin.get("total_volume") is not None:
        parts.append(f"volume perdagangan 24 jam: {fmt_usd(coin['total_volume'])}")
    if coin.get("price_change_percentage_24h") is not None:
        parts.append(f"perubahan harga (price change) 24 jam: {coin['price_change_percentage_24h']:+.2f}%")
    if coin.get("circulating_supply") is not None:
        parts.append(f"supply beredar: {coin['circulating_supply']:,.0f}")
    if coin.get("ath") is not None:
        parts.append(f"harga tertinggi sepanjang masa (ath): {fmt_usd(coin['ath'])}")
    if history:
        parts.append(trend_summary(history))
    return "\n".join(parts)


def main():
    ap = argparse.ArgumentParser(description="Bangun indeks embedding (fastembed + FAISS) dari coins.json")
    ap.add_argument("--data", default="data/coins.json")
    ap.add_argument("--history", default="data/history.json")
    ap.add_argument("--meta", default="data/meta.json")
    ap.add_argument("--out", default="data/index.json")
    ap.add_argument("--emb-out", default="data/embeddings.npy")
    ap.add_argument("--faiss-out", default="data/faiss.index")
    args = ap.parse_args()

    coins = json.loads(Path(args.data).read_text())
    history = json.loads(Path(args.history).read_text()) if Path(args.history).exists() else {}
    meta_all = json.loads(Path(args.meta).read_text()) if Path(args.meta).exists() else {}

    docs = []
    for c in coins:
        if c.get("market_cap") is None:
            continue
        h = history.get(c["id"])
        m = meta_all.get(c["id"])
        cats = (m or {}).get("categories") or []
        docs.append({
            "id": c["id"],
            "meta": c,
            "text": doc_text(c, h, m),
            "history": h,
            "categories": cats,
        })

    print(f"embedding {len(docs)} dokumen dengan {MODEL}...")
    embedder = TextEmbedding(model_name=MODEL, cache_dir=str(Path("data/models").resolve()), threads=4)
    vectors = list(embedder.embed([d["text"] for d in docs]))
    matrix = np.vstack([v.astype("float32") for v in vectors])
    faiss.normalize_L2(matrix)

    index = faiss.IndexFlatIP(DIM)
    index.add(matrix)
    Path(args.faiss_out).write_bytes(faiss.serialize_index(index))
    np.save(args.emb_out, matrix)

    payload = {
        "model": MODEL,
        "dim": DIM,
        "docs": [{k: d[k] for k in ("id", "meta", "text", "history", "categories")} for d in docs],
    }
    Path(args.out).write_text(json.dumps(payload))
    print(f"index {len(docs)} dokumen -> {args.out}, {args.emb_out}, {args.faiss_out}")


if __name__ == "__main__":
    main()