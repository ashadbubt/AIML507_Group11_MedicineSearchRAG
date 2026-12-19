# Measured results

* LLM provider: `offline`  model: `none`
* Corpus: 317 records; test set: 50 questions
* top_k=10, baseline_k=5, max_retries=0

## Main table

| System | Accuracy | Exact | Misspelled | Multi-cond. | Unsupported | P | R | F1 | Faithful. | Retr. P | Latency ms | LLM tokens | Ctx tokens (est.) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Multi-agent (ours) | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 32.4% | 9.5 | 0 | 230 |

Figures: `figures/accuracy_by_category.png`, `figures/precision_recall.png`, `figures/latency.png`.
Per-question details: `per_question.csv`.
