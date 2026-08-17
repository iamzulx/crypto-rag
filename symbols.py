"""Normalisasi simbol lintas sumber data.

base (mis. 'BTC') -> format spesifik tiap platform:
- Binance spot/futures : BTCUSDT
- OKX                   : BTC-USDT
- Bybit                : BTCUSDT
- KuCoin               : BTC-USDT
- Kraken               : XBTUSD (butuh remap beberapa aset)
- Coinbase             : BTC-USD
- CoinGecko id         : bitcoin
- DefiLlama slug       : (protokol) aave, uniswap, ...
"""

import json
from pathlib import Path

KRAKEN_MAP = {"BTC": "XBT", "DOGE": "XDG"}

USD_QUOTE = {"Kraken", "Coinbase"}

_ID_BY_SYMBOL = None
_NAME_BY_SYMBOL = None


def _load_index(path="data/index.json"):
    global _ID_BY_SYMBOL, _NAME_BY_SYMBOL
    if _ID_BY_SYMBOL is not None:
        return
    _ID_BY_SYMBOL, _NAME_BY_SYMBOL = {}, {}
    p = Path(path)
    if not p.exists():
        return
    payload = json.loads(p.read_text())
    for d in payload.get("docs", []):
        m = d.get("meta") or {}
        sym = (m.get("symbol") or "").upper()
        if sym and sym not in _ID_BY_SYMBOL:
            _ID_BY_SYMBOL[sym] = m.get("id")
            _NAME_BY_SYMBOL[sym] = m.get("name")


def coingecko_id(base):
    _load_index()
    return (_ID_BY_SYMBOL or {}).get(base.upper())


def coin_name(base):
    _load_index()
    return (_NAME_BY_SYMBOL or {}).get(base.upper(), base.upper())


def for_exchange(base, exchange, quote=None):
    b = base.upper()
    if exchange in ("Binance", "Bybit"):
        return f"{b}{quote or 'USDT'}"
    if exchange in ("OKX", "KuCoin"):
        return f"{b}-{quote or 'USDT'}"
    if exchange == "Kraken":
        return f"{KRAKEN_MAP.get(b, b)}{quote or 'USD'}"
    if exchange == "Coinbase":
        return f"{b}-{quote or 'USD'}"
    return f"{b}{quote or 'USDT'}"


def binance_symbol(base, quote="USDT"):
    return f"{base.upper()}{quote}"


DEFILLAMA_SLUGS = {
    "aave": "aave", "uniswap": "uniswap", "lido": "lido", "makerdao": "makerdao",
    "maker": "makerdao", "curve": "curve-dex", "compound": "compound-finance",
    "pancakeswap": "pancakeswap", "gmx": "gmx", "pendle": "pendle",
    "ethena": "ethena", "morpho": "morpho", "jupiter": "jupiter",
    "raydium": "raydium", "sky": "sky-lending", "eigenlayer": "eigenlayer",
}


def defillama_slug(word):
    return DEFILLAMA_SLUGS.get(word.lower())
