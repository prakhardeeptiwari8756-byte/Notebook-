"""Small text helpers shared by several features. No AI in here."""
import re
from difflib import SequenceMatcher


def similarity(a: str, b: str) -> float:
    """0.0 to 1.0: how alike two texts are, character by character.

    Used for "handwriting accuracy": the AI's text vs. the text after you fixed it.
    If you changed nothing, accuracy is 1.0 (100%).
    """
    a, b = " ".join(a.split()), " ".join(b.split())
    if not a and not b:
        return 1.0
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


def words(query: str) -> list[str]:
    return [w for w in re.findall(r"\w+", query.lower()) if w]


def snippet(text: str, query_words: list[str], width: int = 160) -> str:
    """A short piece of `text` around the first matching word, for search results."""
    text = " ".join((text or "").split())
    lower = text.lower()
    hits = [lower.find(w) for w in query_words if lower.find(w) >= 0]
    if not hits:
        return text[:width] + ("…" if len(text) > width else "")
    start = max(0, min(hits) - width // 3)
    piece = text[start : start + width]
    return ("…" if start > 0 else "") + piece + ("…" if start + width < len(text) else "")


def chunk_text(text: str, size: int = 600, overlap: int = 100) -> list[str]:
    """Split long text into overlapping pieces, ending on a line break when possible.

    Why: an embedding describes ONE idea best. A whole page holds many ideas, so we
    embed smaller pieces. The overlap keeps a sentence that crosses a border in both pieces.
    """
    text = (text or "").strip()
    if len(text) <= size:
        return [text] if text else []
    chunks, start = [], 0
    while start < len(text):
        end = min(len(text), start + size)
        if end < len(text):
            cut = text.rfind("\n", start + size // 2, end)
            if cut > 0:
                end = cut
        chunks.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return [c for c in chunks if c]
