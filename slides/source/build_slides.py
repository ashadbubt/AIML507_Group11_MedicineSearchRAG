"""Build the final presentation (same visual style as our proposal deck).

    python slides/source/build_slides.py [--group 07]

Writes slides/Group11_Slides.pptx. Export to PDF with PowerPoint, or on Windows:
    powershell -ExecutionPolicy Bypass -File slides/source/pptx_to_pdf.ps1
Numbers are read from results/ so the slides match the committed measurements.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
RES = ROOT / "results"

TEAL = RGBColor(0x00, 0x7F, 0x79)
NAVY = RGBColor(0x14, 0x2B, 0x3A)
INK = RGBColor(0x23, 0x3B, 0x45)
GREY = RGBColor(0x60, 0x74, 0x7B)
LINE = RGBColor(0xCC, 0xD7, 0xD4)
BG = RGBColor(0xF7, 0xF6, 0xF0)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
ORANGE = RGBColor(0xD9, 0x48, 0x0F)
FONT = "Aptos"

main = pd.read_csv(RES / "summary.csv").set_index("system")
rob = pd.read_csv(RES / "robustness" / "summary.csv").set_index("system")
abl = pd.read_csv(RES / "ablation_no_retry" / "summary.csv").set_index("system")
data = pd.read_csv(ROOT / "data" / "medicines_sample.csv")
V, S, M = "Vector RAG", "Single-agent hybrid", "Multi-agent (ours)"


def p0(x: float) -> str:
    return f"{x * 100:.0f}%"


class Deck:
    def __init__(self, group: str):
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = Emu(12191695), Emu(6858000)
        self.footer = f"AIML507  /  FINAL PRESENTATION  /  {group}"
        self.n = 0

    # ---------------------------------------------------------------- primitives
    def text(self, slide, x, y, w, h, text, size=20, color=INK, bold=False, align=PP_ALIGN.LEFT,
             anchor=MSO_ANCHOR.TOP, spacing=1.0, font=FONT):
        tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = anchor
        tf.margin_left = tf.margin_right = Inches(0.05)
        lines = text if isinstance(text, list) else [text]
        for i, line in enumerate(lines):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = align
            p.line_spacing = spacing
            if isinstance(line, tuple):       # (text, size, color, bold)
                t, sz, col, b = line
            else:
                t, sz, col, b = line, size, color, bold
            r = p.add_run()
            r.text = t
            r.font.size, r.font.color.rgb, r.font.bold, r.font.name = Pt(sz), col, b, font
            p.space_after = Pt(sz * 0.45)
        return tb

    def rect(self, slide, x, y, w, h, fill, line=None, shadow=False):
        shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
        if line is None:
            shp.line.fill.background()
        else:
            shp.line.color.rgb = line
        if not shadow:
            shp.shadow.inherit = False
        return shp

    def card(self, slide, x, y, w, h, title, lines, size=18, accent=TEAL):
        self.rect(slide, x, y, w, h, WHITE, shadow=True)
        self.rect(slide, x, y, 0.07, h, accent)
        self.text(slide, x + 0.25, y + 0.18, w - 0.4, 0.5, title, 21, accent, True)
        self.text(slide, x + 0.25, y + 0.78, w - 0.4, h - 0.9, lines, size, INK, spacing=1.05)

    def new(self, eyebrow: str, title: str):
        self.n += 1
        s = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        s.background.fill.solid()
        s.background.fill.fore_color.rgb = BG
        self.rect(s, 0, 0, 0.16, 7.5, TEAL)
        self.text(s, 0.62, 0.32, 10, 0.4, eyebrow.upper(), 12, TEAL, True)
        if title:
            self.text(s, 0.62, 0.72, 12, 0.9, title, 34, NAVY, True)
        line = s.shapes.add_connector(1, Inches(0.62), Inches(7.03), Inches(12.65), Inches(7.03))
        line.line.color.rgb = LINE
        line.line.width = Pt(1.5)
        self.text(s, 0.62, 7.1, 8, 0.3, self.footer, 10, GREY)
        self.text(s, 11.9, 7.1, 0.8, 0.3, f"{self.n:02d}", 11, GREY, align=PP_ALIGN.RIGHT)
        return s

    def picture(self, slide, path: Path, x, y, w=None, h=None):
        kw = {}
        if w:
            kw["width"] = Inches(w)
        if h:
            kw["height"] = Inches(h)
        return slide.shapes.add_picture(str(path), Inches(x), Inches(y), **kw)

    def table(self, slide, x, y, w, header, rows, col_w, size=15, highlight_last=True):
        shape = slide.shapes.add_table(len(rows) + 1, len(header), Inches(x), Inches(y), Inches(w),
                                       Inches(0.45 * (len(rows) + 1)))
        tbl = shape.table
        for i, cw in enumerate(col_w):
            tbl.columns[i].width = Inches(cw)
        for r in range(len(rows) + 1):
            for c in range(len(header)):
                cell = tbl.cell(r, c)
                val = header[c] if r == 0 else rows[r - 1][c]
                cell.text = ""
                p = cell.text_frame.paragraphs[0]
                p.alignment = PP_ALIGN.LEFT if c == 0 else PP_ALIGN.CENTER
                run = p.add_run()
                run.text = str(val)
                run.font.name, run.font.size = FONT, Pt(size)
                cell.fill.solid()
                if r == 0:
                    cell.fill.fore_color.rgb = NAVY
                    run.font.color.rgb, run.font.bold = WHITE, True
                else:
                    last = highlight_last and r == len(rows)
                    cell.fill.fore_color.rgb = RGBColor(0xE3, 0xF1, 0xEF) if last else WHITE
                    run.font.color.rgb, run.font.bold = INK, last
                cell.margin_left = cell.margin_right = Inches(0.08)
        return tbl


def build(group: str) -> Path:
    d = Deck(group)
    m, s, v, rm, rs = main.loc[M], main.loc[S], main.loc[V], rob.loc[M], rob.loc[S]

    # 1 title
    sl = d.new("Final project presentation", "Multi-Agent Hybrid RAG")
    d.rect(sl, 0.62, 2.05, 12.05, 1.95, NAVY, shadow=True)
    d.text(sl, 0.95, 2.2, 11.4, 1.7, ["for Intelligent Medicine", "Search and Comparison"], 36, WHITE, True,
           anchor=MSO_ANCHOR.MIDDLE)
    d.text(sl, 0.68, 4.3, 11, 0.5, "Inspired by Self-RAG (ICLR 2024)  •  results, demo and lessons learned", 22, TEAL)
    d.text(sl, 0.68, 5.1, 11, 1.2, ["Md Mashiur Rahaman Mazumder  |  ID: 2026-3-74-007",
                                    "Ashaduz Zaman Bhuiyan  |  ID: 2026-3-74-011"], 24, NAVY, True)

    # 2 problem
    sl = d.new("Problem & objective", "Why this project?")
    d.card(sl, 0.62, 1.9, 5.85, 3.9, "Current challenge",
           ["Misspelled medicine names (“napaa 500”)", "Complex conditions: generic + strength + form + company",
            "Manual product comparison", "Plain RAG answers even without evidence"], 23)
    d.card(sl, 6.82, 1.9, 5.85, 3.9, "What we built",
           ["Natural-language search", "Exact field matching + semantic search",
            "Every answer cites record IDs", "Abstains when evidence is missing"], 23)

    # 3 self-rag adaptation
    sl = d.new("Research foundation", "From Self-RAG to our system")
    d.text(sl, 0.62, 1.65, 12, 0.5, "Asai et al., “Self-RAG: Learning to Retrieve, Generate, and Critique through "
                                    "Self-Reflection”, ICLR 2024", 17, GREY)
    d.table(sl, 0.62, 2.35, 12.05, ["Self-RAG (trained model)", "Our system (no training)"], [
        ["Retrieve token – retrieve on demand", "Query Analyzer: out-of-scope questions skip retrieval"],
        ["ISREL – is the passage relevant?", "Verifier: field-by-field check of every record"],
        ["ISSUP – is the output supported?", "Verifier: every cited ID exists, brand/strength match"],
        ["ISUSE – is the output useful?", "≥ 1 verified record, else corrective retry or abstain"],
        ["One fine-tuned critic LM", "Separate agents (LLM prompts or rules) in a LangGraph"],
    ], [5.3, 6.75], size=17, highlight_last=False)

    # 4 architecture
    sl = d.new("Implemented architecture", "Four collaborating agents")
    d.picture(sl, ROOT / "report" / "source" / "figures" / "architecture.png", 1.35, 1.6, w=10.6)

    # 5 data
    sl = d.new("Dataset & preparation", "Knowledge corpus")
    d.card(sl, 0.62, 1.9, 5.85, 4.6, f"Sample corpus ({len(data)} records)",
           [f"{data.brand.nunique()} brands • {data.generic.nunique()} generics", f"{data.form.nunique()} dosage forms "
            f"• {data.company.nunique()} manufacturers",
            "5 real anchors (Napa, Ace, Seclo, Fexo, Monas)", "All other brands/companies fictional",
            "Our 35k MySQL export: private, same schema"], 18)
    d.card(sl, 6.82, 1.9, 5.85, 4.6, "Ingestion pipeline (python -m src.ingest)",
           ["CSV / MySQL export → clean", "SQL table (SQLite default, MySQL optional)",
            "One record = one text chunk", "all-MiniLM-L6-v2 → ChromaDB", "Record ID kept as evidence key"], 18)

    # 6 agents
    sl = d.new("The agents", "What each agent does")
    w = 2.9
    for i, (t, lines) in enumerate([
        ("1 Query Analyzer", ["Intent + criteria", "Fuzzy grounding to DB vocabulary (≥ 85)", "Unknown words kept as unresolved", "Detects out-of-scope"]),
        ("2 Retrieval", ["SQL exact filter", "ChromaDB top-10", "RRF fusion", "Strategy per attempt: strict → regrounded → broad"]),
        ("3 Generator", ["One line per product", "[MED-0001] Brand | Generic Strength Form | Company", "Evidence only, no clinical advice"]),
        ("4 Verifier", ["ISREL: field checks", "ISSUP: citation checks", "Accept / retry (max 2) / abstain"]),
    ]):
        d.card(sl, 0.62 + i * (w + 0.15), 1.9, w, 4.7, t, lines, 16, ORANGE if i == 3 else TEAL)

    # 7 worked example
    sl = d.new("Illustrative workflow", "Example: the proposal question, now running")
    d.text(sl, 0.62, 1.65, 12, 0.5, "“Find products matching Napa 500, but from another company.”", 22, TEAL, True)
    d.card(sl, 0.62, 2.35, 5.85, 4.2, "Agent trace",
           ["A1: intent = alternatives, brand = Napa, strength = 500", "A2: Napa [MED-0001] → Paracetamol 500 mg Tablet",
            "      exclude Beximco; SQL → 10 hits", "A4: 10 accepted, 0 rejected, 0 retries"], 20)
    d.card(sl, 6.82, 2.35, 5.85, 4.2, "Verifier at work: “Napa 650”",
           ["Attempt 0 strict: Napa 500 mg → rejected", "Attempt 1 regrounded: same → rejected",
            "Attempt 2 broad: same → rejected", "“Insufficient evidence” instead of a wrong answer"], 20, ORANGE)

    # 8 setup
    sl = d.new("Experiment", "How we evaluated")
    d.card(sl, 0.62, 1.9, 3.85, 4.6, "Test sets",
           ["Main: 50 questions", "15 exact • 15 misspelled", "15 multi-condition • 5 unsupported",
            "Stress test: 20 informal questions, written before running, never tuned on"], 17)
    d.card(sl, 4.72, 1.9, 3.85, 4.6, "Baselines",
           ["Conventional vector RAG (top-5)", "Single-agent hybrid RAG (SQL-first, no verifier, no retry)",
            "Ours: 4 agents, max 2 retries"], 19)
    d.card(sl, 8.82, 1.9, 3.85, 4.6, "Metrics",
           ["Answer accuracy (exact ID set)", "P / R / F1", "Faithfulness to records", "Retrieval precision",
            "Latency and tokens"], 19)

    # 9 main results
    sl = d.new("Results – main test set (n = 50)", f"{p0(m.accuracy)} vs {p0(s.accuracy)} vs {p0(v.accuracy)} accuracy")
    d.table(sl, 0.62, 1.75, 12.05, ["System", "Exact", "Misspelled", "Multi-cond.", "Unsupported", "Overall", "F1"], [
        [n, p0(main.loc[n, "acc_exact_lookup"]), p0(main.loc[n, "acc_misspelled_ambiguous"]),
         p0(main.loc[n, "acc_multi_condition"]), p0(main.loc[n, "acc_unsupported"]), p0(main.loc[n, "accuracy"]),
         p0(main.loc[n, "f1"])] for n in (V, S, M)], [3.2, 1.4, 1.5, 1.5, 1.6, 1.45, 1.4], size=17)
    d.picture(sl, RES / "figures" / "accuracy_by_category.png", 2.8, 3.75, h=3.15)

    # 10 cost
    sl = d.new("Results – quality vs. cost", "What the extra agents cost")
    d.picture(sl, RES / "figures" / "precision_recall.png", 0.5, 1.75, w=7.4)
    d.card(sl, 8.15, 1.75, 4.5, 4.9, "Reading the numbers",
           [f"Retrieval precision {p0(m.retrieval_precision)}: we over-retrieve on purpose (recall "
            f"{p0(m.retrieval_recall)}), the verifier filters",
            f"Latency {s.latency_ms_mean:.1f} → {m.latency_ms_mean:.1f} ms (offline)",
            f"Evidence tokens {s.context_tokens_est_mean:.0f} → {m.context_tokens_est_mean:.0f} per question",
            "Faithfulness 100% for all: expected with template answers"], 16)

    # 11 stress test
    sl = d.new("Results – held-out stress test (n = 20)", "Honest check: where it breaks")
    d.table(sl, 0.62, 1.75, 6.2, ["System", "Acc.", "Refused unsup.", "False abst."], [
        [n, p0(rob.loc[n, "accuracy"]), p0(rob.loc[n, "abstention_on_unsupported"]),
         p0(rob.loc[n, "false_abstention_rate"])] for n in (V, S, M)], [2.6, 0.9, 1.5, 1.2], size=16)
    d.card(sl, 7.1, 1.75, 5.55, 4.85, "What we learned",
           ["Ours refused 3/3 unsupported; baseline answered “Napa 650” and “Can I take Napa with Seclo?”",
            "But ours abstained on 4 valid questions: “got any napa tabs?”, “losartan potassium”, "
            "“for kids”, “something like Seclo”",
            "Cause: filler words become unresolved terms → strict verifier rejects all"], 16, ORANGE)
    d.text(sl, 0.62, 3.9, 6.2, 2.5, [
        ("Trade-off", 20, TEAL, True),
        ("Precision & safety  ↑", 18, INK, False),
        ("Coverage on informal phrasing  ↓", 18, INK, False),
        (f"Accuracy {p0(rm.accuracy)} (ours) vs {p0(rs.accuracy)} (single-agent)", 18, INK, True)])

    # 12 ablation + limitations
    sl = d.new("Ablation & limitations", "What we can and cannot claim")
    d.card(sl, 0.62, 1.9, 5.85, 4.6, "Ablation: no corrective retry",
           [f"Accuracy unchanged: {p0(abl.loc[M, 'accuracy'])} on the main set",
            f"Latency {m.latency_ms_mean:.1f} → {abl.loc[M, 'latency_ms_mean']:.1f} ms",
            "Fuzzy grounding already fixes 1-edit typos", "Retry benefit not shown yet"], 20)
    d.card(sl, 6.82, 1.9, 5.85, 4.6, "Limitations",
           ["Small synthetic sample, not the 35k data", "Main test set shares authors with the rules → optimistic",
            "Measured offline (no LLM tokens yet)", "No dosage / side-effect data – not clinical advice"], 20, ORANGE)

    # 13 demo / repo
    sl = d.new("Demo & repository", "Run it yourself")
    d.card(sl, 0.62, 1.9, 6.4, 4.7, "Commands",
           ["pip install -r requirements.txt", "python -m src.ingest", "streamlit run src/app.py",
            "python -m src.cli \"napaa 500\"", "python evaluation/run_evaluation.py"], 20)
    d.card(sl, 7.3, 1.9, 5.35, 4.7, "Repository contents",
           ["src/ – 4 agents, pipeline, baselines", "data/ – sample corpus + generator",
            "evaluation/ – 50 + 20 questions, scripts", "results/ – CSV, tables, figures",
            "demo/ – sample inputs & outputs", "report/ – IEEE paper"], 20)

    # 14 conclusion
    sl = d.new("Conclusion", "Takeaways and next steps")
    d.card(sl, 0.62, 1.9, 5.85, 4.6, "Takeaways",
           ["Self-RAG ideas work without training", "Verifier makes every claim traceable to a record ID",
            "Beats both baselines on the main set", "Over-strict on informal questions"], 21)
    d.card(sl, 6.82, 1.9, 5.85, 4.6, "Next steps",
           ["Run with an LLM analyzer/generator (supported)", "Ignore filler words, flag unknown medicines",
            "Evaluate on the full 35k catalogue", "Harder typos to test corrective retrieval"], 21)

    # 15 Q&A
    sl = d.new("Q&A", "Thank you")
    d.text(sl, 0.68, 2.2, 11, 0.8, "Questions & discussion", 30, TEAL, True)
    d.text(sl, 0.68, 3.6, 11.5, 1.6, [
        ("Reference", 18, NAVY, True),
        ("A. Asai et al., “Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection,” ICLR, 2024.", 16, INK, False),
        ("https://openreview.net/forum?id=hSyW5go0v8", 16, TEAL, False)])

    out = HERE.parent / f"{group}_Slides.pptx"
    d.prs.save(out)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default="Group11")
    a = ap.parse_args()
    print("saved", build(a.group if a.group.startswith("Group") else f"Group{a.group}"))
