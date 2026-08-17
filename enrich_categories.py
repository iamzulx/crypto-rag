"""Perkaya kategori koin secara efisien.

Alih-alih fetch metadata per-koin (lambat, kena rate limit), kita ambil daftar
koin per kategori lewat /coins/markets?category=X. Satu request menandai banyak
koin sekaligus. Hasilnya di-merge ke data/meta.json sebagai {id: {categories: [...]}}.
"""

import argparse
import json
import sys
import time
from pathlib import Path

import requests

API = "https://api.coingecko.com/api/v3"
HEADERS = {"User-Agent": "Mozilla/5.0 (crypto-rag enrich)"}

# category_id CoinGecko -> label kategori yang dipakai di sistem
CATEGORIES = {
    "decentralized-finance-defi": "Decentralized Finance (DeFi)",
    "meme-token": "Meme",
    "artificial-intelligence": "Artificial Intelligence (AI)",
    "gaming": "Gaming (GameFi)",
    "stablecoins": "Stablecoins",
    "layer-1": "Layer 1 (L1)",
    "oracle": "Oracle",
    "real-world-assets-rwa": "Real World Assets (RWA)",
    "decentralized-exchange": "Decentralized Exchange (DEX)",
    "liquid-staking-tokens": "Liquid Staking",
    "lending-borrowing": "Lending/Borrowing",
    "nft": "NFT",
    "privacy-coins": "Privacy Coins",
    "exchange-based-tokens": "Exchange-based Tokens",
    "yield-farming": "Yield Farming",
    "payment-solutions": "Payment Solutions",
    "depin": "DePIN",
    "metaverse": "Metaverse",
    "solana-meme-coins": "Solana Meme",
    "gaming-blockchains": "Gaming Blockchains",
}


def get(url, params, retries=5, wait=45):
    for i in range(retries):
        try:
            r = requests.get(url, params=params, headers=HEADERS, timeout=30)
        except requests.RequestException as e:
            print(f"  network error: {e}", file=sys.stderr)
            time.sleep(5)
            continue
        if r.status_code == 200:
            return r.json()
        if r.status_code == 429:
            print(f"  rate limited, tunggu {wait}s...", file=sys.stderr)
            time.sleep(wait)
            continue
        print(f"  error {r.status_code}: {r.text[:150]}", file=sys.stderr)
        time.sleep(5)
    return []


def fetch_category(cat_id, pages=2):
    """Ambil koin dalam sebuah kategori (per_page=250, beberapa halaman)."""
    ids = []
    for page in range(1, pages + 1):
        data = get(f"{API}/coins/markets", {
            "vs_currency": "usd",
            "category": cat_id,
            "order": "market_cap_desc",
            "per_page": 250,
            "page": page,
        })
        if not data:
            break
        ids.extend(c["id"] for c in data)
        if len(data) < 250:
            break
        time.sleep(3)
    return ids


def main():
    ap = argparse.ArgumentParser(description="Perkaya kategori koin dari CoinGecko (per kategori)")
    ap.add_argument("--meta-out", default="data/meta.json")
    ap.add_argument("--pages", type=int, default=1, help="halaman per kategori (250 koin/halaman)")
    args = ap.parse_args()

    meta_path = Path(args.meta_out)
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}

    for i, (cat_id, label) in enumerate(CATEGORIES.items(), 1):
        print(f"[{i}/{len(CATEGORIES)}] {cat_id} ...", file=sys.stderr)
        ids = fetch_category(cat_id, args.pages)
        print(f"    {len(ids)} koin", file=sys.stderr)
        for cid in ids:
            entry = meta.setdefault(cid, {})
            cats = entry.setdefault("categories", [])
            if label not in cats:
                cats.append(label)
        # Simpan bertahap agar progres tak hilang bila terputus
        meta_path.write_text(json.dumps(meta, indent=1))
        if i < len(CATEGORIES):
            time.sleep(3)

    meta_path.write_text(json.dumps(meta, indent=1))
    tagged = sum(1 for v in meta.values() if v.get("categories"))
    print(f"tersimpan meta {len(meta)} koin ({tagged} berkategori) -> {meta_path}", file=sys.stderr)


if __name__ == "__main__":
    main()
