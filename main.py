"""
StartupKit idea validation interview CLI.

Modules:
  config.py    — constants and model defaults
  models.py    — Pydantic schemas
  prompts.py   — LLM system prompts and question scripts
  llm.py       — Groq client (ask_llm, ask_structured)
  interview.py — 6-question founder interview + extraction
  research.py  — optional Exa market research
  output.py    — workflow assembly and result summary
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

# Allow `python experiments/idea_validation/main.py` from IDE (package-relative imports).
if __name__ == "__main__" and __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "idea_validation"

from .config import DEFAULT_GROQ_MODEL
from .interview import run_interview
from .llm import set_fallback_enabled
from .models import ResearchMode
from .output import assemble_result, format_result_summary
from .research import run_conditional_research

# ── CLI helpers ───────────────────────────────────────────────────────────────

def _resolve_research_mode(args: argparse.Namespace) -> ResearchMode:
    if getattr(args, "with_research", False):
        return "force"
    return "auto"


# ── Entry point ───────────────────────────────────────────────────────────────

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="StartupKit LLM idea validation interview")
    parser.add_argument(
        "--model",
        default=DEFAULT_GROQ_MODEL,
        help=f"Groq chat model (default: {DEFAULT_GROQ_MODEL})",
    )
    parser.add_argument(
        "--no-fallback",
        action="store_true",
        help="Disable Groq model fallback chain; use only --model",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="",
        help="Optional path to write InterviewResult JSON",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Also print full InterviewResult JSON to stdout (debugging)",
    )
    parser.add_argument(
        "--with-research",
        action="store_true",
        help="Force Exa market research after the interview",
    )
    args = parser.parse_args(argv)
    research_mode = _resolve_research_mode(args)

    set_fallback_enabled(not args.no_fallback)

    if not os.environ.get("GROQ_API_KEY"):
        print("Error: GROQ_API_KEY is not set. Export the API key in experiments/.env.", file=sys.stderr)
        return 1

    print("StartupKit Idea Validation Interview")
    print(f"Model: {args.model} | research={research_mode}\n")

    # Step 1: Run 6-question interview
    run = run_interview(model=args.model)

    # Step 2: Optional Exa research
    preview = run_conditional_research(
        model=args.model,
        idea=run.payload.idea,
        prelude=run.payload.workflow_prelude,
        mode=research_mode,
        startup_profile=run.startup_profile,
    )

    # Step 3: Build final result + print summary
    result = assemble_result(
        run.payload,
        run.transcript,
        market_research_preview=preview,
        startup_profile=run.startup_profile,
    )

    data = result.model_dump(mode="json")
    json_text = json.dumps(data, indent=2)

    print()
    print(format_result_summary(result))
    print()

    if getattr(args, "json", False):
        print(json_text)

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json_text + "\n", encoding="utf-8")
        print(f"Full JSON saved to: {out_path}", file=sys.stderr)
    else:
        print("Tip: use --output file.json for full structured data", file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
