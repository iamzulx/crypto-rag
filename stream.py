"""Streaming harga sub-detik via Binance WebSocket.

Menjaga cache harga terkini di memori yang di-update setiap ada trade baru,
sehingga jawaban harga bisa instan tanpa round-trip REST.

Pemakaian:
    stream = PriceStream(["btcusdt", "ethusdt"])
    stream.start()
    stream.wait_ready(timeout=5)
    px = stream.price("BTC")   # harga terakhir + umur data
    stream.stop()
"""

import json
import os
import sys
import threading
import time

import websocket

WS_URL = "wss://stream.binance.com:9443/stream"
_DEBUG = bool(os.environ.get("CRYPTO_RAG_DEBUG"))


class PriceStream:
    def __init__(self, symbols):
        self.symbols = [s.lower() for s in symbols]
        self._prices = {}           # SYMBOLUSDT(upper) -> (price, ts_ms)
        self._lock = threading.Lock()
        self._ws = None
        self._thread = None
        self._ready = threading.Event()
        self._running = False

    def _streams(self):
        with self._lock:
            return "/".join(f"{s}@trade" for s in self.symbols)

    def _on_message(self, ws, message):
        msg = json.loads(message)
        data = msg.get("data") or {}
        sym = data.get("s")
        price = data.get("p")
        if sym and price:
            with self._lock:
                self._prices[sym.upper()] = (float(price), int(data.get("T") or time.time() * 1000))
            self._ready.set()

    def _on_error(self, ws, err):
        if _DEBUG:
            print(f"[stream] WS error: {err}", file=sys.stderr)

    def _run(self):
        url = f"{WS_URL}?streams={self._streams()}"
        while self._running:
            try:
                self._ws = websocket.WebSocketApp(
                    url,
                    on_message=self._on_message,
                    on_error=self._on_error,
                )
                self._ws.run_forever(ping_interval=180, ping_timeout=10)
            except Exception as e:
                if _DEBUG:
                    print(f"[stream] run_forever gagal: {e}", file=sys.stderr)
            if self._running:
                time.sleep(1)  # reconnect backoff

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def wait_ready(self, timeout=5):
        return self._ready.wait(timeout)

    def price(self, base, quote="USDT"):
        sym = f"{base.upper()}{quote}"
        with self._lock:
            item = self._prices.get(sym)
        if not item:
            return None
        price, ts = item
        return {"price": price, "ts": ts, "age_ms": int(time.time() * 1000 - ts)}

    def all_prices(self):
        with self._lock:
            return dict(self._prices)

    def add_symbol(self, base, quote="USDT"):
        s = f"{base.lower()}{quote.lower()}"
        with self._lock:
            if s in self.symbols:
                return
            self.symbols.append(s)
        if self._ws:
            try:
                self._ws.send(json.dumps({"method": "SUBSCRIBE", "params": [f"{s}@trade"], "id": int(time.time())}))
            except Exception as e:
                if _DEBUG:
                    print(f"[stream] subscribe {s} gagal: {e}", file=sys.stderr)

    def stop(self):
        self._running = False
        if self._ws:
            try:
                self._ws.close()
            except Exception:
                pass


def snapshot(base, quote="USDT", timeout=4):
    """Ambil satu harga live cepat lewat WS (sekali pakai)."""
    s = PriceStream([f"{base}{quote}".lower()])
    s.start()
    ok = s.wait_ready(timeout)
    px = s.price(base, quote) if ok else None
    s.stop()
    return px
