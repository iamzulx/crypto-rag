"""Evaluasi kualitas retrieval knowledge RAG dengan golden set.

Mengukur hit@k (apakah chunk yang diharapkan masuk top-k) dan MRR
(Mean Reciprocal Rank) atas daftar pertanyaan -> chunk-yang-diharapkan.
Memanggil rag.knowledge_search langsung sehingga selalu mencerminkan
logika produksi.

Pemakaian:
    venv/bin/python eval_rag.py            # jalankan evaluasi penuh
"""

import json
import warnings

from fastembed import TextEmbedding

import rag

warnings.filterwarnings("ignore", message=".*mean pooling.*")

# Golden set: (query, [frasa judul chunk yang diharapkan muncul di top-k])
# Judul dicocokkan substring case-insensitive.
GOLDEN = [
    # dasar
    ("apa itu bitcoin", ["Bitcoin (BTC)"]),
    ("apa itu ethereum", ["Ethereum (ETH)"]),
    ("jelaskan blockchain", ["blockchain"]),
    ("apa itu market cap", ["market cap"]),
    ("apa itu volatilitas", ["volatilitas"]),
    ("berapa supply maksimum bitcoin", ["max supply"]),
    ("apa itu volume perdagangan", ["volume perdagangan"]),
    # teknologi
    ("bedanya proof of work dan proof of stake", ["Proof of Work", "Proof of Stake"]),
    ("apa itu staking", ["staking"]),
    ("apa itu layer 2", ["Layer 2"]),
    ("bagaimana cara kerja smart contract", ["smart contract"]),
    ("apa itu gas fee", ["gas fee"]),
    ("kapan halving bitcoin berikutnya", ["halving"]),
    # kategori
    ("apa itu stablecoin", ["stablecoin"]),
    ("apa itu defi", ["DeFi"]),
    ("apa itu dex", ["DEX"]),
    ("apa itu nft", ["NFT"]),
    ("apa itu memecoin", ["memecoin"]),
    ("apa itu oracle blockchain", ["oracle"]),
    ("apa itu rwa", ["Real World Assets"]),
    ("apa itu depin", ["DePIN"]),
    # trading & derivatif
    ("apa itu slippage", ["slippage"]),
    ("apa itu order book", ["order book"]),
    ("apa itu likuiditas", ["likuiditas"]),
    ("apa itu funding rate", ["funding rate"]),
    ("apa itu open interest", ["open interest"]),
    ("apa itu likuidasi", ["likuidasi"]),
    ("apa itu btc dominance", ["dominasi Bitcoin"]),
    ("apa itu ath", ["ATH"]),
    ("apa itu arbitrase", ["arbitrase"]),
    ("apa itu spread harga", ["spread"]),
    # risiko & keamanan
    ("apa itu rug pull", ["rug pull"]),
    ("apa itu pump and dump", ["pump and dump"]),
    ("apa itu fomo dan fud", ["FOMO"]),
    ("apa itu seed phrase", ["seed phrase"]),
    ("cara menyimpan crypto aman", ["cold storage", "self-custody"]),
    ("apa itu token approval berbahaya", ["approval"]),
    # protokol
    ("apa itu uniswap", ["Uniswap"]),
    ("apa itu aave", ["Aave"]),
    ("apa itu lido", ["Lido"]),
    ("apa itu impermanent loss", ["impermanent loss"]),
    ("apa itu yield farming", ["yield farming"]),
    # strategi & metrik
    ("apa itu dca", ["DCA"]),
    ("apa itu stop loss", ["stop loss"]),
    ("apa itu analisis on-chain", ["analisis on-chain"]),
    ("apa itu whale", ["whale"]),
    ("apa itu tvl", ["TVL"]),
    ("apa itu fear and greed index", ["Fear and Greed"]),
    ("apa itu rsi", ["RSI"]),
    ("apa itu macd", ["MACD"]),
    ("apa itu mvrv", ["MVRV"]),
    # jaringan
    ("apa itu solana", ["Solana"]),
    ("apa itu base chain", ["Base"]),
    ("apa itu ton blockchain", ["TON"]),
    ("apa itu evm compatible", ["EVM"]),
    # keamanan lanjutan
    ("apa itu mev", ["MEV"]),
    ("apa itu bridge hack", ["bridge"]),
    ("apa itu honeypot token", ["honeypot"]),
    # ekosistem lanjutan
    ("apa itu restaking", ["restaking"]),
    ("apa itu lst liquid staking token", ["Liquid Staking Token"]),
    ("apa itu rollup", ["rollup"]),
    ("apa itu wrapped token", ["wrapped token"]),
    ("apa itu dao governance", ["DAO", "governance"]),
    # tren baru
    ("apa itu intent solver crypto", ["intent", "solver"]),
    ("apa itu chain abstraction", ["chain abstraction"]),
    ("apa itu passkey wallet", ["passkey"]),
    ("apa itu predictive market polymarket", ["predictive market", "Polymarket"]),
    # derivatif lanjutan
    ("apa itu contango backwardation", ["contango"]),
    ("apa itu basis trade cash and carry", ["basis trade", "cash-and-carry"]),
    ("apa itu delta neutral", ["delta neutral"]),
    ("apa itu market making", ["market making"]),
    ("apa itu opsi call put", ["opsi crypto"]),
    ("apa itu liquidation heatmap", ["liquidation heatmap"]),
    # on-chain lanjutan
    ("apa itu sopr", ["SOPR"]),
    ("apa itu exchange reserve", ["exchange reserve"]),
    ("apa itu hodl waves", ["HODL waves"]),
    ("apa itu coinbase premium", ["Coinbase premium"]),
    # makro
    ("bagaimana suku bunga fed memengaruhi crypto", ["Fed", "suku bunga"]),
    ("apa itu dxy", ["DXY"]),
    ("apa itu etf flow", ["ETF flow"]),
    # psikologi
    ("apa itu revenge trading", ["revenge trading"]),
    ("apa itu risk of ruin", ["risk of ruin"]),
    # praktis
    ("bagaimana cara beli crypto", ["membeli cryptocurrency"]),
    ("bagaimana pajak crypto indonesia", ["pajak"]),
    ("cara menghindari penipuan crypto", ["penipuan", "scam"]),
    # tokenomics
    ("apa itu vesting token", ["vesting"]),
    ("apa itu token burn", ["burn"]),
]


def load():
    with open("data/knowledge.json") as f:
        payload = json.load(f)
    embedder = TextEmbedding(model_name=payload["model"], cache_dir="data/models", threads=4)
    list(embedder.embed(["warmup"]))
    chunks = payload["chunks"]
    return chunks


def find_rank(hits, expected):
    """Cari rank terbaik dari chunk yang judulnya mengandung salah satu frasa."""
    for i, (_, c) in enumerate(hits, 1):
        title = c["title"].lower()
        for exp in expected:
            if exp.lower() in title:
                return i
    return None


def main(k=3):
    print(f"Evaluasi retrieval knowledge: {len(GOLDEN)} query, hit@{k}")
    print("-" * 64)

    hits_at_k = 0
    rr_sum = 0.0
    misses = []
    for q, expected in GOLDEN:
        # Panggil rag.knowledge_search langsung — selalu identik dengan produksi
        hits = rag.knowledge_search(EMBEDDER, q, k=k)
        rank = find_rank(hits, expected)
        if rank:
            hits_at_k += 1
            rr_sum += 1 / rank
        else:
            misses.append((q, expected))

    total = len(GOLDEN)
    print(f"hit@{k}: {hits_at_k}/{total} = {hits_at_k/total*100:.1f}%")
    print(f"MRR: {rr_sum/total:.3f}")
    if misses:
        print(f"\nMISS ({len(misses)}):")
        for q, exp in misses:
            print(f"  - '{q}'  (harap: {', '.join(exp)})")


if __name__ == "__main__":
    EMBEDDER = TextEmbedding(model_name="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
                             cache_dir="data/models", threads=4)
    list(EMBEDDER.embed(["warmup"]))
    main()
