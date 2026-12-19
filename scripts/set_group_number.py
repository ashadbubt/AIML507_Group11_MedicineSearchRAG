"""Replace the 'GroupXX' placeholder with your real two-digit group number.

    python scripts/set_group_number.py 07

Renames files such as report/Group XX_Report.pdf -> report/Group07_Report.pdf and
replaces 'GroupXX' inside README / text files. Rename the repository folder
(AIML507_GroupXX_MedicineSearchRAG) yourself afterwards.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEXT_EXT = {".md", ".py", ".txt", ".csv", ".tex", ".json", ".example", ".toml"}
SKIP = {".git", ".venv", "venv", "chroma", "__pycache__"}


def main() -> None:
    if len(sys.argv) != 2 or not re.fullmatch(r"\d{2}", sys.argv[1]):
        sys.exit("usage: python scripts/set_group_number.py NN   (two digits, e.g. 05)")
    new = f"Group{sys.argv[1]}"
    for path in sorted(ROOT.rglob("*"), key=lambda p: len(p.parts), reverse=True):
        if SKIP & set(path.parts) or path == Path(__file__).resolve():
            continue
        if path.is_file() and (path.suffix in TEXT_EXT or path.name == ".env.example"):
            text = path.read_text(encoding="utf-8")
            if "GroupXX" in text:
                path.write_text(text.replace("GroupXX", new), encoding="utf-8")
                print("updated", path.relative_to(ROOT))
        if "GroupXX" in path.name:
            target = path.with_name(path.name.replace("GroupXX", new))
            path.rename(target)
            print("renamed", path.relative_to(ROOT), "->", target.name)
    print("Note: the report .docx/.pdf and slides contain 'GroupXX' as text too; "
          "re-run report/source/build_report.py and slides/source/build_slides.py to refresh them.")


if __name__ == "__main__":
    main()
