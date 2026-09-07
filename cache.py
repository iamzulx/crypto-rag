"""Cache in-memory dengan TTL, thread-safe, single-flight + negative caching.

Single-flight: dua thread yang miss cache bersamaan untuk key yang sama akan
menunggu satu fetch saja (yang lain menerima hasil tanpa memukul endpoint).
Negative caching: kegagalan producer di-cache singkat (default 5s) agar query
berulang saat endpoint down tidak memukul API lagi dan lagi.
"""

import threading
import time

_STORE = {}          # key -> (value, timestamp)
_NEG = {}            # key -> (exception, timestamp)
_LOCK = threading.Lock()
_INFLIGHT = {}       # key -> threading.Event (single-flight)
_INFLIGHT_RESULT = {}  # key -> (value | exception, is_error)
_NEG_TTL = 5.0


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
        _NEG.pop(key, None)


def clear():
    with _LOCK:
        _STORE.clear()
        _NEG.clear()


def _has_negative(key):
    with _LOCK:
        item = _NEG.get(key)
        if item is None:
            return None
        err, ts = item
        if time.time() - ts > _NEG_TTL:
            _NEG.pop(key, None)
            return None
        return err


def _put_negative(key, err):
    with _LOCK:
        _NEG[key] = (err, time.time())


def cached(key, ttl, producer, neg_ttl=_NEG_TTL):
    """Ambil dari cache jika segar; miss -> single-flight fetch + negative cache.

    - Miss bersamaan (dua thread, key sama): hanya satu thread memanggil
      producer(); thread lain menunggu hasilnya (tidak double-fetch).
    - Producer error -> di-cache singkat (neg_ttl detik) supaya query berulang
      saat endpoint down tidak memukul API terus-menerus.
    """
    v = get(key, ttl)
    if v is not None:
        return v
    err = _has_negative(key)
    if err is not None:
        raise err

    with _LOCK:
        ev = _INFLIGHT.get(key)
        is_leader = ev is None
        if is_leader:
            ev = threading.Event()
            _INFLIGHT[key] = ev

    if not is_leader:
        # tunggu leader selesai, lalu baca hasil
        ev.wait(timeout=60)
        with _LOCK:
            res = _INFLIGHT_RESULT.pop(key, None)
        if res is not None:
            val, is_err = res
            if is_err:
                raise val
            return val
        # leader selesai dan hasil di store normal
        return get(key, ttl)

    try:
        v = producer()
        put(key, v)
        with _LOCK:
            _INFLIGHT_RESULT[key] = (v, False)
            _INFLIGHT.pop(key, None)
            ev.set()
        return v
    except Exception as e:
        _put_negative(key, e)
        with _LOCK:
            _INFLIGHT_RESULT[key] = (e, True)
            _INFLIGHT.pop(key, None)
            ev.set()
        raise
