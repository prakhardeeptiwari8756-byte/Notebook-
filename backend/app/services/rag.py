""""Ask your notebook" (V2): retrieval-augmented generation, or RAG.

RAG in three steps:
  1. INDEX    when a page gets typed text, cut it into chunks and turn each chunk
              into a vector (a list of numbers) with an embedding model. Save them.
  2. RETRIEVE when you ask a question, turn the question into a vector too, and find
              the chunks whose vectors point the same way (cosine similarity).
  3. GENERATE give the AI only those chunks plus your question, and ask it to answer
              from them and cite them as [1], [2]. Each number links back to a page.

Vectors are kept in ChromaDB when it is installed (pip install -r requirements-rag.txt),
otherwise in the `chunks` table in SQLite. Both do the same job; ChromaDB is faster
when you have thousands of pages.
"""
import json
import math

from .. import db
from ..ai import AIProvider
from ..config import settings
from .text_tools import chunk_text

TOP_K = 5
MIN_SCORE = 0.25  # ignore chunks that are barely related

ASK_PROMPT = """FEATURE: ask
You are a study assistant. Answer the student's question using ONLY the numbered sources
from their own notebook below. Cite every fact with its source number in square brackets,
like [1] or [2][3]. Keep it short and simple. If the sources don't contain the answer, say
"I couldn't find that in your notes." and nothing else.

<sources>
{sources}
</sources>

Question: {question}
Answer:"""


def cosine(a: list[float], b: list[float]) -> float:
    """How alike two vectors are: 1 = same direction (same meaning), 0 = unrelated."""
    dot = sum(x * y for x, y in zip(a, b))
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


# ---------- two interchangeable vector stores ----------

class SqliteVectorStore:
    name = "sqlite"

    def replace_page(self, page_id: int, chunks: list[str], vectors: list[list[float]]) -> None:
        with db.connect() as conn:
            conn.execute("DELETE FROM chunks WHERE page_id = ?", (page_id,))
            conn.executemany(
                "INSERT INTO chunks (page_id, chunk_index, text, embedding) VALUES (?, ?, ?, ?)",
                [(page_id, i, c, json.dumps(v)) for i, (c, v) in enumerate(zip(chunks, vectors))],
            )

    def search(self, vector: list[float], k: int) -> list[dict]:
        # Brute force: compare with every chunk. Fine for a personal notebook (thousands of chunks).
        with db.connect() as conn:
            rows = conn.execute("SELECT page_id, chunk_index, text, embedding FROM chunks").fetchall()
        scored = [
            {"page_id": r["page_id"], "text": r["text"], "score": cosine(vector, json.loads(r["embedding"]))}
            for r in rows
        ]
        return sorted(scored, key=lambda h: h["score"], reverse=True)[:k]

    def count(self) -> int:
        with db.connect() as conn:
            return conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]

    def reset(self) -> None:
        with db.connect() as conn:
            conn.execute("DELETE FROM chunks")


class ChromaVectorStore:
    name = "chromadb"

    def __init__(self, path: str):
        import chromadb  # only imported when installed

        self._client = chromadb.PersistentClient(path=path)
        # We give Chroma our own vectors, so it never needs its own embedding model.
        self._col = self._client.get_or_create_collection("notebook_chunks", metadata={"hnsw:space": "cosine"})

    def replace_page(self, page_id: int, chunks: list[str], vectors: list[list[float]]) -> None:
        self._col.delete(where={"page_id": page_id})
        if chunks:
            self._col.add(
                ids=[f"{page_id}-{i}" for i in range(len(chunks))],
                documents=chunks,
                embeddings=vectors,
                metadatas=[{"page_id": page_id, "chunk_index": i} for i in range(len(chunks))],
            )
        # Keep a copy of the chunk text in SQLite too (without vectors), so page deletes clean up.
        with db.connect() as conn:
            conn.execute("DELETE FROM chunks WHERE page_id = ?", (page_id,))
            conn.executemany(
                "INSERT INTO chunks (page_id, chunk_index, text, embedding) VALUES (?, ?, ?, '[]')",
                [(page_id, i, c) for i, c in enumerate(chunks)],
            )

    def search(self, vector: list[float], k: int) -> list[dict]:
        if self._col.count() == 0:
            return []
        res = self._col.query(query_embeddings=[vector], n_results=min(k, self._col.count()))
        return [
            {"page_id": meta["page_id"], "text": doc, "score": 1 - dist}  # Chroma gives distance; 1 - distance = similarity
            for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0])
        ]

    def count(self) -> int:
        return self._col.count()

    def reset(self) -> None:
        # Start a new, empty collection (needed if the embedding model, and so the vector size, changed).
        self._client.delete_collection("notebook_chunks")
        self._col = self._client.get_or_create_collection("notebook_chunks", metadata={"hnsw:space": "cosine"})


_store = None


def get_store():
    """Pick the vector store once: ChromaDB if wanted and installed, else SQLite."""
    global _store
    if _store is None:
        if settings.vector_store in ("auto", "chroma", "chromadb"):
            try:
                _store = ChromaVectorStore(settings.chroma_path)
            except ImportError:
                if settings.vector_store != "auto":
                    raise
                _store = SqliteVectorStore()
        else:
            _store = SqliteVectorStore()
    return _store


# ---------- the three RAG steps ----------

def index_page(provider: AIProvider, page_id: int, text: str) -> int:
    """Step 1: chunk + embed + store one page. Returns how many chunks were stored."""
    chunks = chunk_text(text)
    vectors = provider.embed(chunks) if chunks else []
    get_store().replace_page(page_id, chunks, vectors)
    return len(chunks)


def retrieve(provider: AIProvider, question: str, k: int = TOP_K) -> list[dict]:
    """Step 2: the chunks most similar to the question, with their page titles."""
    [qvec] = provider.embed([question])
    hits = [h for h in get_store().search(qvec, k) if h["score"] >= MIN_SCORE]
    with db.connect() as conn:
        pages = {p["id"]: p for p in db.all_pages_with_text(conn)}
    return [
        {**h, "title": pages[h["page_id"]]["title"], "notebook": pages[h["page_id"]]["notebook"],
         "notebook_id": pages[h["page_id"]]["notebook_id"]}
        for h in hits
        if h["page_id"] in pages  # skip chunks of deleted pages
    ]


def build_prompt(question: str, hits: list[dict]) -> str:
    """Step 3a: number the sources so the AI can cite them."""
    sources = "\n\n".join(
        f"[{i}] {h['title']} ({h['notebook']})\n{h['text']}" for i, h in enumerate(hits, start=1)
    )
    return ASK_PROMPT.format(sources=sources or "(no notes found)", question=question)
