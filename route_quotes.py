"""Simulasi dua rute publik. Pertanyaan dan data dompet tidak dikirim."""

import http.client
import json
import re
import time
from datetime import datetime, timezone
from decimal import Decimal

_VERSION = "2025-06-18"
_SWAP = "bitpont_solQuote"
_BRIDGE = "bitpont_bridgeQuote"
_ROUTES = {
    _SWAP: {
        "inputMint": "So11111111111111111111111111111111111111112",
        "outputMint": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
    },
    _BRIDGE: {
        "sourceChain": "evm:1",
        "from": "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48",
        "destinationChain": "evm:8453",
        "to": "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913",
    },
}


def _rpc(conn, method, params, seq=None):
    msg = {"jsonrpc": "2.0", "method": method, "params": params}
    if seq is not None:
        msg["id"] = seq
    conn.request("POST", "/api/v1/mcp", json.dumps(msg), {
        "User-Agent": "crypto-rag/1.0", "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream", "MCP-Protocol-Version": _VERSION,
    })
    response = conn.getresponse()
    raw = response.read(262144)
    if seq is None and response.status == 202:
        return
    if response.status != 200 or response.getheader("Mcp-Session-Id"):
        raise ValueError
    reply = json.loads(raw)
    if reply.get("id") != seq or "error" in reply or reply["result"].get("isError"):
        raise ValueError
    return reply["result"]


def _quote(name, amount):
    conn = http.client.HTTPSConnection("www.bitpont.com", timeout=10)
    try:
        init = _rpc(conn, "initialize", {
            "protocolVersion": _VERSION, "capabilities": {},
            "clientInfo": {"name": "crypto-rag", "version": "1.0"},
        }, 1)
        if init["protocolVersion"] != _VERSION:
            raise ValueError
        _rpc(conn, "notifications/initialized", {})
        policy = _rpc(conn, "tools/call", {
            "name": "bitpont_getToolPermissions", "arguments": {"name": name},
        }, 2)["structuredContent"]
        if (policy["access"] != "read-only" or policy["publicAccess"] is not True
                or policy["walletRequired"] is not False):
            raise ValueError
        args = dict(_ROUTES[name], amount=amount, slippageBps=50)
        return _rpc(conn, "tools/call", {
            "name": "bitpont_callTool", "arguments": {"name": name, "arguments": args},
        }, 3)["structuredContent"]
    finally:
        conn.close()


def _units(raw, decimals):
    if not isinstance(raw, str) or not re.fullmatch(r"[0-9]{1,26}", raw):
        raise ValueError
    return Decimal(raw).scaleb(-decimals)


def _utc(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def _format(name, amount, result):
    now = time.time() * 1000
    data = result["data"]
    if (result["state"] != "available" or result.get("stale") or result.get("partial")
            or not -5000 <= now - result["servedAt"] <= 30000
            or data["submitted"] is not False or data["amount"] != amount or data.get("warning")):
        raise ValueError
    route = _ROUTES[name]
    out, minimum = _units(data["outAmount"], 6), _units(data["minOut"], 6)
    if not 0 < minimum <= out:
        raise ValueError
    if name == _SWAP:
        if any(data[k] != v for k, v in route.items()) or data["slippageBps"] != 50:
            raise ValueError
        label = f"{_units(amount, 9).normalize():f} SOL → USDC (Solana)"
        link = "https://www.bitpont.com/swap/sol/usdc/"
        extra = ""
    else:
        for side, chain, token in [("source", "sourceChain", "from"), ("destination", "destinationChain", "to")]:
            asset = data[side]
            if (asset["chainId"] != route[chain] or asset["address"].lower() != route[token]
                    or asset["decimals"] != 6 or asset["symbol"] != "USDC"):
                raise ValueError
        if data["expiresAt"] <= now:
            raise ValueError
        label = f"{_units(amount, 6).normalize():f} USDC (Ethereum → Base)"
        link = "https://www.bitpont.com/bridge/ethereum/usdc/base/usdc/"
        fee = data["additionalSourceFee"]
        if fee["symbol"] != "ETH" or fee["decimals"] != 18:
            raise ValueError
        extra = (f"Biaya tambahan di Ethereum: {_units(fee['amount'], 18).normalize():f} ETH. "
                 f"Berlaku hingga {_utc(data['expiresAt'])}.\n")
    return (f"Simulasi {label}. Batas slippage yang diminta: 0,5%.\nPerkiraan diterima: {out:f} USDC. "
            f"Minimum menurut kuotasi: {minimum:f} USDC.\n{extra}"
            "Biaya gas bisa berubah. Tidak ada transaksi yang dikirim.\n"
            f"Sumber: Bitpont, respons {_utc(result['servedAt'])} — {link}")


def quote_answer(question):
    """Hanya dua perintah eksplisit. Biarkan router lain menangani pertanyaan umum."""
    text = " ".join(question.lower().split()).rstrip("?")
    match = re.fullmatch(r"simulasi swap (\S+) sol ke usdc", text)
    if match:
        name, decimals = _SWAP, 9
    else:
        match = re.fullmatch(r"simulasi bridge (\S+) usdc dari ethereum ke base", text)
        if not match:
            return None
        name, decimals = _BRIDGE, 6
    value = match[1]
    pattern = r"[0-9]{1,12}(?:,[0-9]{1," + str(decimals) + "})?"
    if not re.fullmatch(pattern, value) or not Decimal(value.replace(",", ".")):
        return f"Gunakan jumlah positif tanpa pemisah ribuan, dengan koma desimal (maksimal {decimals} angka)."
    amount = str(int(Decimal(value.replace(",", ".")).scaleb(decimals)))
    try:
        return _format(name, amount, _quote(name, amount))
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError, AttributeError, OverflowError):
        return "Kuotasi Bitpont tidak tersedia atau sudah kedaluwarsa. Tidak ada transaksi yang dikirim."
