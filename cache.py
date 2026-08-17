"""Cache in-memory dengan TTL, thread-safe.

Dipakai untuk membungkus panggilan REST live agar tidak memukul endpoint
berulang dalam waktu singkat (kecepatan + hindari rate limit).
"""

import threading
import time

_STORE = {}
_LOCK = threading.Lock()


def get(key, ttl):
    with _LOCK:
        item = _STORE.get(key)
        if item is None:
            return None
        value, ts = item
        if time.time() - ts > ttl:
            _STORE.pop(key, None)
            return None
        return value


def put(key, value):
    with _LOCK:
        _STORE[key] = (value, time.time())


def cached(key, ttl, producer):
    """Ambil dari cache jika segar, kalau tidak panggil producer() lalu simpan."""
    v = get(key, ttl)
    if v is not None:
        return v
    v = producer()
    put(key, v)
    return v


def clear():
    with _LOCK:
        _STORE.clear()
