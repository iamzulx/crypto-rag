"""Cross-encoder reranker (opsional) untuk mempertajam presisi retrieval.

RRF hybrid sudah jadi jalur cepat default. Reranker ini dipakai saat butuh
presisi maksimal (flag --rerank); model multilingual mendukung Bahasa Indonesia
namun berjalan beberapa detik di CPU, jadi dijalankan lazy dan hanya atas
permintaan.
"""

from pathlib import Path

MODEL = "jinaai/jina-reranker-v2-base-multilingual"
_ENCODER = None


def _get_encoder():
    global _ENCODER
    if _ENCODER is None:
        from fastembed.rerank.cross_encoder import TextCrossEncoder
        _ENCODER = TextCrossEncoder(
            model_name=MODEL, cache_dir=str(Path("data/models").resolve())
        )
    return _ENCODER


def rerank(query, docs, text_key="text", top_k=None):
    """Urut ulang list dokumen (dict) berdasarkan relevansi cross-encoder."""
    if not docs:
        return docs
    enc = _get_encoder()
    texts = [(d.get(text_key) or "")[:1000] for d in docs]
    scores = list(enc.rerank(query, texts))
    ranked = [d for _, d in sorted(zip(scores, docs), key=lambda x: x[0], reverse=True)]
    return ranked[:top_k] if top_k else ranked
