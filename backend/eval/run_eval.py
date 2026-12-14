"""Scores "Ask your notebook" on 30 test questions (V2).

Run it from the backend folder:
    python -m eval.run_eval                  uses your real AI (Gemini key in .env)
    python -m eval.run_eval --provider mock  offline, to check the script itself works
    python -m eval.run_eval --judge          also asks the AI to grade each answer 1-5

What it does:
  1. Makes a fresh, temporary database (your real notes are never touched).
  2. Loads the sample pages from seed_notes.json and indexes them, like "Convert to text" would.
  3. Asks every question in questions.json and scores the answer:
       retrieval hit   the right page is among the pages found         (did search work?)
       cited right     the answer cites the right page                 (did the AI use it?)
       keywords        share of expected keywords found in the answer  (is it correct?)
       refusal         for questions NOT in the notes, did it say so?  (does it make things up?)
  4. Prints a table and saves everything to eval/results/<date-time>.json.

These numbers are what you put on your resume, e.g. "RAG retrieval hit rate 93% on a 30-question eval".
"""
import argparse
import json
import os
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--provider", help="AI engine to use (default: AI_PROVIDER from .env)")
    p.add_argument("--judge", action="store_true", help="also ask the AI to grade each answer from 1 to 5")
    p.add_argument("--delay", type=float, default=0.0, help="seconds to wait between questions (free-tier rate limits)")
    p.add_argument("--limit", type=int, help="only run the first N questions")
    return p.parse_args()


args = parse_args()
# Settings are read when `app` is imported, so set these first.
os.environ["DATABASE_PATH"] = os.path.join(tempfile.mkdtemp(), "eval.db")
os.environ["VECTOR_STORE"] = "sqlite"
if args.provider:
    os.environ["AI_PROVIDER"] = args.provider

from app import db  # noqa: E402
from app.ai import AIProviderError, get_provider  # noqa: E402
from app.routes.ask import answer_question  # noqa: E402
from app.services import rag  # noqa: E402

JUDGE_PROMPT = """FEATURE: judge
Grade this answer to a student's question from 1 (wrong) to 5 (fully correct and clear),
using the reference notes as the truth. Reply with JSON only: {{"score": 3, "reason": "..."}}
Question: {q}
Reference notes: {notes}
Answer: {a}"""

NOT_FOUND = "couldn't find"


def norm(s: str) -> str:
    return "".join(s.lower().split())


def main():
    provider = get_provider()
    print(f"AI engine: {provider.name} ({provider.model})")
    seed = json.loads((HERE / "seed_notes.json").read_text(encoding="utf-8"))
    questions = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))["questions"][: args.limit]

    # 1-2. Fresh database with the sample pages, indexed for Ask.
    db.init_db()
    page_ids, notes = {}, {}
    with db.connect() as conn:
        notebooks = {}
        for p in seed["pages"]:
            if p["notebook"] not in notebooks:
                notebooks[p["notebook"]] = db.create_notebook(conn, p["notebook"])["id"]
            page = db.create_page(conn, notebooks[p["notebook"]], p["title"])
            db.update_page(conn, page["id"], text=p["text"])
            page_ids[p["key"]], notes[p["key"]] = page["id"], p["text"]
    print(f"Indexing {len(page_ids)} pages...")
    for key, pid in page_ids.items():
        rag.index_page(provider, pid, notes[key])

    # 3. Ask every question.
    rows = []
    for i, item in enumerate(questions, start=1):
        try:
            res = answer_question(provider, item["q"])
        except Exception as exc:  # one failure shouldn't stop the whole eval
            res = {"answer": f"ERROR: {getattr(exc, 'detail', exc)}", "citations": [], "ms": 0}
        expected = page_ids.get(item["page"]) if item["page"] else None
        found = [c["page_id"] for c in res["citations"]]
        cited = [c["page_id"] for c in res["citations"] if c["used"]]
        answer = res["answer"]
        row = {"q": item["q"], "answer": answer, "ms": res["ms"], "expected_page": item["page"]}
        if expected:
            hits = [k for k in item["keywords"] if norm(k) in norm(answer)]
            row |= {"retrieval_hit": expected in found, "cited_right": expected in cited,
                    "keyword_score": len(hits) / len(item["keywords"]) if item["keywords"] else 1.0}
        else:
            row |= {"refused": NOT_FOUND in answer.lower()}
        if args.judge and expected:
            try:
                verdict = provider.generate_json(JUDGE_PROMPT.format(q=item["q"], notes=notes[item["page"]], a=answer))
                row["judge"] = int(verdict.get("score", 0))
            except (AIProviderError, ValueError, AttributeError):
                row["judge"] = None
        rows.append(row)
        mark = "ok " if row.get("retrieval_hit", row.get("refused")) else "MISS"
        print(f"{i:2d}. [{mark}] {res['ms']:5d} ms  {item['q'][:60]}")
        if args.delay:
            time.sleep(args.delay)

    # 4. Summary.
    answerable = [r for r in rows if r["expected_page"]]
    unanswerable = [r for r in rows if not r["expected_page"]]

    def pct(xs):
        return round(100 * sum(xs) / len(xs), 1) if xs else None

    summary = {
        "provider": provider.name,
        "model": provider.model,
        "questions": len(rows),
        "retrieval_hit_rate": pct([r["retrieval_hit"] for r in answerable]),
        "citation_accuracy": pct([r["cited_right"] for r in answerable]),
        "keyword_score": pct([r["keyword_score"] for r in answerable]),
        "refusal_rate": pct([r["refused"] for r in unanswerable]),
        "median_ms": sorted(r["ms"] for r in rows)[len(rows) // 2] if rows else None,
    }
    judged = [r["judge"] for r in answerable if r.get("judge")]
    if judged:
        summary["judge_average"] = round(sum(judged) / len(judged), 2)

    print("\nResults")
    for k, v in summary.items():
        print(f"  {k:20s} {v}{'%' if k.endswith(('rate', 'accuracy', 'score')) and v is not None else ''}")
    out = HERE / "results" / f"{datetime.now():%Y%m%d-%H%M%S}-{provider.name}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"summary": summary, "rows": rows}, indent=2), encoding="utf-8")
    print(f"\nSaved to {out.relative_to(HERE.parent)}")


if __name__ == "__main__":
    sys.exit(main())
