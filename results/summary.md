# Measured results

* LLM provider: `offline`  model: `none`
* Corpus: 317 records; test set: 50 questions
* top_k=10, baseline_k=5, max_retries=2

## Main table

| System | Accuracy | Exact | Misspelled | Multi-cond. | Unsupported | P | R | F1 | Faithful. | Retr. P | Latency ms | LLM tokens | Ctx tokens (est.) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Vector RAG | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 35.1% | 69.9% | 38.1% | 100.0% | 35.1% | 7.3 | 0 | 122 |
| Single-agent hybrid | 90.0% | 100.0% | 80.0% | 100.0% | 60.0% | 96.4% | 99.4% | 96.7% | 100.0% | 96.4% | 7.9 | 0 | 98 |
| Multi-agent (ours) | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 32.4% | 12.1 | 0 | 249 |

Figures: `figures/accuracy_by_category.png`, `figures/precision_recall.png`, `figures/latency.png`.
Per-question details: `per_question.csv`.
