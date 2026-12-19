"""Ask a question from the terminal.

    python -m src.cli "Find products matching Napa 500, but from another company."
    python -m src.cli --system vector_rag "napa 500"
    python -m src.cli --trace "seclo 20"
"""
from __future__ import annotations

import argparse
import json
import sys

from . import baselines, pipeline

SYSTEMS = {
    "multi_agent": pipeline.run,
    "single_agent_hybrid": baselines.single_agent_hybrid,
    "vector_rag": baselines.vector_rag,
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("question", nargs="+")
    ap.add_argument("--system", choices=list(SYSTEMS), default="multi_agent")
    ap.add_argument("--trace", action="store_true", help="print every agent step")
    args = ap.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    res = SYSTEMS[args.system](" ".join(args.question))
    print(res["answer"])
    print(f"\n[{res['system']}] status={res['status']} retries={res['retries']} "
          f"latency={res['latency_s']}s llm_calls={res['llm_calls']} tokens={res['tokens']}")
    if args.trace:
        print(json.dumps(res["trace"], indent=2, default=str))


if __name__ == "__main__":
    main()
