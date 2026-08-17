import argparse
import json
import sys
import time
from datetime import date, datetime
from pathlib import Path

import requests

API = "https://api.coingecko.com/api/v3"
HISTORY_DAYS = 30


def get(url, params=None, retries=5, wait=60):
    for i in range(retries):
        try:
            r = requests.get(url, params=params, timeout=30)
        except requests.RequestException as e:
            print(f"network error: {e}", file=sys.stderr)
            time.sleep(5)
            continue
        if r.status_code == 200:
            return r.json()
        if r.status_code == 429:
            print(f"rate limited, tunggu {wait}s...", file=sys.stderr)
            time.sleep(wait)
            continue
        print(f"error {r.status_code}: {r.text[:300]}", file=sys.stderr)
        time.sleep(5)
    raise RuntimeError(f"gagal fetch {url}")


def fresh(path, age_days=1):
    p = Path(path)
    if not p.exists():
        return False
    mtime = datetime.fromtimestamp(p.stat().st_mtime).date()
    return (date.today() - mtime).days < age_days


def main():
    ap = argparse.ArgumentParser(description="Ambil data market cap crypto dari CoinGecko (750+ koin + histori 30 hari)")
    ap.add_argument("--limit", type=int, default=750, help="jumlah koin (kelipatan 250)")
    ap.add_argument("--history", type=int, default=30, help="jumlah koin teratas yang diambil histori market cap-nya")
    ap.add_argument("--meta", type=int, default=100, help="jumlah koin teratas yang diambil kategori + deskripsinya")
    ap.add_argument("--days", type=int, default=HISTORY_DAYS, help="panjang histori dalam hari")
    ap.add_argument("--fresh", action="store_true", help="paksa ambil ulang walau cache masih segar")
    ap.add_argument("--out", default="data/coins.json")
    ap.add_argument("--hist-out", default="data/history.json")
    ap.add_argument("--meta-out", default="data/meta.json")
    args = ap.parse_args()

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if fresh(out) and not args.fresh:
        print(f"data coins masih segar ({out}), pakai --fresh untuk ambil ulang", file=sys.stderr)
    else:
        coins = []
        pages = max(1, (args.limit + 249) // 250)
        for page in range(1, pages + 1):
            print(f"fetch markets page {page}/{pages}...", file=sys.stderr)
            markets = get(
                f"{API}/coins/markets",
                {
                    "vs_currency": "usd",
                    "order": "market_cap_desc",
                    "per_page": 250,
                    "page": page,
                },
            )
            for m in markets:
                coins.append(
                    {
                        k: m.get(k)
                        for k in (
                            "id",
                            "symbol",
                            "name",
                            "market_cap_rank",
                            "market_cap",
                            "current_price",
                            "total_volume",
                            "high_24h",
                            "low_24h",
                            "price_change_percentage_24h",
                            "circulating_supply",
                            "total_supply",
                            "max_supply",
                            "ath",
                            "ath_change_percentage",
                            "ath_date",
                        )
                    }
                )
            if page < pages:
                time.sleep(2)
        out.write_text(json.dumps(coins, indent=1))
        print(f"tersimpan {len(coins)} koin -> {out}", file=sys.stderr)

    hist_out = Path(args.hist_out)
    hist_out.parent.mkdir(parents=True, exist_ok=True)
    if fresh(hist_out) and not args.fresh:
        print(f"data histori masih segar ({hist_out}), pakai --fresh untuk ambil ulang", file=sys.stderr)
    else:
        coins = json.loads(out.read_text())
        history = {}
        ids = [c["id"] for c in coins[: args.history]]
        for i, cid in enumerate(ids):
            print(f"fetch histori {i + 1}/{len(ids)}: {cid}", file=sys.stderr)
            d = get(f"{API}/coins/{cid}/market_chart", {"vs_currency": "usd", "days": args.days})
            history[cid] = {"market_caps": d.get("market_caps", [])}
            if i < len(ids) - 1:
                time.sleep(4)
        try:
            g = get(f"{API}/global")
            total = (g.get("data") or {}).get("total_market_cap", {}).get("usd")
            if total:
                history["__global__"] = {"market_caps": [[0, total]]}
        except Exception as e:
            print(f"global market cap gagal: {e}", file=sys.stderr)
        hist_out.write_text(json.dumps(history))
        print(f"tersimpan histori {len(history) - 1} koin -> {hist_out}", file=sys.stderr)

    meta_out = Path(args.meta_out)
    meta_out.parent.mkdir(parents=True, exist_ok=True)
    if fresh(meta_out) and not args.fresh:
        print(f"data meta masih segar ({meta_out}), pakai --fresh untuk ambil ulang", file=sys.stderr)
    else:
        coins = json.loads(out.read_text())
        meta = {}
        ids = [c["id"] for c in coins[: args.meta]]
        for i, cid in enumerate(ids):
            print(f"fetch meta {i + 1}/{len(ids)}: {cid}", file=sys.stderr)
            try:
                d = get(
                    f"{API}/coins/{cid}",
                    {
                        "localization": "false",
                        "tickers": "false",
                        "market_data": "false",
                        "community_data": "false",
                        "developer_data": "false",
                        "sparkline": "false",
                    },
                )
            except RuntimeError as e:
                print(f"meta {cid} gagal: {e}", file=sys.stderr)
                continue
            desc = ((d.get("description") or {}).get("en") or "").strip()
            cats = [c for c in (d.get("categories") or []) if c]
            meta[cid] = {
                "description": desc,
                "categories": cats,
                "homepage": ((d.get("links") or {}).get("homepage") or [""])[0],
            }
            if i < len(ids) - 1:
                time.sleep(4)
        meta_out.write_text(json.dumps(meta, indent=1))
        print(f"tersimpan meta {len(meta)} koin -> {meta_out}", file=sys.stderr)


if __name__ == "__main__":
    main()