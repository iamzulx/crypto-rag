"""Indexer korpus pengetahuan crypto.

Membaca file markdown di folder knowledge/, memecahnya per-heading (##),
membangun embedding + FAISS terpisah dari index koin. Dipakai untuk menjawab
pertanyaan konsep/edukasi ("apa itu X", "cara kerja Y", "risiko Z").
"""

import argparse
import json
import re
import warnings
from pathlib import Path

import numpy as np
import faiss
from fastembed import TextEmbedding

warnings.filterwarnings("ignore", message=".*mean pooling.*")

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
DIM = 384


def chunk_markdown(text, source):
    """Pecah markdown menjadi chunk per section ## heading."""
    chunks = []
    current_title = None
    current_lines = []

    def flush():
        if current_title and current_lines:
            body = "\n".join(current_lines).strip()
            if body:
                chunks.append({
                    "title": current_title,
                    "text": f"{current_title}\n{body}",
                    "source": source,
                })

    for line in text.splitlines():
        if line.startswith("## "):
            flush()
            current_title = line[3:].strip()
            current_lines = []
        elif line.startswith("# "):
            continue
        else:
            current_lines.append(line)
    flush()
    return chunks


def build(knowledge_dir="knowledge", out="data/knowledge.json",
          faiss_out="data/knowledge.faiss"):
    kdir = Path(knowledge_dir)
    files = sorted(kdir.glob("*.md"))
    if not files:
        print(f"tidak ada file .md di {knowledge_dir}")
        return
    chunks = []
    for f in files:
        chunks.extend(chunk_markdown(f.read_text(), f.name))
    print(f"{len(chunks)} chunk dari {len(files)} file")

    embedder = TextEmbedding(model_name=MODEL, cache_dir=str(Path("data/models").resolve()), threads=4)
    vectors = list(embedder.embed([c["text"] for c in chunks]))
    matrix = np.vstack([v.astype("float32") for v in vectors])
    faiss.normalize_L2(matrix)

    idx = faiss.IndexFlatIP(DIM)
    idx.add(matrix)
    Path(faiss_out).write_bytes(faiss.serialize_index(idx))

    Path(out).write_text(json.dumps({"model": MODEL, "dim": DIM, "chunks": chunks}))
    print(f"index pengetahuan -> {out}, {faiss_out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Bangun index korpus pengetahuan crypto")
    ap.add_argument("--dir", default="knowledge")
    ap.add_argument("--out", default="data/knowledge.json")
    ap.add_argument("--faiss-out", default="data/knowledge.faiss")
    args = ap.parse_args()
    build(args.dir, args.out, args.faiss_out)
