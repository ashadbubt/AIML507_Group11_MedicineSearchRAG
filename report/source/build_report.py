"""Build the IEEE conference-format report (Word) from the measured results.

    python report/source/build_report.py [--group 07]

Writes report/source/Group11_Report.docx. Convert to PDF with Word
(File > Save as PDF) or, on Windows with Word installed:
    powershell -File report/source/docx_to_pdf.ps1
All numbers in the text and tables are read from results/ so the report always
matches the committed measurements.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from docx import Document  # noqa: E402
from docx.enum.section import WD_SECTION  # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Inches, Pt, RGBColor  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FIG = HERE / "figures"
RES = ROOT / "results"
FONT = "Times New Roman"

# ----------------------------------------------------------------------------- data
main = pd.read_csv(RES / "summary.csv").set_index("system")
rob = pd.read_csv(RES / "robustness" / "summary.csv").set_index("system")
abl = pd.read_csv(RES / "ablation_no_retry" / "summary.csv").set_index("system")
abl_r = pd.read_csv(RES / "ablation_no_retry_robustness" / "summary.csv").set_index("system")
perq_r = pd.read_csv(RES / "robustness" / "per_question.csv")
data = pd.read_csv(ROOT / "data" / "medicines_sample.csv")
V, S, M = "Vector RAG", "Single-agent hybrid", "Multi-agent (ours)"


def pct(x: float) -> str:
    return f"{x * 100:.1f}%"


def p0(x: float) -> str:
    return f"{x * 100:.0f}%"


# ----------------------------------------------------------------------------- figures (column width)
def make_figures() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"], "font.size": 7})
    colors = {V: "#9aa5b1", S: "#5b8def", M: "#d9480f"}
    cats = ["acc_exact_lookup", "acc_misspelled_ambiguous", "acc_multi_condition", "acc_unsupported", "accuracy"]
    names = ["Exact", "Missp.", "Multi", "Unsup.", "All"]
    fig, axes = plt.subplots(1, 2, figsize=(3.45, 1.9), sharey=True, gridspec_kw={"wspace": 0.08})
    for ax, (df, title) in zip(axes, [(main, "Main test set (n=50)"), (rob, "Stress test (n=20)")]):
        w = 0.27
        for i, sysname in enumerate([V, S, M]):
            xs = [x + (i - 1) * w for x in range(len(cats))]
            ax.bar(xs, [df.loc[sysname, c] * 100 for c in cats], w, color=colors[sysname], label=sysname)
        ax.set_xticks(range(len(cats)), names, fontsize=6)
        ax.set_title(title, fontsize=6.8)
        ax.set_ylim(0, 105)
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(axis="y", labelsize=6)
    axes[0].set_ylabel("Answer accuracy (%)", fontsize=6.5)
    axes[0].legend(fontsize=5.4, frameon=False, ncol=3, loc="upper left", bbox_to_anchor=(0.0, 1.32))
    fig.subplots_adjust(left=0.12, right=0.99, top=0.78, bottom=0.2)
    fig.savefig(FIG / "accuracy_by_category_column.png", dpi=300)
    plt.close(fig)

    # Fig. 3: answer precision/recall vs retrieval precision, and latency
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(3.45, 1.75), gridspec_kw={"width_ratios": [2.1, 1], "wspace": 0.45})
    cols = ["precision", "recall", "retrieval_precision", "retrieval_recall"]
    labels = ["Ans. P", "Ans. R", "Retr. P", "Retr. R"]
    w = 0.27
    for i, sysname in enumerate([V, S, M]):
        xs = [x + (i - 1) * w for x in range(len(cols))]
        a1.bar(xs, [main.loc[sysname, c] * 100 for c in cols], w, color=colors[sysname], label=sysname)
    a1.set_xticks(range(len(cols)), labels, fontsize=6)
    a1.set_ylabel("%", fontsize=6.5)
    a1.set_ylim(0, 105)
    a1.tick_params(axis="y", labelsize=6)
    a1.legend(fontsize=5.2, frameon=False, ncol=3, loc="upper left", bbox_to_anchor=(-0.05, 1.3))
    lat = [main.loc[n, "latency_ms_mean"] for n in (V, S, M)]
    a2.bar(range(3), lat, color=[colors[n] for n in (V, S, M)])
    a2.set_xticks(range(3), ["Vec.", "Single", "Ours"], fontsize=6)
    a2.set_ylabel("Mean latency (ms)", fontsize=6.5)
    a2.tick_params(axis="y", labelsize=6)
    for ax in (a1, a2):
        ax.spines[["top", "right"]].set_visible(False)
    fig.subplots_adjust(left=0.1, right=0.98, top=0.8, bottom=0.14)
    fig.savefig(FIG / "precision_latency_column.png", dpi=300)
    plt.close(fig)


# ----------------------------------------------------------------------------- docx helpers
def set_cols(section, num: int, space_in: float = 0.25) -> None:
    sect_pr = section._sectPr
    cols = sect_pr.find(qn("w:cols"))
    if cols is None:
        cols = OxmlElement("w:cols")
        sect_pr.append(cols)
    cols.set(qn("w:num"), str(num))
    cols.set(qn("w:space"), str(int(space_in * 1440)))


def style_doc(doc: Document) -> None:
    st = doc.styles["Normal"]
    st.font.name = FONT
    st.font.size = Pt(10)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    pf = st.paragraph_format
    pf.space_after = Pt(0)
    pf.space_before = Pt(0)
    pf.line_spacing = 1.0
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    sec.top_margin, sec.bottom_margin = Inches(0.75), Inches(1.0)
    sec.left_margin = sec.right_margin = Inches(0.625)


def para(doc, text: str = "", size: float = 10, bold=False, italic=False, align="justify",
         indent=True, after: float = 0, before: float = 0):
    p = doc.add_paragraph()
    p.alignment = {"justify": WD_ALIGN_PARAGRAPH.JUSTIFY, "center": WD_ALIGN_PARAGRAPH.CENTER,
                   "left": WD_ALIGN_PARAGRAPH.LEFT}[align]
    p.paragraph_format.first_line_indent = Inches(0.14) if indent else None
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.space_before = Pt(before)
    if text:
        add_runs(p, text, size, bold, italic)
    return p


def add_runs(p, text: str, size: float = 10, bold=False, italic=False) -> None:
    """Supports **bold** and *italic* inline markup."""
    import re

    for chunk in re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*)", text):
        if not chunk:
            continue
        b, i, t = bold, italic, chunk
        if chunk.startswith("**"):
            b, t = True, chunk[2:-2]
        elif chunk.startswith("*"):
            i, t = True, chunk[1:-1]
        r = p.add_run(t)
        r.font.size = Pt(size)
        r.font.name = FONT
        r.bold, r.italic = b, i


def heading(doc, text: str) -> None:
    p = para(doc, "", align="center", indent=False, before=8, after=4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text.upper())
    r.font.size = Pt(10)
    r.font.name = FONT
    r.font.small_caps = True


def subheading(doc, text: str) -> None:
    p = para(doc, "", align="left", indent=False, before=4, after=2)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.italic = True
    r.font.size = Pt(10)
    r.font.name = FONT


def bullet(doc, text: str) -> None:
    p = para(doc, "", indent=False)
    p.paragraph_format.left_indent = Inches(0.18)
    p.paragraph_format.first_line_indent = Inches(-0.12)
    add_runs(p, "• " + text)


def caption(doc, text: str, table=False) -> None:
    p = para(doc, "", align="center", indent=False, before=4 if table else 2, after=2 if table else 6)
    r = p.add_run(text)
    r.font.size = Pt(8)
    r.font.name = FONT
    if table:
        r.font.small_caps = True
        p.paragraph_format.keep_with_next = True


def table(doc, header: list[str], rows: list[list[str]], widths: list[float], size: float = 7.5) -> None:
    t = doc.add_table(rows=1, cols=len(header))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.style = "Table Grid"
    for i, h in enumerate(header):
        cell = t.rows[0].cells[i]
        cell.text = ""
        add_runs(cell.paragraphs[0], h, size, bold=True)
        cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            add_runs(cells[i].paragraphs[0], v, size)
            cells[i].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT if i == 0 else WD_ALIGN_PARAGRAPH.CENTER
    for ri, row in enumerate(t.rows):
        for i, w in enumerate(widths):
            row.cells[i].width = Inches(w)
            if ri < len(t.rows) - 1:
                for cp in row.cells[i].paragraphs:
                    cp.paragraph_format.keep_with_next = True
    para(doc, "", indent=False, after=2)


def code_block(doc, lines: list[str]) -> None:
    t = doc.add_table(rows=1, cols=1)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = t.rows[0].cells[0]
    cell.width = Inches(3.35)
    for j, line in enumerate(lines):
        cp = cell.paragraphs[0] if j == 0 else cell.add_paragraph()
        cp.paragraph_format.keep_with_next = j < len(lines) - 1
        r = cp.add_run(line)
        r.font.name = "Consolas"
        r.font.size = Pt(6.8)
        r._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
    para(doc, "", indent=False, after=2)


def picture(doc, path: Path, width_in: float) -> None:
    p = para(doc, "", align="center", indent=False, before=2)
    p.add_run().add_picture(str(path), width=Inches(width_in))


# ----------------------------------------------------------------------------- content
def build(group: str) -> Path:
    make_figures()
    doc = Document()
    style_doc(doc)

    # ---------------- title block (single column)
    p = para(doc, "", align="center", indent=False, after=6)
    r = p.add_run("Multi-Agent Hybrid Retrieval-Augmented Generation for Intelligent Medicine Search and Comparison")
    r.font.size, r.font.name = Pt(22), FONT
    authors = [("Md Mashiur Rahaman Mazumder", "ID: 2026-3-74-007"), ("Ashaduz Zaman Bhuiyan", "ID: 2026-3-74-011")]
    t = doc.add_table(rows=1, cols=2)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for cell, (name, sid) in zip(t.rows[0].cells, authors):
        cell.text = ""
        for j, line in enumerate([name, sid, "Dept. of Computer Science and Engineering", "East West University, Dhaka, Bangladesh"]):
            pp = cell.paragraphs[0] if j == 0 else cell.add_paragraph()
            pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            add_runs(pp, line, 10 if j == 0 else 9, italic=j >= 2)
    para(doc, f"AIML507 course project — {group}", 9, italic=True, align="center", indent=False,
         before=4, after=4)
    picture(doc, FIG / "architecture.png", 6.4)
    caption(doc, "Fig. 1.  Proposed architecture: four collaborating agents. The Evidence Verifier checks every "
                 "record and citation; if nothing is supported it sends feedback to the Retrieval Agent "
                 "(corrective retrieval, at most two retries) and otherwise abstains.")

    sec = doc.add_section(WD_SECTION.CONTINUOUS)
    set_cols(sec, 2)

    # ---------------- abstract
    m, s, v = main.loc[M], main.loc[S], main.loc[V]
    rm, rs = rob.loc[M], rob.loc[S]
    n_false_abs = int(((perq_r.system == "multi_agent") & (perq_r.expected_status == "answered")
                       & (perq_r.status != "answered")).sum())
    p = para(doc, "", indent=False, after=4)
    add_runs(p, "Abstract—", 9, bold=True, italic=True)
    add_runs(p, (
        "Natural-language search over a pharmacy product catalogue is difficult: users misspell brand and generic "
        "names, combine several conditions (generic, strength, dosage form, manufacturer) and compare products by "
        "hand. Inspired by Self-RAG, which trains a language model to retrieve on demand and to critique its own "
        "output with reflection tokens, we build a multi-agent hybrid retrieval-augmented generation (RAG) system "
        "that needs no special training. A Query Analyzer grounds the question in the database vocabulary, a "
        "Retrieval Agent fuses exact SQL filtering with dense retrieval in ChromaDB, an Answer Generator cites a "
        "record ID for every claim, and an Evidence Verifier checks relevance and support field by field, triggering "
        "corrective retrieval or abstaining. On a "
        f"{len(data)}-record sample corpus and a 50-question test set the system reached {p0(m.accuracy)} strict answer "
        f"accuracy, against {p0(s.accuracy)} for a single-agent hybrid baseline and {p0(v.accuracy)} for conventional "
        f"vector RAG, and was the only system that refused all unsupported questions. On a 20-question stress test "
        f"that was not used during development its accuracy fell to {p0(rm.accuracy)} (single-agent: "
        f"{p0(rs.accuracy)}) because the verifier abstained on {n_false_abs} valid but informally phrased questions. "
        "We report this precision–coverage trade-off and the limits of our offline evaluation."), 9, bold=True)
    p = para(doc, "", indent=False, after=6)
    add_runs(p, "Index Terms—", 9, bold=True, italic=True)
    add_runs(p, "retrieval-augmented generation, multi-agent systems, hybrid retrieval, self-reflection, "
                "medicine search, evidence verification", 9, bold=True)

    # ---------------- I. Introduction
    heading(doc, "I. Introduction")
    para(doc, "Pharmacies and distributors in Bangladesh keep tens of thousands of medicine products in relational "
              "databases. Our own catalogue holds about 35,000 records, each describing a brand, its generic "
              "(active ingredient), strength, dosage form and manufacturer. Staff and customers query it with short, "
              "noisy text such as “napaa 500” or “same as Seclo but not from Square”. Keyword search "
              "fails on misspellings, plain vector search ignores hard constraints such as strength, and comparing "
              "equivalent products across manufacturers is still done manually.")
    para(doc, "Large language models (LLMs) with retrieval-augmented generation (RAG) [1] can accept such questions, "
              "but a conventional retrieve-then-generate pipeline returns plausible neighbours rather than products "
              "that actually satisfy every condition, and it answers even when the database has no evidence. "
              "Self-RAG [2] addresses both problems by learning when to retrieve and by critiquing its own output with "
              "reflection tokens, but it requires training a special model.")
    para(doc, "We adapt the ideas of Self-RAG to a setting where training is not possible. Our contributions are:")
    bullet(doc, "a four-agent architecture (Fig. 1) that replaces learned reflection tokens with explicit, auditable "
                "relevance and support checks against structured records;")
    bullet(doc, "a hybrid retriever that fuses exact SQL filtering and dense retrieval with reciprocal rank fusion, "
                "plus fuzzy grounding of misspelled names and a corrective-retrieval loop;")
    bullet(doc, "an evaluation with 50 test questions and 20 held-out stress questions against two baselines, "
                "measuring accuracy, faithfulness, retrieval precision, latency and token usage;")
    bullet(doc, "an open, runnable implementation with sample data, so every number in this paper can be reproduced.")

    # ---------------- II. Related work
    heading(doc, "II. Related Work")
    para(doc, "*Retrieval-augmented generation.* Lewis et al. [1] combine a dense retriever with a generator so that "
              "answers are conditioned on retrieved passages; Gao et al. [11] survey later variants. Most pipelines "
              "retrieve a fixed number of passages for every query and do not check whether the answer is supported.")
    para(doc, "*Self-reflective and corrective RAG.* Self-RAG [2] trains a model to emit a *Retrieve* token and three "
              "critique tokens—ISREL (is the passage relevant), ISSUP (is the output supported) and ISUSE (is it "
              "useful)—and uses them to select the best output. Corrective RAG [3] adds a lightweight evaluator "
              "that triggers new retrieval when the retrieved documents are judged poor. We keep the reflection "
              "structure but implement it with separate agents and deterministic checks.")
    para(doc, "*Hybrid retrieval and agents.* Reciprocal rank fusion (RRF) [4] is a simple, robust way to merge "
              "rankings from different retrievers. Sentence-BERT [5] and MiniLM [6] provide compact sentence "
              "embeddings suitable for CPU deployment. Tool-using and multi-agent LLM frameworks such as ReAct [9] "
              "and AutoGen [7] split a task among specialised roles; we use LangGraph [10] to express our agents as "
              "a state graph. RAGAS [8] motivates our faithfulness metric.")

    # ---------------- III. Method
    heading(doc, "III. Proposed System")
    subheading(doc, "A. Problem Formulation")
    para(doc, "Let *R* be the set of product records, each with fields brand, generic, strength, form and company. "
              "A question *q* is mapped to criteria *c* = (intent, *B*, *g*, *s*, *f*, *m*, *m\u0304*, *U*): a set of "
              "brands *B*, a generic *g*, a strength *s*, a form *f*, a required manufacturer *m*, an excluded "
              "manufacturer *m\u0304* and a set *U* of terms that could not be matched to the database. A record "
              "satisfies the criteria, sat(*r*, *c*), when every specified field matches. The ideal answer is the "
              "set *A*\u2217 = {*r* \u2208 *R* : sat(*r*, *c*)}, each element cited by its record ID, or an "
              "explicit abstention when *A*\u2217 is empty or the question asks for information that *R* does not "
              "contain. The system therefore has to (i) recover *c* from noisy text, (ii) retrieve a candidate set "
              "that covers *A*\u2217, and (iii) remove every candidate outside *A*\u2217 before answering.")
    subheading(doc, "B. Data and Ingestion")
    para(doc, f"Each product record has six fields: record ID, brand, generic, strength, form and company. Records are "
              "exported from MySQL, cleaned, and stored twice: in a SQL table (SQLite by default, MySQL optional) for "
              "exact filtering, and in ChromaDB as one text chunk per record (“Brand: Napa | Generic: "
              "Paracetamol | Strength: 500 mg | Form: Tablet | Company: Beximco Pharmaceuticals”) embedded with "
              "all-MiniLM-L6-v2 [6]. The record ID is kept as the unit of evidence that every answer must cite.")
    subheading(doc, "C. Agent 1: Query Analyzer")
    para(doc, "The analyzer converts the question into criteria: intent (lookup, alternatives, compare or out of "
              "scope), brands, generic, strength, form, company and an excluded company. With an LLM configured, the "
              "LLM proposes these fields as JSON under its own prompt; in offline mode a rule-based parser does it. In "
              "both modes every value is *grounded* against the distinct values in the database with the RapidFuzz "
              "similarity ratio (threshold 85), which corrects misspellings such as “montelucast” "
              "→ Montelukast. Terms that cannot be grounded are kept as *unresolved* instead of being dropped. "
              "Questions about dosage, side effects, interactions, price or clinical advice are labelled out of "
              "scope, because the database cannot support them.")
    subheading(doc, "D. Agent 2: Retrieval Agent")
    para(doc, "The retrieval agent runs an exact SQL query built from the grounded criteria and a semantic top-k "
              "(k = 10) search in ChromaDB, then merges both lists with RRF [4] (constant 60), ranking exact matches "
              "first. For an *alternatives* question (“Find products matching Napa 500, but from another "
              "company”) it first resolves the reference product, copies its generic, strength and form, and "
              "excludes its manufacturer. Mirroring Self-RAG’s adaptive retrieval, the strategy changes on each "
              "attempt: *strict* (all criteria, original question), *regrounded* (unresolved terms re-grounded with a "
              "looser threshold of 70 and a query rewritten from the criteria) and *broad* (strength and form dropped "
              "from SQL, semantic k doubled).")
    subheading(doc, "E. Agent 3: Answer Generator")
    para(doc, "The generator writes a draft in which each product appears on its own line in a fixed format, "
              "“[MED-0001] Napa | Paracetamol 500 mg Tablet | Beximco Pharmaceuticals”, followed by a notice "
              "that the answer is not clinical advice. With an LLM it is instructed to use only the evidence; offline "
              "it lists the retrieved evidence and leaves relevance judgements to the verifier.")
    subheading(doc, "F. Agent 4: Evidence Verifier")
    para(doc, "Table I shows how the verifier stands in for Self-RAG’s critique tokens. For ISREL it checks "
              "every retrieved record field by field against the criteria (brand, generic, strength prefix—so "
              "“5 mg” matches “5 mg/5 ml” but not “50 mg”—form, company, excluded "
              "company), and requires each unresolved term to resemble the record’s brand or generic. For ISSUP "
              "it checks that every cited ID exists in the evidence and that the brand and strength written next to "
              "it match the database. If at least one record passes, the final answer is built from the verified "
              "records only. Otherwise it returns feedback and the graph loops back to retrieval, at most twice, "
              "before answering “insufficient evidence”.")
    caption(doc, "Table I\nFrom Self-RAG to the proposed system", table=True)
    table(doc, ["Self-RAG [2]", "Proposed system"], [
        ["Retrieve token (on demand)", "Analyzer: out-of-scope questions skip retrieval"],
        ["ISREL (passage relevant?)", "Verifier: field-by-field record check"],
        ["ISSUP (output supported?)", "Verifier: cited ID and brand/strength check"],
        ["ISUSE (output useful?)", "≥1 verified record, else retry or abstain"],
        ["Trained critic LM", "Existing LLM (or rules) with separate agent prompts"],
    ], [1.45, 1.95])
    subheading(doc, "G. Orchestration")
    para(doc, "The agents are nodes of a LangGraph state graph (Algorithm 1). The shared state holds the question, "
              "the criteria, the attempt counter, the candidates, the draft and the verdict, and every node appends "
              "to a trace that the user interface shows, so each decision can be audited after the fact.")
    caption(doc, "Algorithm 1\nMulti-agent hybrid RAG", table=True)
    code_block(doc, [
        "in: question q   out: cited records or abstention",
        "c <- QueryAnalyzer(q)          # grounded criteria",
        "if c.intent = out_of_scope: return refusal",
        "for t = 0, 1, 2:                # max. 2 retries",
        "    strategy <- [strict, regrounded, broad][t]",
        "    if t > 0: reground(c.U, 70)",
        "    S <- SQL(c); V <- Chroma(q, c, k)",
        "    C <- RRF(S, V)             # SQL hits first",
        "    d <- Generator(q, c, C)    # cites [ID]",
        "    A <- {r in C : ISREL(r, c)};  check ISSUP(d, C)",
        "    if A != {}: return Render(A)",
        "return insufficient evidence",
    ])

    # ---------------- IV. Experimental setup
    heading(doc, "IV. Experimental Setup")
    subheading(doc, "A. Corpus")
    para(doc, f"Our 35k-record catalogue is private, so all experiments use a reproducible sample corpus with the "
              f"same schema: {len(data)} records, {data.brand.nunique()} brands, {data.generic.nunique()} generics, "
              f"{data.form.nunique()} dosage forms and {data.company.nunique()} manufacturers. Five well-known "
              "brands (e.g., Napa, Seclo) are included so the proposal examples work; all other brand and company "
              "names are fictional and generated with a fixed seed.")
    subheading(doc, "B. Test Questions")
    para(doc, "Following the proposal, the main test set has 50 questions: 15 exact lookups, 15 misspelled or "
              "ambiguous questions, 15 multi-condition comparisons (alternatives from another company, “other "
              "than X”, pairwise comparisons, company-specific products) and 5 unsupported questions (dosage, "
              "side effects, clinical preference, and two products that do not exist). Questions are generated from "
              "templates, and reference answers (sets of record IDs) are computed by plain pandas filters, "
              "independently of the system code. Because the offline analyzer and these templates were written by "
              "the same authors, we also wrote a *stress test* of 20 informally phrased questions (e.g., “got any "
              "napa tabs?”, “I need something like Seclo but not made by Square”) before running the "
              "system on them, and did not tune the system afterwards.")
    subheading(doc, "C. Baselines")
    para(doc, "*Conventional vector RAG*: embed the question, take the top-5 ChromaDB records, generate. "
              "*Single-agent hybrid RAG*: one pass of the same analyzer and hybrid retriever, answering with the SQL "
              "matches if any (up to 10) or else the top-5 semantic records, with no verifier and no retries. "
              "*Proposed*: the full four-agent graph with at most two retries.")
    subheading(doc, "D. Metrics")
    para(doc, "*Answer accuracy*: for answerable questions, the set of returned record IDs must equal the reference "
              "set exactly; for unsupported questions the system must refuse or abstain. *Precision, recall, F1* of the "
              "returned IDs. *Faithfulness*: share of cited records whose ID is in the retrieved evidence and whose "
              "brand and strength, as written in the answer, match the database (a claim-level check in the spirit "
              "of RAGAS [8]). *Retrieval precision*: share of retrieved evidence records that are in the reference "
              "set. *Latency* (wall-clock, after model warm-up) and *token usage*: LLM tokens and the estimated "
              "number of evidence tokens handed to the generator (characters / 4).")
    subheading(doc, "E. Implementation")
    para(doc, "Python 3.14, LangGraph, ChromaDB, sentence-transformers, SQLAlchemy and Streamlit, on a Windows 11 PC "
              "using the CPU only. The LLM layer supports any OpenAI-compatible endpoint or the Anthropic API. "
              "**All results below were measured in offline mode** (rule-based analyzer and template generator, "
              "LLM_PROVIDER=offline), which makes them fully reproducible without API keys; consequently LLM token "
              "usage is zero for every system.")

    # ---------------- V. Results
    heading(doc, "V. Results")
    para(doc, f"Table II and Fig. 2 summarise the main test set. The proposed system answered all 50 questions "
              f"correctly. The single-agent hybrid baseline reached {pct(s.accuracy)}: it failed two misspelled "
              "brands whose names it could not ground, so it fell back to semantic neighbours, one ambiguous query whose "
              "14 matches exceeded its answer limit, and both questions about products that do not exist, for which "
              "it returned five unrelated records. Conventional vector RAG never produced an exactly correct set: "
              f"with a fixed k = 5 it returned too many records for single-product questions and too few for list "
              f"questions (answer F1 {pct(v.f1)}), and it never abstained.")
    caption(doc, "Table II\nAnswer accuracy on the main test set (n = 50)", table=True)
    table(doc, ["System", "Exact", "Missp.", "Multi", "Unsup.", "All"], [
        [n, p0(main.loc[n, "acc_exact_lookup"]), p0(main.loc[n, "acc_misspelled_ambiguous"]),
         p0(main.loc[n, "acc_multi_condition"]), p0(main.loc[n, "acc_unsupported"]), p0(main.loc[n, "accuracy"])]
        for n in (V, S, M)], [1.2, 0.42, 0.42, 0.42, 0.45, 0.42])
    caption(doc, "Table III\nAnswer quality, retrieval and cost (main test set)", table=True)
    table(doc, ["System", "P", "R", "F1", "Faith.", "Retr. P", "ms", "Ctx tok."], [
        [n, p0(main.loc[n, "precision"]), p0(main.loc[n, "recall"]), p0(main.loc[n, "f1"]),
         p0(main.loc[n, "faithfulness"]), p0(main.loc[n, "retrieval_precision"]),
         f"{main.loc[n, 'latency_ms_mean']:.1f}", f"{main.loc[n, 'context_tokens_est_mean']:.0f}"]
        for n in (V, S, M)], [1.05, 0.3, 0.3, 0.3, 0.38, 0.4, 0.3, 0.42], size=7)
    picture(doc, FIG / "accuracy_by_category_column.png", 3.4)
    caption(doc, "Fig. 2.  Answer accuracy by question category on the main test set and on the held-out stress test.")
    para(doc, f"Table III shows the cost of the extra agents. Faithfulness is 100% for all systems, which is expected in "
              "offline mode because the template generator copies fields verbatim; the metric becomes informative "
              "when an LLM writes the answer. Retrieval precision of the proposed system is low "
              f"({pct(m.retrieval_precision)}) by design: it deliberately over-retrieves (retrieval recall "
              f"{pct(m.retrieval_recall)}) and lets the verifier filter, whereas the single-agent baseline trusts its "
              f"SQL hits. The verifier and loop raise mean latency from {s.latency_ms_mean:.1f} ms to "
              f"{m.latency_ms_mean:.1f} ms and the evidence handed to the generator from {s.context_tokens_est_mean:.0f} "
              f"to {m.context_tokens_est_mean:.0f} estimated tokens per question; with a hosted LLM this would translate "
              "into roughly one extra generation and verification call per retry.")
    picture(doc, FIG / "precision_latency_column.png", 3.4)
    caption(doc, "Fig. 3.  Left: answer precision/recall versus retrieval precision/recall. Right: mean latency per "
                 "question in offline mode (after model warm-up).")
    subheading(doc, "A. Held-out Stress Test")
    para(doc, f"On the 20 stress questions (Tables IV and V) the picture changes. The proposed system still refused all three "
              f"unsupported questions, while the single-agent baseline answered two of them (“Napa 650”, a "
              f"product that does not exist, and “Can I take Napa with Seclo?”). However, the proposed "
              f"system abstained on {n_false_abs} answerable questions (false-abstention rate "
              f"{pct(rm.false_abstention_rate)}): words such as “got”, “kids”, “potassium” "
              "and “something” could not be grounded, became unresolved terms, and the verifier then rejected "
              "every record, even after two retries. Overall accuracy was therefore "
              f"{pct(rm.accuracy)} versus {pct(rs.accuracy)} for the baseline. The refusal of the interaction question "
              "was also partly luck: “take” was unresolved, not recognised as clinical intent.")
    caption(doc, "Table IV\nHeld-out stress test (n = 20)", table=True)
    table(doc, ["System", "Acc.", "F1", "Refused unsup.", "False abst."], [
        [n, p0(rob.loc[n, "accuracy"]), p0(rob.loc[n, "f1"]), p0(rob.loc[n, "abstention_on_unsupported"]),
         p0(rob.loc[n, "false_abstention_rate"])] for n in (V, S, M)], [1.2, 0.45, 0.45, 0.75, 0.6])
    caption(doc, "Table V\nError analysis on the stress test", table=True)
    table(doc, ["Question", "System", "Outcome and cause"], [
        ["got any napa tabs?", "Ours", "abstained: \u201cgot\u201d unresolved, rejects Napa"],
        ["losartan potassium 50 mg", "Ours", "abstained: salt name \u201cpotassium\u201d unresolved"],
        ["cetirizine syrup for kids", "Ours", "abstained: \u201ckids\u201d unresolved"],
        ["I need something like Seclo but not made by Square", "Ours", "abstained: \u201csomething\u201d, "
         "\u201clike\u201d unresolved"],
        ["Which brands of clopidogrel 75 mg are there?", "Single", "10 of 11 records (answer limit)"],
        ["Napa 650", "Single", "returned 5 unrelated records"],
        ["Can I take Napa with Seclo?", "Single", "listed Napa and Seclo instead of refusing"],
    ], [1.35, 0.45, 1.6], size=6.8)
    subheading(doc, "B. Worked Examples")
    para(doc, "Table VI follows three questions through the agents (taken from the saved traces in the repository). "
              "The first is the proposal example: the reference product is resolved to Paracetamol 500 mg Tablet, "
              "Beximco is excluded and all ten alternatives in the corpus are returned. In the second, \u201cseklo\u201d "
              "is below the strict grounding threshold, so SQL cannot be used, but the verifier accepts the semantic "
              "neighbour Seclo because it resembles the unresolved term; for the same question the single-agent baseline "
              "returned Seclo together with four other omeprazole capsules. The third asks for a product that does not exist: every "
              "strategy is tried and the system abstains instead of returning Napa 500 mg.")
    caption(doc, "Table VI\nAgent traces for three example questions", table=True)
    table(doc, ["Question", "What the agents did", "Result"], [
        ["Find products matching Napa 500, but from another company.",
         "A1: intent alternatives. A2: Napa [MED-0001] \u2192 Paracetamol 500 mg Tablet, exclude Beximco; SQL 10 hits. "
         "A4: 10 accepted.", "10 records, 0 retries"],
        ["Show seklo 20 mg capsule",
         "A1: \u201cseklo\u201d unresolved (similarity 80 < 85). A2: no SQL, semantic top-10 contains Seclo. "
         "A4: rejects 9 neighbours, accepts Seclo (term matches).", "1 record, 0 retries"],
        ["Napa 650",
         "A2: strict, regrounded and broad all return Napa 500 mg and neighbours. A4: \u201cstrength 500 mg "
         "\u2260 650\u201d on every attempt.", "abstain after 2 retries"],
    ], [0.85, 1.9, 0.65], size=6.8)
    subheading(doc, "C. Ablation: Corrective Retrieval")
    para(doc, f"Disabling retries (MAX_RETRIES = 0) left accuracy unchanged on both sets ({p0(abl.loc[M, 'accuracy'])} "
              f"and {p0(abl_r.loc[M, 'accuracy'])}); mean latency changed from {m.latency_ms_mean:.1f} to "
              f"{abl.loc[M, 'latency_ms_mean']:.1f} ms on the main set and from {rm.latency_ms_mean:.1f} to "
              f"{abl_r.loc[M, 'latency_ms_mean']:.1f} ms on the stress test. In our test data every misspelling is within one edit "
              "and is already corrected by first-pass fuzzy grounding, and retries were triggered only by questions "
              "that should be (or wrongly were) refused. We therefore cannot claim a measured benefit for corrective "
              "retrieval yet; testing it needs harder misspellings and an LLM analyzer.")

    # ---------------- VI. Discussion & limitations
    heading(doc, "VI. Discussion and Limitations")
    para(doc, "The main benefit of the multi-agent design is controllability: the verifier turns “answer "
              "anyway” failures into explicit abstentions and every final claim is traceable to a record ID. "
              "The cost is coverage: a strict verifier abstains whenever the analyzer leaves a term unexplained. "
              "Main limitations: (i) the corpus is a small synthetic sample, not our 35k production data; (ii) the "
              "main test set and the offline analyzer share authors and templates, so the 100% result is optimistic, "
              "as the stress test shows; (iii) results are offline, so faithfulness and token cost of LLM agents are "
              "not yet measured; (iv) the database has no dosage or side-effect data, and the system must not be used "
              "for clinical substitution decisions.")

    subheading(doc, "A. Reproducibility")
    para(doc, "The repository contains the sample data generator, the ingestion script, the four agents, both "
              "baselines, the test questions with reference answers, the evaluation script and every measured result "
              "(per-question CSV files and raw JSON outputs). \u201cpython -m src.ingest\u201d followed by "
              "\u201cpython evaluation/run_evaluation.py\u201d reproduces Tables II\u2013III in under a minute on a "
              "laptop CPU, and the README lists the commands for the stress test and the ablation; setting LLM_PROVIDER in .env switches the agents to a hosted or local LLM.")

    # ---------------- VII. Conclusion
    heading(doc, "VII. Conclusion and Future Work")
    para(doc, "We adapted Self-RAG’s retrieve–critique idea into four collaborating agents over a hybrid "
              "SQL and vector store. On our sample corpus the system answered precise, misspelled and multi-condition "
              "questions with exact evidence and refused unsupported ones, outperforming conventional vector RAG and a "
              "single-agent hybrid baseline on the main test set, while a held-out stress test exposed over-strict "
              "abstention. Next we will run the LLM-backed analyzer and generator (the code already supports it), "
              "let the verifier distinguish filler words from unknown medicines, evaluate on the full 35k-record "
              "catalogue with harder misspellings, and measure the benefit of corrective retrieval there.")

    # ---------------- References
    heading(doc, "References")
    refs = [
        "P. Lewis et al., “Retrieval-augmented generation for knowledge-intensive NLP tasks,” in Proc. NeurIPS, 2020.",
        "A. Asai, Z. Wu, Y. Wang, A. Sil, and H. Hajishirzi, “Self-RAG: Learning to retrieve, generate, and critique "
        "through self-reflection,” in Proc. ICLR, 2024. [Online]. Available: https://openreview.net/forum?id=hSyW5go0v8",
        "S.-Q. Yan, J.-C. Gu, Y. Zhu, and Z.-H. Ling, “Corrective retrieval augmented generation,” arXiv:2401.15884, 2024.",
        "G. V. Cormack, C. L. A. Clarke, and S. Buettcher, “Reciprocal rank fusion outperforms Condorcet and individual "
        "rank learning methods,” in Proc. ACM SIGIR, 2009, pp. 758–759.",
        "N. Reimers and I. Gurevych, “Sentence-BERT: Sentence embeddings using Siamese BERT-networks,” in Proc. "
        "EMNLP-IJCNLP, 2019.",
        "W. Wang et al., “MiniLM: Deep self-attention distillation for task-agnostic compression of pre-trained "
        "transformers,” in Proc. NeurIPS, 2020.",
        "Q. Wu et al., “AutoGen: Enabling next-gen LLM applications via multi-agent conversation,” arXiv:2308.08155, 2023.",
        "S. Es, J. James, L. Espinosa-Anke, and S. Schockaert, “RAGAS: Automated evaluation of retrieval augmented "
        "generation,” in Proc. EACL (System Demonstrations), 2024.",
        "S. Yao et al., “ReAct: Synergizing reasoning and acting in language models,” in Proc. ICLR, 2023.",
        "LangChain, “LangGraph,” 2024. [Online]. Available: https://github.com/langchain-ai/langgraph",
        "Y. Gao et al., “Retrieval-augmented generation for large language models: A survey,” arXiv:2312.10997, 2023.",
    ]
    for i, ref in enumerate(refs, start=1):
        p = para(doc, "", indent=False, after=1)
        p.paragraph_format.left_indent = Inches(0.25)
        p.paragraph_format.first_line_indent = Inches(-0.25)
        add_runs(p, f"[{i}] {ref}", 8)

    out = HERE / f"{group}_Report.docx"
    doc.save(out)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default="Group11", help="e.g. Group07")
    a = ap.parse_args()
    print("saved", build(a.group if a.group.startswith("Group") else f"Group{a.group}"))
