"""Sintesis jawaban via LLM (opsional, OpenAI-compatible).

Merangkai KONTEKS (dokumen pengetahuan + data live) menjadi jawaban natural
berbahasa Indonesia yang benar-benar menjawab pertanyaan, dengan aturan ketat:
hanya memakai fakta dari konteks (grounded), tidak mengarang angka.

Aktif jika env OPENAI_API_KEY atau OPENAI_BASE_URL diset. Jika tidak, pemanggil
memakai fallback ekstraktif yang sudah ada. Endpoint apa pun yang kompatibel
dengan /chat/completions bisa dipakai (OpenAI, Groq, Together, LM Studio, Ollama
dengan mode OpenAI, dll.).
"""

import os
import json
from pathlib import Path

import requests

_CONFIG_CACHE = None
_CONFIG_PATH = Path(__file__).parent / "config.json"


def _load_config():
    """Baca config.json (opsional). ENV var tetap menang bila diset."""
    global _CONFIG_CACHE
    if _CONFIG_CACHE is None:
        _CONFIG_CACHE = {}
        if _CONFIG_PATH.exists():
            try:
                _CONFIG_CACHE = json.loads(_CONFIG_PATH.read_text())
            except Exception:
                _CONFIG_CACHE = {}
    return _CONFIG_CACHE


def _cfg(key, default=None):
    """Ambil setelan: ENV dulu, lalu config.json, lalu default."""
    val = os.environ.get(key)
    if val:
        return val
    return _load_config().get(key, default)


SYSTEM = (
    "Kamu asisten crypto berbahasa Indonesia. Tugasmu menjawab pertanyaan user "
    "HANYA berdasarkan KONTEKS yang diberikan. Aturan:\n"
    "1. Jangan mengarang angka, harga, atau fakta di luar KONTEKS.\n"
    "2. Untuk angka pasar (harga, market cap, funding, TVL), pakai persis dari KONTEKS "
    "dan sebutkan bahwa itu data live beserta waktunya jika ada.\n"
    "3. Jawab ringkas, jelas, dan langsung ke inti. Pakai poin bila perlu.\n"
    "4. Jika KONTEKS tidak cukup, katakan terus terang.\n"
    "5. Untuk pertanyaan investasi, tambahkan pengingat singkat bahwa ini edukasi, "
    "bukan nasihat keuangan (DYOR).\n"
)


def available():
    return bool(_cfg("OPENAI_API_KEY") or _cfg("OPENAI_BASE_URL"))


def synthesize(context, question, timeout=60):
    base = _cfg("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    key = _cfg("OPENAI_API_KEY", "sk-no-key")
    model = _cfg("OPENAI_MODEL", "gpt-4o-mini")
    r = requests.post(
        f"{base}/chat/completions",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={
            "model": model,
            "messages": [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": f"KONTEKS:\n{context}\n\nPERTANYAAN: {question}"},
            ],
            "temperature": 0.2,
        },
        timeout=timeout,
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"].strip()


def synthesize_stream(context, question, timeout=60):
    """Generator: yield potongan teks jawaban saat diterima (SSE streaming)."""
    import json as _json

    base = _cfg("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    key = _cfg("OPENAI_API_KEY", "sk-no-key")
    model = _cfg("OPENAI_MODEL", "gpt-4o-mini")
    with requests.post(
        f"{base}/chat/completions",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={
            "model": model,
            "messages": [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": f"KONTEKS:\n{context}\n\nPERTANYAAN: {question}"},
            ],
            "temperature": 0.2,
            "stream": True,
        },
        timeout=timeout,
        stream=True,
    ) as r:
        r.raise_for_status()
        for line in r.iter_lines(decode_unicode=True):
            if not line or not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            try:
                delta = _json.loads(data)["choices"][0]["delta"]
                chunk = delta.get("content")
                if chunk:
                    yield chunk
            except Exception:
                continue
