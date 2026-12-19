# Multi-Agent Hybrid RAG for Intelligent Medicine Search and Comparison

**AIML507 course project, Group11**

* **Md Mashiur Rahaman Mazumder** (ID: 2026-3-74-007)
* **Ashaduz Zaman Bhuiyan** (ID: 2026-3-74-011)

**Repository:** https://github.com/ashadbubt/AIML507_Group11_MedicineSearchRAG

**Paper we build on:** A. Asai et al., *Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection*, ICLR 2024. https://openreview.net/forum?id=hSyW5go0v8

You can ask questions about medicine products in natural language, with misspellings, multiple conditions or comparisons. The system answers only with database records it has verified, and every product it names carries a record ID. If the database has no evidence, it says so instead of guessing.

![Architecture](report/source/figures/architecture.png)

| Agent | Role | Self-RAG counterpart |
|---|---|---|
| 1. Query Analyzer ([src/agents/query_analyzer.py](src/agents/query_analyzer.py)) | Turns the question into criteria (intent, brand, generic, strength, form, company, excluded company). Spell-corrects names by fuzzy matching them to the database vocabulary. Flags out-of-scope questions. | *Retrieve* decision |
| 2. Retrieval Agent ([src/agents/retrieval_agent.py](src/agents/retrieval_agent.py)) | Combines an exact SQL filter with ChromaDB semantic search, merged by Reciprocal Rank Fusion. Changes strategy on each retry: strict → regrounded → broad. | adaptive retrieval |
| 3. Answer Generator ([src/agents/answer_generator.py](src/agents/answer_generator.py)) | Writes a draft answer that cites `[MED-xxxx]` for every product. | generation |
| 4. Evidence Verifier ([src/agents/evidence_verifier.py](src/agents/evidence_verifier.py)) | Checks every record field by field (ISREL) and every citation (ISSUP). Then accepts, triggers a corrective retry (at most 2), or abstains. | ISREL / ISSUP / ISUSE critique tokens |

The agents are orchestrated as a LangGraph state graph in [src/pipeline.py](src/pipeline.py). The two baselines are in [src/baselines.py](src/baselines.py).

---

## 1. Setup

Tested on Windows 11 with Python 3.14, CPU only. Python ≥ 3.10 on Linux or macOS should also work.

```bash
git clone https://github.com/ashadbubt/AIML507_Group11_MedicineSearchRAG.git
cd AIML507_Group11_MedicineSearchRAG

python -m venv .venv
# Windows:  .venv\Scripts\activate        Linux/macOS:  source .venv/bin/activate

# optional, smaller CPU-only PyTorch:
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt

cp .env.example .env      # Windows: copy .env.example .env
```

The default `.env` works as it is:

* `LLM_PROVIDER=offline` (no API key needed)
* SQLite database (no database server needed)

The first run downloads the `all-MiniLM-L6-v2` embedding model (~90 MB) from Hugging Face.

### Optional: use an LLM for the agents

Set the LLM variables in `.env`. Examples:

| Provider | Settings |
|---|---|
| OpenAI | `LLM_PROVIDER=openai`, `LLM_MODEL=gpt-4o-mini`, `OPENAI_API_KEY=...` |
| Ollama (local, free) | `LLM_PROVIDER=openai`, `OPENAI_BASE_URL=http://localhost:11434/v1`, `LLM_MODEL=llama3.1` |
| Anthropic | `LLM_PROVIDER=anthropic`, `LLM_MODEL=<model id>`, `ANTHROPIC_API_KEY=...` |

In LLM mode, the Query Analyzer and the Answer Generator each use their own prompt. The verifier always runs its deterministic checks.

### Optional: MySQL instead of SQLite

See [data/README.md](data/README.md) and [data/mysql_schema.sql](data/mysql_schema.sql). Set
`DB_URL=mysql+pymysql://user:password@localhost:3306/medicine_db` in `.env`.

## 2. Run

```bash
# 1. Build the SQL table and the ChromaDB index from data/medicines_sample.csv (~10 s)
python -m src.ingest

# 2. Ask a question from the terminal (add --trace to see every agent step)
python -m src.cli "Find products matching Napa 500, but from another company."
python -m src.cli --trace "napaa 500"
python -m src.cli --system single_agent_hybrid "napaa 500"     # compare with a baseline

# 3. Web demo (shows the answer, the verified records and the full agent trace)
streamlit run src/app.py

# 4. Regenerate the sample outputs in demo/
python demo/run_demo.py
```

## 3. Evaluation

```bash
# Main test set: 50 questions x 3 systems -> results/
python evaluation/run_evaluation.py

# Held-out stress test: 20 informal questions -> results/robustness/
python evaluation/run_evaluation.py --questions evaluation/robustness_questions.csv --tag robustness

# Ablation without corrective retries (Linux/macOS syntax; on Windows PowerShell set $env:MAX_RETRIES=0 first)
MAX_RETRIES=0 python evaluation/run_evaluation.py --systems multi_agent --tag ablation_no_retry
MAX_RETRIES=0 python evaluation/run_evaluation.py --systems multi_agent --tag ablation_no_retry_robustness \
    --questions evaluation/robustness_questions.csv
```

Each run writes these files:

* `summary.csv` and `summary.md`: one row per system
* `per_question.csv`: every question, with its score, the returned IDs and the answer
* `raw_outputs.jsonl`: full system outputs
* `figures/*.png`

**Test questions:** [evaluation/test_questions.csv](evaluation/test_questions.csv) has the columns `qid, category, question, expected_status, reference_ids, reference_answer`.

* 15 exact lookups, 15 misspelled or ambiguous, 15 multi-condition, 5 unsupported.
* Reference answers come from plain pandas filters in [evaluation/build_test_questions.py](evaluation/build_test_questions.py), independent of the system code.
* The 20 stress questions in [evaluation/robustness_questions.csv](evaluation/robustness_questions.csv) were written before the system was run on them, and the system was **not** tuned on them afterwards.

**Metrics** (defined in [evaluation/run_evaluation.py](evaluation/run_evaluation.py)):

* **Answer accuracy.** Answerable questions: the returned ID set must equal the reference set exactly. Unsupported questions: the system must refuse or abstain.
* **Precision, recall and F1** of the returned IDs.
* **Faithfulness.** Each cited ID must be in the retrieved evidence, and the brand and strength written next to it must match the database.
* **Retrieval precision.**
* **Latency.**
* **LLM tokens and estimated evidence tokens.**

### Measured results (offline mode, sample corpus of 317 records; latency varies slightly between runs)

**Main test set (n = 50)**

| System | Accuracy | Exact | Misspelled | Multi-cond. | Unsupported | F1 | Faithful. | Retr. P | Latency ms |
|---|---|---|---|---|---|---|---|---|---|
| Vector RAG | 0% | 0% | 0% | 0% | 0% | 38.1% | 100% | 35.1% | 7.3 |
| Single-agent hybrid | 90% | 100% | 80% | 100% | 60% | 96.7% | 100% | 96.4% | 7.9 |
| **Multi-agent (ours)** | **100%** | 100% | 100% | 100% | 100% | 100% | 100% | 32.4% | 12.1 |

**Held-out stress test (n = 20)**

| System | Accuracy | Refused unsupported | False abstentions |
|---|---|---|---|
| Vector RAG | 0% | 0% | 0% |
| Single-agent hybrid | **85%** | 33% | 0% |
| Multi-agent (ours) | 80% | **100%** | 24% |

**How to read these results:**

* **The main-set 100% is optimistic.** The rule-based analyzer and the question templates were written by the same people.
* **The stress test shows the real trade-off.** Our system refuses every unsupported question. However, it also abstains on 4 of the 17 answerable stress questions, because informal words such as "got", "kids" or "potassium" cannot be matched to the database.
* **Corrective retries did not change accuracy on these sets** (see `results/ablation_*`).
* **Retrieval precision is low by design.** The retriever over-fetches and the verifier filters.
* **Faithfulness is trivially 100% in offline mode.** Template answers copy the fields verbatim.
* **LLM token counts are 0** because all results were measured in offline mode.

The report discusses all of these points in detail.

## 4. Sample input and output

The input questions are in [demo/sample_inputs.txt](demo/sample_inputs.txt). The outputs are in [demo/sample_outputs.md](demo/sample_outputs.md), with the full agent traces in [demo/sample_outputs.json](demo/sample_outputs.json).

```text
$ python -m src.cli "Find products matching Napa 500, but from another company."
Found 10 matching record(s):
- [MED-0002] Ace | Paracetamol 500 mg Tablet | Square Pharmaceuticals
- [MED-0265] Bevud | Paracetamol 500 mg Tablet | Padma Pharmaceuticals
...
Source: product database records only. This is not clinical or substitution advice.

$ python -m src.cli "Napa 650"
Insufficient evidence: no retrieved record satisfies the criteria (mismatched fields: brand, strength; ...).
[multi_agent] status=insufficient_evidence retries=2
```

## 5. Repository structure

```text
README.md, requirements.txt, .env.example, .gitignore
src/                      agents, retrieval and pipeline code
  agents/                 query_analyzer, retrieval_agent, answer_generator, evidence_verifier
  pipeline.py             LangGraph orchestration (proposed system)
  baselines.py            conventional vector RAG, single-agent hybrid RAG
  data_store.py           SQL store (SQLite / MySQL)
  vector_store.py         ChromaDB + all-MiniLM-L6-v2
  ingest.py, cli.py, app.py (Streamlit), config.py, llm.py, schema.py
data/                     sample data (317 records), generator, MySQL schema, instructions for real data
evaluation/               test_questions.csv, robustness_questions.csv, run_evaluation.py, question builders
results/                  measured results: summary tables, per-question CSVs, raw outputs, figures
demo/                     sample inputs and outputs
report/                   Group11_Report.pdf  (+ source/: Word file, build script, figures)
slides/                   Group11_Slides.pdf, Group11_Slides.pptx (+ source/: build script)
scripts/                  set_group_number.py
```

## 6. Data and ethics

* The sample corpus is synthetic. Apart from 5 well-known anchor brands, all brand and company names are fictional (see [data/README.md](data/README.md)).
* There is no dosage, price or side-effect data. **The system does not give clinical advice or substitution recommendations.**
* No API keys, passwords or private data are committed. `.env` is git-ignored.

## 7. Rebuilding the report and slides

```bash
python report/source/make_architecture_figure.py
python report/source/build_report.py       # -> report/source/Group11_Report.docx
python slides/source/build_slides.py       # -> slides/Group11_Slides.pptx
# PDF export on Windows with MS Office installed:
powershell -ExecutionPolicy Bypass -File report/source/docx_to_pdf.ps1
powershell -ExecutionPolicy Bypass -File slides/source/pptx_to_pdf.ps1
```

To replace the `Group11` placeholder with your group number, run `python scripts/set_group_number.py NN`, then rebuild the report and slides.


