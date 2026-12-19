# Measured results

* LLM provider: `offline`  model: `none`
* Corpus: 317 records; test set: 20 questions
* top_k=10, baseline_k=5, max_retries=0

## Main table

| System | Accuracy | Exact | Misspelled | Multi-cond. | Unsupported | P | R | F1 | Faithful. | Retr. P | Latency ms | LLM tokens | Ctx tokens (est.) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Multi-agent (ours) | 80.0% | 87.5% | 50.0% | 80.0% | 100.0% | 76.5% | 76.5% | 76.5% | 100.0% | 56.1% | 9.9 | 0 | 231 |

Figures: `figures/accuracy_by_category.png`, `figures/precision_recall.png`, `figures/latency.png`.
Per-question details: `per_question.csv`.
