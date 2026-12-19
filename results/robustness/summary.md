# Measured results

* LLM provider: `offline`  model: `none`
* Corpus: 317 records; test set: 20 questions
* top_k=10, baseline_k=5, max_retries=2

## Main table

| System | Accuracy | Exact | Misspelled | Multi-cond. | Unsupported | P | R | F1 | Faithful. | Retr. P | Latency ms | LLM tokens | Ctx tokens (est.) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Vector RAG | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 60.0% | 56.7% | 50.0% | 100.0% | 60.0% | 7.4 | 0 | 121 |
| Single-agent hybrid | 85.0% | 87.5% | 100.0% | 100.0% | 33.3% | 100.0% | 99.5% | 99.7% | 100.0% | 100.0% | 7.9 | 0 | 148 |
| Multi-agent (ours) | 80.0% | 87.5% | 50.0% | 80.0% | 100.0% | 76.5% | 76.5% | 76.5% | 100.0% | 49.1% | 15.7 | 0 | 389 |

Figures: `figures/accuracy_by_category.png`, `figures/precision_recall.png`, `figures/latency.png`.
Per-question details: `per_question.csv`.
