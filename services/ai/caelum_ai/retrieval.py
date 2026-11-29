"""Knowledge retrieval (RAG) interfaces.

Phase 1 ships the interfaces, an ingestion pipeline (chunking + metadata)
and a lexical retriever over stored chunks. Embedding-based retrieval with
pgvector plugs in through EmbeddingProvider/VectorStore later.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class KnowledgeDocument:
    title: str
    text: str
    tradition: str            # western | vedic | chinese | tarot | general
    language: str = "en"
    author: str | None = None
    edition: str | None = None
    license: str = "unknown"  # must be set to a licence permitting use before ingestion is approved
    category: str = "reference"
    source_url: str | None = None


@dataclass
class KnowledgeChunk:
    document_title: str
    tradition: str
    language: str
    text: str
    ordinal: int
    metadata: dict = field(default_factory=dict)


@dataclass
class RetrievedPassage:
    text: str
    source: str
    tradition: str
    score: float


class KnowledgeRetriever(Protocol):
    def retrieve(self, query: str, tradition: str, language: str, k: int = 4) -> list[RetrievedPassage]: ...


class EmbeddingProvider(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


def chunk_document(doc: KnowledgeDocument, max_chars: int = 1200, overlap: int = 150) -> list[KnowledgeChunk]:
    paras = [p.strip() for p in re.split(r"\n\s*\n", doc.text) if p.strip()]
    chunks: list[str] = []
    buf = ""
    for p in paras:
        if len(buf) + len(p) + 2 > max_chars and buf:
            chunks.append(buf)
            buf = buf[-overlap:] + "\n\n" + p
        else:
            buf = f"{buf}\n\n{p}" if buf else p
    if buf:
        chunks.append(buf)
    meta = {"author": doc.author, "edition": doc.edition, "license": doc.license, "category": doc.category,
            "source_url": doc.source_url}
    return [KnowledgeChunk(doc.title, doc.tradition, doc.language, c, i, meta) for i, c in enumerate(chunks)]


_WORD = re.compile(r"\w+", re.U)


class NullRetriever:
    def retrieve(self, query: str, tradition: str, language: str, k: int = 4) -> list[RetrievedPassage]:
        return []


class LexicalRetriever:
    """BM25 over an in-memory chunk list (loaded from the database).
    Retrieval is restricted to the requested tradition (plus 'general') so
    traditions are never mixed silently."""

    def __init__(self, chunks: list[KnowledgeChunk]) -> None:
        self.chunks = chunks
        self.docs = [Counter(w.lower() for w in _WORD.findall(c.text)) for c in chunks]
        self.avgdl = sum(sum(d.values()) for d in self.docs) / max(len(self.docs), 1)
        df: Counter = Counter()
        for d in self.docs:
            df.update(d.keys())
        self.idf = {w: math.log(1 + (len(self.docs) - n + 0.5) / (n + 0.5)) for w, n in df.items()}

    def retrieve(self, query: str, tradition: str, language: str, k: int = 4) -> list[RetrievedPassage]:
        terms = [w.lower() for w in _WORD.findall(query)]
        scored = []
        for chunk, d in zip(self.chunks, self.docs):
            if chunk.tradition not in (tradition, "general"):
                continue
            dl = sum(d.values())
            s = sum(self.idf.get(t, 0) * d[t] * 2.2 / (d[t] + 1.2 * (0.25 + 0.75 * dl / max(self.avgdl, 1))) for t in terms)
            if s > 0:
                scored.append((s, chunk))
        scored.sort(key=lambda x: -x[0])
        return [RetrievedPassage(c.text, f"{c.document_title} §{c.ordinal + 1}", c.tradition, round(s, 3)) for s, c in scored[:k]]
