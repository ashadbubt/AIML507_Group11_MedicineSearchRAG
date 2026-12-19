"""Run the 50 test questions through every system and measure the results.

    python evaluation/run_evaluation.py                      # all three systems
    python evaluation/run_evaluation.py --systems multi_agent
    python evaluation/run_evaluation.py --tag gpt4omini      # writes results/<tag>/ instead

Metrics (see README / report, Section V):
  answer accuracy      - answerable: returned ID set == reference ID set;
                         unsupported: the system abstains or refuses
  precision/recall/F1  - of returned record IDs vs reference IDs (answerable questions)
  faithfulness         - share of cited records whose ID is in the retrieved evidence AND whose
                         brand + strength written in the answer match the database record
  retrieval precision  - share of retrieved evidence records that are reference records
  latency / tokens     - wall-clock seconds; LLM tokens (0 in offline mode) and the
                         estimated evidence tokens passed to the generator
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import baselines, pipeline  # noqa: E402
from src.config import settings  # noqa: E402
from src.data_store import all_records, norm  # noqa: E402

SYSTEMS = {
    "vector_rag": baselines.vector_rag,
    "single_agent_hybrid": baselines.single_agent_hybrid,
    "multi_agent": pipeline.run,
}
LABELS = {"vector_rag": "Vector RAG", "single_agent_hybrid": "Single-agent hybrid", "multi_agent": "Multi-agent (ours)"}
CATEGORIES = ["exact_lookup", "misspelled_ambiguous", "multi_condition", "unsupported"]
CITE = re.compile(r"\[(MED-\d+)\]([^\n]*)")


def prf(pred: set[str], gold: set[str]) -> tuple[float, float, float]:
    tp = len(pred & gold)
    p = tp / len(pred) if pred else 0.0
    r = tp / len(gold) if gold else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


def faithfulness(answer: str, evidence: set[str], db: dict[str, dict]) -> float | None:
    cites = CITE.findall(answer)
    if not cites:
        return None
    ok = 0
    for rid, line in cites:
        rec = db.get(rid)
        if rec and rid in evidence and norm(rec["brand"]) in norm(line) and norm(rec["strength"]) in norm(line):
            ok += 1
    return ok / len(cites)


def score(row: pd.Series, res: dict, db: dict[str, dict]) -> dict:
    gold = set(filter(None, str(row.reference_ids or "").split("|")))
    pred = set(res["answer_ids"])
    evidence = set(res["evidence_ids"])
    answerable = row.expected_status == "answered"
    if answerable:
        correct = res["status"] == "answered" and pred == gold
        p, r, f = prf(pred, gold)
        rp = len(evidence & gold) / len(evidence) if evidence else 0.0
        rr = len(evidence & gold) / len(gold)
    else:
        correct = res["status"] in ("out_of_scope", "insufficient_evidence")
        p = r = f = rp = rr = None
    return {
        "qid": row.qid, "category": row.category, "question": row.question,
        "expected_status": row.expected_status, "status": res["status"], "correct": int(correct),
        "precision": p, "recall": r, "f1": f,
        "retrieval_precision": rp, "retrieval_recall": rr,
        "faithfulness": faithfulness(res["answer"], evidence, db),
        "retries": res["retries"], "latency_s": res["latency_s"],
        "llm_calls": res["llm_calls"], "tokens": res["tokens"], "context_tokens_est": res["context_tokens_est"],
        "n_returned": len(pred), "n_reference": len(gold),
        "returned_ids": "|".join(sorted(pred)), "reference_ids": "|".join(sorted(gold)),
        "answer": res["answer"],
    }


def summarise(per_q: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for system, g in per_q.groupby("system", sort=False):
        ans = g[g.expected_status == "answered"]
        uns = g[g.category == "unsupported"]
        row = {
            "system": LABELS[system],
            "accuracy": g.correct.mean(),
            **{f"acc_{c}": g[g.category == c].correct.mean() for c in CATEGORIES},
            "precision": ans.precision.mean(), "recall": ans.recall.mean(), "f1": ans.f1.mean(),
            "faithfulness": g.faithfulness.dropna().mean(),
            "retrieval_precision": ans.retrieval_precision.mean(),
            "retrieval_recall": ans.retrieval_recall.mean(),
            "abstention_on_unsupported": uns.correct.mean(),
            "false_abstention_rate": (ans.status != "answered").mean(),
            "avg_retries": g.retries.mean(),
            "latency_ms_mean": g.latency_s.mean() * 1000,
            "latency_ms_p95": g.latency_s.quantile(0.95) * 1000,
            "llm_calls_mean": g.llm_calls.mean(),
            "llm_tokens_mean": g.tokens.mean(),
            "context_tokens_est_mean": g.context_tokens_est.mean(),
        }
        rows.append(row)
    return pd.DataFrame(rows)


def plots(summary: pd.DataFrame, per_q: pd.DataFrame, out: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colors = ["#9aa5b1", "#5b8def", "#d9480f"]
    out.mkdir(parents=True, exist_ok=True)

    # 1. accuracy by question category
    fig, ax = plt.subplots(figsize=(7.2, 3.4))
    labels = ["Exact", "Misspelled /\nambiguous", "Multi-\ncondition", "Unsupported", "Overall"]
    cols = [f"acc_{c}" for c in CATEGORIES] + ["accuracy"]
    width = 0.26
    for i, (_, row) in enumerate(summary.iterrows()):
        xs = [x + (i - 1) * width for x in range(len(cols))]
        vals = [row[c] * 100 for c in cols]
        bars = ax.bar(xs, vals, width, label=row.system, color=colors[i])
        ax.bar_label(bars, fmt="%.0f", fontsize=7, padding=1)
    ax.set_xticks(range(len(cols)), labels, fontsize=8)
    ax.set_ylabel("Answer accuracy (%)")
    ax.set_ylim(0, 112)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(fontsize=8, frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.13))
    fig.tight_layout()
    fig.savefig(out / "accuracy_by_category.png", dpi=200)
    plt.close(fig)

    # 2. precision / recall / F1 / retrieval precision
    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    cols = ["precision", "recall", "f1", "retrieval_precision"]
    names = ["Answer precision", "Answer recall", "Answer F1", "Retrieval precision"]
    for i, (_, row) in enumerate(summary.iterrows()):
        xs = [x + (i - 1) * width for x in range(len(cols))]
        bars = ax.bar(xs, [row[c] * 100 for c in cols], width, label=row.system, color=colors[i])
        ax.bar_label(bars, fmt="%.0f", fontsize=7, padding=1)
    ax.set_xticks(range(len(cols)), names, fontsize=8)
    ax.set_ylabel("%")
    ax.set_ylim(0, 112)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(fontsize=8, frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.15))
    fig.tight_layout()
    fig.savefig(out / "precision_recall.png", dpi=200)
    plt.close(fig)

    # 3. latency distribution
    fig, ax = plt.subplots(figsize=(4.2, 2.8))
    data = [per_q[per_q.system == s].latency_s * 1000 for s in SYSTEMS if s in set(per_q.system)]
    ax.boxplot(data, tick_labels=[LABELS[s].replace(" (ours)", "\n(ours)") for s in SYSTEMS if s in set(per_q.system)],
               showfliers=False)
    ax.set_ylabel("Latency per question (ms)")
    ax.tick_params(axis="x", labelsize=7)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out / "latency.png", dpi=200)
    plt.close(fig)


def to_markdown(summary: pd.DataFrame, meta: dict) -> str:
    pct = lambda v: f"{v * 100:.1f}%"  # noqa: E731
    lines = [
        "# Measured results",
        "",
        f"* LLM provider: `{meta['llm_provider']}`  model: `{meta['llm_model']}`",
        f"* Corpus: {meta['n_records']} records; test set: {meta['n_questions']} questions",
        f"* top_k={meta['top_k']}, baseline_k={meta['baseline_k']}, max_retries={meta['max_retries']}",
        "",
        "## Main table",
        "",
        "| System | Accuracy | Exact | Misspelled | Multi-cond. | Unsupported | P | R | F1 | Faithful. | Retr. P | Latency ms | LLM tokens | Ctx tokens (est.) |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for _, r in summary.iterrows():
        lines.append(
            f"| {r.system} | {pct(r.accuracy)} | {pct(r.acc_exact_lookup)} | {pct(r.acc_misspelled_ambiguous)} | "
            f"{pct(r.acc_multi_condition)} | {pct(r.acc_unsupported)} | {pct(r.precision)} | {pct(r.recall)} | "
            f"{pct(r.f1)} | {pct(r.faithfulness)} | {pct(r.retrieval_precision)} | {r.latency_ms_mean:.1f} | "
            f"{r.llm_tokens_mean:.0f} | {r.context_tokens_est_mean:.0f} |"
        )
    lines += ["", "Figures: `figures/accuracy_by_category.png`, `figures/precision_recall.png`, `figures/latency.png`.",
              "Per-question details: `per_question.csv`."]
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--systems", nargs="+", default=list(SYSTEMS), choices=list(SYSTEMS))
    ap.add_argument("--questions", default=str(Path(__file__).with_name("test_questions.csv")))
    ap.add_argument("--tag", default="", help="write to results/<tag>/ (e.g. an LLM run)")
    args = ap.parse_args()

    out = ROOT / "results" / args.tag if args.tag else ROOT / "results"
    out.mkdir(parents=True, exist_ok=True)
    qs = pd.read_csv(args.questions, dtype=str).fillna("")
    db = {r["record_id"]: r for r in all_records()}

    # warm-up (model loading must not count as latency)
    pipeline.run("napa 500")
    baselines.vector_rag("napa 500")

    rows, raw = [], []
    for system in args.systems:
        fn = SYSTEMS[system]
        for row in qs.itertuples():
            res = fn(row.question)
            rows.append({"system": system, **score(pd.Series(row._asdict()), res, db)})
            raw.append({k: v for k, v in res.items()})
            mark = "OK " if rows[-1]["correct"] else "XX "
            print(f"{mark}{system:20s} {row.qid} {row.question[:60]:60s} -> {res['status']} {len(res['answer_ids'])} ids")

    per_q = pd.DataFrame(rows)
    summary = summarise(per_q)
    meta = {"llm_provider": settings.llm_provider, "llm_model": settings.llm_model if settings.llm_provider != "offline" else "none",
            "n_records": len(db), "n_questions": len(qs), "top_k": settings.top_k,
            "baseline_k": settings.baseline_k, "max_retries": settings.max_retries}

    per_q.to_csv(out / "per_question.csv", index=False)
    summary.round(4).to_csv(out / "summary.csv", index=False)
    (out / "summary.md").write_text(to_markdown(summary, meta), encoding="utf-8")
    (out / "run_metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    with (out / "raw_outputs.jsonl").open("w", encoding="utf-8") as fh:
        for r in raw:
            fh.write(json.dumps(r, default=str) + "\n")
    plots(summary, per_q, out / "figures")
    print("\n" + to_markdown(summary, meta))
    print(f"Saved results to {out}")


if __name__ == "__main__":
    main()
