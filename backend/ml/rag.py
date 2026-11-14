"""RAG: build the search index and retrieve text.

Hybrid search = BM25 keyword search + dense (meaning) search, merged with
reciprocal rank fusion. If sentence-transformers is not installed, BM25 only.

Build the index:   python -m ml.rag   (run from the backend folder)
"""
import json
import os
import re

import numpy as np
from rank_bm25 import BM25Okapi

from . import config


def readable(class_name):
    """'Tomato___Early_blight' -> 'early blight'"""
    name = class_name.split("___")[-1].replace("_", " ")
    return re.sub(r"^tomato\s+", "", name, flags=re.I).strip().lower()


def chunk_text(text, size, overlap):
    chunks, start = [], 0
    while start < len(text):
        chunks.append(text[start:start + size])
        start += size - overlap
    return chunks


def tokenize(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def build_index():
    chunks = []
    for fname in sorted(os.listdir(config.KNOWLEDGE_DIR)):
        if not fname.endswith((".md", ".txt")):
            continue
        text = open(os.path.join(config.KNOWLEDGE_DIR, fname), encoding="utf-8").read()
        title = text.splitlines()[0].lstrip("# ").strip()
        for i, c in enumerate(chunk_text(text, config.CHUNK_SIZE, config.CHUNK_OVERLAP)):
            # Prefix the title so every chunk knows which disease it is about.
            chunks.append({"id": f"{fname}#{i}", "source": fname, "text": f"{title}\n{c}"})
    if not chunks:
        raise ValueError("The knowledge base is empty: add .md or .txt files to knowledge/docs")
    os.makedirs(config.INDEX_DIR, exist_ok=True)
    emb_path = f"{config.INDEX_DIR}/embeddings.npy"
    if os.path.exists(emb_path):
        os.remove(emb_path)
    json.dump(chunks, open(f"{config.INDEX_DIR}/chunks.json", "w"), indent=1)
    try:
        from sentence_transformers import SentenceTransformer
        emb = SentenceTransformer(config.EMBED_MODEL).encode(
            [c["text"] for c in chunks], normalize_embeddings=True)
        np.save(f"{config.INDEX_DIR}/embeddings.npy", emb)
        print(f"Indexed {len(chunks)} chunks (BM25 + dense)")
    except ImportError:
        print(f"Indexed {len(chunks)} chunks (BM25 only; pip install sentence-transformers for dense search)")


class Retriever:
    def __init__(self, use_bm25=True, use_dense=True):
        self.chunks = json.load(open(f"{config.INDEX_DIR}/chunks.json"))
        self.bm25 = BM25Okapi([tokenize(c["text"]) for c in self.chunks]) if use_bm25 else None
        self.emb, self.encoder = None, None
        path = f"{config.INDEX_DIR}/embeddings.npy"
        if use_dense and os.path.exists(path):
            from sentence_transformers import SentenceTransformer
            self.emb = np.load(path)
            self.encoder = SentenceTransformer(config.EMBED_MODEL)

    def search(self, query, k=config.TOP_K):
        rankings = []
        if self.bm25 is not None:
            rankings.append(np.argsort(-self.bm25.get_scores(tokenize(query))))
        if self.emb is not None:
            q = self.encoder.encode([query], normalize_embeddings=True)[0]
            rankings.append(np.argsort(-(self.emb @ q)))
        fused = {}
        for ranking in rankings:                      # reciprocal rank fusion
            for rank, idx in enumerate(ranking):
                fused[idx] = fused.get(idx, 0) + 1 / (60 + rank)
        best = sorted(fused, key=fused.get, reverse=True)[:k]
        return [self.chunks[i] for i in best]

    def symptoms_text(self, class_names):
        """Used by the question agent: symptom passages for the candidate diseases."""
        out = []
        for c in class_names:
            name = readable(c)
            hits = self.search(f"{name} symptoms", k=6)
            # Prefer passages whose title names this disease.
            own = [h for h in hits if name in h["text"].splitlines()[0].lower()]
            out += [h["text"] for h in (own or hits)[:2]]
        return "\n\n".join(out)


def index_exists():
    return os.path.exists(f"{config.INDEX_DIR}/chunks.json")


if __name__ == "__main__":
    build_index()
    r = Retriever()
    for h in r.search("early blight treatment"):
        print("-", h["id"])
