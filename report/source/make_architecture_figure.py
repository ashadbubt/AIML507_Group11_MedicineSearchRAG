"""Draw the system architecture figure used in the report and slides."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUT = Path(__file__).resolve().parent / "figures" / "architecture.png"

fig, ax = plt.subplots(figsize=(7.0, 3.6))
ax.set_xlim(0, 100)
ax.set_ylim(-3, 52)
ax.axis("off")

ACCENT = "#d9480f"
BLUE = "#1c4e80"
GREY = "#5f6b7a"


def box(x, y, w, h, title, sub, color, fill="#ffffff"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2",
                                linewidth=1.4, edgecolor=color, facecolor=fill))
    ax.text(x + w / 2, y + h * 0.64, title, ha="center", va="center", fontsize=8.2, weight="bold", color=color)
    ax.text(x + w / 2, y + h * 0.28, sub, ha="center", va="center", fontsize=6.6, color="#333333")


def arrow(x1, y1, x2, y2, color=GREY, style="-|>", ls="-", rad=0.0):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=style, mutation_scale=10,
                                 linewidth=1.2, color=color, linestyle=ls,
                                 connectionstyle=f"arc3,rad={rad}"))


box(1, 22, 13, 9, "User", "question", GREY, "#f4f5f7")
box(19, 22, 17, 9, "Agent 1", "Query Analyzer", BLUE, "#eef3f9")
box(41, 22, 17, 9, "Agent 2", "Retrieval Agent", BLUE, "#eef3f9")
box(63, 22, 17, 9, "Agent 3", "Answer Generator", BLUE, "#eef3f9")
box(63, 3, 17, 9, "Agent 4", "Evidence Verifier", ACCENT, "#fdf0ea")
box(85, 3, 14, 9, "Final answer", "verified / abstain", GREY, "#f4f5f7")
box(32, 40, 13, 8, "SQL store", "exact filters", GREY, "#f4f5f7")
box(54, 40, 13, 8, "ChromaDB", "MiniLM embeddings", GREY, "#f4f5f7")

arrow(14.6, 26.5, 18.6, 26.5)
arrow(36.6, 26.5, 40.6, 26.5)
arrow(58.6, 26.5, 62.6, 26.5)
arrow(71.5, 21.6, 71.5, 12.6)
arrow(80.6, 7.5, 84.6, 7.5)
arrow(46, 31.6, 40.5, 39.6, style="<|-|>")
arrow(53, 31.6, 58.5, 39.6, style="<|-|>")
arrow(62.6, 8.0, 49.5, 21.6, color=ACCENT, ls="--", rad=-0.25)
ax.text(43.0, 9.0, "corrective retrieval\n(max. 2 retries)", fontsize=6.8, color=ACCENT, ha="center")
ax.plot([27.5, 27.5, 92], [21.6, -1.5, -1.5], color=GREY, linestyle=":", linewidth=1.2)
arrow(92, -1.5, 92, 2.4, color=GREY, ls=":")
ax.text(28.5, 0.0, "out of scope: answered directly, no retrieval", fontsize=6.4, color=GREY)
ax.text(47.5, 35.2, "RRF fusion", fontsize=6.4, color=GREY, ha="center")

OUT.parent.mkdir(parents=True, exist_ok=True)
fig.tight_layout(pad=0.2)
fig.savefig(OUT, dpi=220)
print("saved", OUT)
