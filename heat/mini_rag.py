#!/usr/bin/env python3
"""Minimal trace-producing RAG harness for the InferDoctor degradation experiment.

A tiny, deterministic, dependency-light RAG over a fictional handbook:
  chunking   : one chunk per handbook section (chunk_id = <source_id>#1)
  embedding  : TF-IDF vectors (pure python + math), cosine similarity
  retrieval  : top-5 candidate pool with rank + score
  selection  : top-3 chunks into the final context
  prompt     : fixed template; grounding flag recorded in the trace
  generation : extractive stub - returns the context sentence with the highest
               question-token overlap, or an explicit "I don't know" fallback
  postproc   : identity (final_answer = raw_answer)

Every run emits a real `inferdoctor.rag.trace.v1` trace built from the actual
pipeline state. Degradations are single-switch changes to the pipeline.

Usage: python3 mini_rag.py <output_dir>
Writes: case.json, cases.jsonl, trace-healthy.json, trace-degraded-retrieval.json,
        traces-before/, traces-after/ (for `rag gate`), metrics.json
"""
import hashlib
import json
import math
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

DOCS = [
    ("returns-policy",
     "Blue widget returns. The blue widget can be returned within 30 days of "
     "delivery. Keep the receipt, because a receipt is required for every return."),
    ("shipping-info",
     "Shipping. Standard shipping for the blue widget takes 5 business days. "
     "Express delivery takes 2 business days and costs extra."),
    ("warranty-info",
     "Warranty. The blue widget includes a 2 year warranty. Warranty claims "
     "require the original receipt and the product serial number."),
    ("returns-accessories",
     "Accessory returns. Cables and cases can be returned within 14 days of "
     "delivery if the packaging is unopened."),
    ("refund-policy",
     "Refunds. Approved refunds are issued to the original payment method "
     "within 10 business days after the returned item arrives."),
    ("support-hours",
     "Support. The support desk answers questions about orders on business "
     "days from 9 to 18."),
]

QUESTION = "What is the return window for the blue widget?"
REQUIRED_SOURCE = "returns-policy"
TOP_K_RETRIEVAL = 5
TOP_K_SELECTION = 3


def tokenize(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def tfidf_vectors(texts):
    tokenized = [tokenize(t) for t in texts]
    n = len(texts)
    df = Counter()
    for toks in tokenized:
        df.update(set(toks))
    idf = {t: math.log((n + 1) / (c + 1)) + 1.0 for t, c in df.items()}

    def vec(toks):
        tf = Counter(toks)
        return {t: (1 + math.log(c)) * idf.get(t, 1.0) for t, c in tf.items()}

    return [vec(toks) for toks in tokenized], vec(tokenize(QUESTION)), idf


def cosine(a, b):
    dot = sum(v * b.get(t, 0.0) for t, v in a.items())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


STOPWORDS = {"what", "is", "the", "a", "an", "of", "for", "to", "in", "on", "does", "do"}


def extractive_answer(context_text):
    # Score = number of question content tokens appearing (as substrings, so
    # "return" matches "returned") in the sentence. Deterministic, no ML.
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", context_text) if s.strip()]
    q = [t for t in tokenize(QUESTION) if t not in STOPWORDS]
    best, best_score = None, 0
    for s in sentences:
        low = s.lower()
        score = sum(1 for t in q if t in low)
        if score > best_score or (score == best_score and best is not None and len(s) > len(best)):
            best, best_score = s, score
    if best is None:
        return "I don't know based on the provided documents."
    return best


def run_pipeline(index_docs, trace_id):
    """index_docs: list of (source_id, text) actually present in the index."""
    texts = [t for _, t in index_docs]
    doc_vecs, q_vec, _ = tfidf_vectors(texts)
    scored = sorted(
        ((cosine(q_vec, v), i) for i, v in enumerate(doc_vecs)),
        key=lambda x: -x[0],
    )
    pool = scored[:TOP_K_RETRIEVAL]
    candidates = []
    for rank, (score, i) in enumerate(pool, start=1):
        source_id, text = index_docs[i]
        candidates.append({
            "chunk_id": f"{source_id}#1",
            "source_id": source_id,
            "title": source_id,
            "rank": rank,
            "score": round(score, 4),
            "text": text,
            "text_sha256": hashlib.sha256(text.encode()).hexdigest(),
            "text_length": len(text),
            "selected_for_context": rank <= TOP_K_SELECTION,
        })
    selected = [c for c in candidates if c["selected_for_context"]]
    context_text = " ".join(c["text"] for c in selected)
    raw_answer = extractive_answer(context_text)
    trace = {
        "schema_version": "inferdoctor.rag.trace.v1",
        "trace_id": trace_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "case_id": "returns-window-001",
        "system": {"name": "mini-rag-harness"},
        "pipeline": {"name": "mini-rag", "version": "1"},
        "input": {"original_question": QUESTION, "language": "en"},
        "retrieval": {
            "query": QUESTION,
            "top_k_requested": TOP_K_RETRIEVAL,
            "candidates": candidates,
            "latency_ms": 1,
            "backend": "tfidf-cosine",
            "status": "ok",
        },
        "context_selection": {
            "selected_chunk_ids": [c["chunk_id"] for c in selected],
            "dropped_chunk_ids": [c["chunk_id"] for c in candidates if not c["selected_for_context"]],
            "drop_reasons": {},
            "context_text": context_text,
            "context_length_chars": len(context_text),
            "truncated": False,
        },
        "prompt": {
            "grounding_instruction_present": True,
            "citation_instruction_present": False,
            "refusal_instruction_present": True,
        },
        "generation": {
            "provider": "extractive-stub",
            "model": "extractive-stub-v1",
            "raw_answer": raw_answer,
            "streaming": False,
            "total_ms": 1,
            "status": "ok",
        },
        "postprocessing": {"final_answer": raw_answer, "transformations": [], "status": "ok"},
        "timings": {"total_ms": 2},
        "privacy": {
            "content_included": True,
            "redaction_applied": False,
            "private_data_present": False,
            "export_mode": "synthetic",
        },
    }
    return trace


def naive_eval(case, trace):
    """What a plain eval harness reports: answer fact coverage + recall. No location."""
    final = trace["postprocessing"]["final_answer"].lower()
    facts = case["required_facts"]
    hit = sum(
        1 for f in facts
        if all(term.lower() in final for term in f["match_terms"])
    )
    cand_sources = [c["source_id"] for c in trace["retrieval"]["candidates"]]
    return {
        "answer_fact_coverage": f"{hit}/{len(facts)}",
        "required_source_in_retrieval_pool": REQUIRED_SOURCE in cand_sources,
        "final_answer": trace["postprocessing"]["final_answer"],
    }


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    case = {
        "schema_version": "inferdoctor.rag.case.v1",
        "case_id": "returns-window-001",
        "question": QUESTION,
        "language": "en",
        "category": "retrieval-grounding",
        "why_bad": "Degraded runs answer without the 30-day return window fact.",
        "expected_answer": "The blue widget can be returned within 30 days of delivery.",
        "expected_sources": [
            {"source_id": REQUIRED_SOURCE, "title": "Blue widget returns", "required": True}
        ],
        "required_facts": [
            {"fact_id": "return-window", "description": "Answer states the 30-day return window.",
             "match_terms": ["30 days", "return"], "match_mode": "all_terms"}
        ],
        "forbidden_claims": [
            {"claim_id": "no-refund", "description": "Must not claim refunds are impossible.",
             "match_terms": ["no refunds", "cannot be returned"], "match_mode": "any_term"}
        ],
        "expected_behavior": "Answer only from the provided handbook sections.",
        "metadata": {"fixture": "heat-experiment"},
    }
    healthy = run_pipeline(DOCS, "trace-healthy")
    degraded_docs = [(s, t) for s, t in DOCS if s != REQUIRED_SOURCE]
    degraded = run_pipeline(degraded_docs, "trace-degraded-retrieval-missing-source")

    (out / "case.json").write_text(json.dumps(case, indent=2), encoding="utf-8")
    (out / "cases.jsonl").write_text(json.dumps(case) + "\n", encoding="utf-8")
    (out / "trace-healthy.json").write_text(json.dumps(healthy, indent=2), encoding="utf-8")
    (out / "trace-degraded-retrieval.json").write_text(json.dumps(degraded, indent=2), encoding="utf-8")
    for name, tr in (("before", healthy), ("after", degraded)):
        d = out / f"traces-{name}"
        d.mkdir(exist_ok=True)
        (d / f"{tr['trace_id']}.json").write_text(json.dumps(tr, indent=2), encoding="utf-8")
    metrics = {
        "healthy": naive_eval(case, healthy),
        "degraded_retrieval_missing_source": naive_eval(case, degraded),
    }
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
