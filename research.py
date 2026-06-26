"""Conditional Exa web research planning and synthesis."""
from __future__ import annotations

import json
import os
import sys

from .config import (
    MAX_CHARS_PER_SEARCH_PAYLOAD,
    MAX_EXA_RESULTS_FOR_SYNTHESIS,
    MAX_EXA_SEARCHES,
    MAX_TOTAL_SYNTHESIS_CHARS,
)
from .llm import _model_chain, _should_fallback, ask_structured
from .models import (
    ExaSearchRequest,
    IdeaValidationExtraction,
    MarketResearchPreview,
    ResearchMode,
    ResearchPlan,
    StartupProfile,
    WorkflowPrelude,
)
from .prompts import RESEARCH_ORCHESTRATOR_SYSTEM_PROMPT, RESEARCH_SYNTHESIS_SYSTEM_PROMPT

# ── Research gating ───────────────────────────────────────────────────────────

def _idea_core_complete(idea: IdeaValidationExtraction) -> bool:
    return all(part.strip() for part in (idea.problem, idea.customer, idea.solution))


def _hard_allow_exa(idea: IdeaValidationExtraction) -> bool:
    """Hard gate: skip Exa when there is no customer discovery and problem is still an assumption."""
    if idea.customer_conversations == "none" and idea.problem_evidence == "assumption":
        return False
    return True


def _auto_should_research(idea: IdeaValidationExtraction) -> bool:
    if idea.differentiation == "me-too":
        return True
    if idea.willingness_to_pay == "no-signal":
        return True
    if idea.problem_evidence != "strong-evidence":
        return True
    if idea.market_size in ("large", "massive"):
        return True
    return False


# ── Research planning ─────────────────────────────────────────────────────────

def plan_research(
    *,
    model: str,
    idea: IdeaValidationExtraction,
    prelude: WorkflowPrelude,
    startup_profile: StartupProfile | None = None,
) -> ResearchPlan:
    from langchain_core.messages import HumanMessage, SystemMessage

    context = {
        "problem": idea.problem,
        "customer": idea.customer,
        "solution": idea.solution,
        "differentiation": idea.differentiation,
        "market_size": idea.market_size,
        "industry": prelude.industry,
        "geography": prelude.geography,
        "startup_type": startup_profile.startup_type if startup_profile else None,
        "delivery_model": startup_profile.delivery_model if startup_profile else None,
        "classification_rationale": startup_profile.classification_rationale if startup_profile else None,
        "max_searches": MAX_EXA_SEARCHES,
    }
    human = f"Founder idea snapshot (JSON):\n{json.dumps(context, indent=2)}"
    plan = ask_structured(
        [SystemMessage(content=RESEARCH_ORCHESTRATOR_SYSTEM_PROMPT), HumanMessage(content=human)],
        model=model,
        schema=ResearchPlan,
        temperature=0,
    )
    if len(plan.searches) > MAX_EXA_SEARCHES:
        plan.searches = plan.searches[:MAX_EXA_SEARCHES]
    return plan


# ── Exa search + synthesis ────────────────────────────────────────────────────

def _truncate_text(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    suffix = "…[truncated]"
    if max_chars <= len(suffix):
        return text[:max_chars]
    return text[: max_chars - len(suffix)] + suffix


def _compact_search_payloads(
    payloads: list[str],
    *,
    max_per: int = MAX_CHARS_PER_SEARCH_PAYLOAD,
    max_total: int = MAX_TOTAL_SYNTHESIS_CHARS,
) -> list[str]:
    compacted: list[str] = []
    budget = max_total
    for p in payloads:
        if budget <= 0:
            break
        cap = min(max_per, budget)
        piece = _truncate_text(p, cap)
        compacted.append(piece)
        budget -= len(piece)
    return compacted


def _idea_snapshot_for_synthesis(idea: IdeaValidationExtraction) -> str:
    fields = {
        "problem": idea.problem,
        "customer": idea.customer,
        "solution": idea.solution,
        "differentiation": idea.differentiation,
        "market_size": idea.market_size,
    }
    return "\n".join(f"{k}: {v}" for k, v in fields.items())


def exa_web_search(request: ExaSearchRequest) -> str:
    from langchain_exa import ExaSearchResults

    api_key = os.environ.get("EXA_API_KEY")
    if not api_key:
        raise RuntimeError("EXA_API_KEY is not set")

    tool = ExaSearchResults(exa_api_key=api_key)
    num_results = min(request.num_results, MAX_EXA_RESULTS_FOR_SYNTHESIS)
    raw = tool.invoke({"query": request.query, "num_results": num_results})
    if hasattr(raw, "model_dump"):
        out = json.dumps(raw.model_dump(mode="json"), indent=2)
    else:
        out = str(raw)
    return _truncate_text(out, MAX_CHARS_PER_SEARCH_PAYLOAD)


def synthesize_research(
    *,
    model: str,
    idea: IdeaValidationExtraction,
    plan: ResearchPlan,
    search_payloads: list[str],
) -> MarketResearchPreview:
    from langchain_core.messages import HumanMessage, SystemMessage

    def _is_token_limit_error(exc: BaseException) -> bool:
        if "413" in str(exc):
            return True
        msg = str(exc).lower()
        if "token" in msg and ("limit" in msg or "too large" in msg or "tpm" in msg):
            return True
        try:
            from groq import APIStatusError

            if isinstance(exc, APIStatusError):
                code = getattr(exc, "status_code", None)
                return code == 413 or "413" in str(exc)
        except ImportError:
            pass
        return False

    def _build_human(*, max_per: int, max_total: int) -> str:
        compact = _compact_search_payloads(
            search_payloads, max_per=max_per, max_total=max_total
        )
        return (
            f"Idea:\n{_idea_snapshot_for_synthesis(idea)}\n\n"
            f"Plan rationale: {plan.rationale}\n\n"
            f"Search payloads ({len(compact)}):\n"
            + "\n---\n".join(compact)
        )

    def _invoke_synthesis_for_model(chain_model: str) -> MarketResearchPreview:
        max_per = MAX_CHARS_PER_SEARCH_PAYLOAD
        max_total = MAX_TOTAL_SYNTHESIS_CHARS
        messages = [
            SystemMessage(content=RESEARCH_SYNTHESIS_SYSTEM_PROMPT),
            HumanMessage(content=_build_human(max_per=max_per, max_total=max_total)),
        ]
        try:
            return ask_structured(
                messages,
                model=chain_model,
                schema=MarketResearchPreview,
                temperature=0,
                allow_fallback=False,
            )
        except Exception as exc:
            if not _is_token_limit_error(exc):
                raise
            max_per = max_per // 2
            max_total = max_total // 2
            messages = [
                SystemMessage(content=RESEARCH_SYNTHESIS_SYSTEM_PROMPT),
                HumanMessage(content=_build_human(max_per=max_per, max_total=max_total)),
            ]
            try:
                return ask_structured(
                    messages,
                    model=chain_model,
                    schema=MarketResearchPreview,
                    temperature=0,
                    allow_fallback=False,
                )
            except Exception as exc2:
                if _is_token_limit_error(exc2):
                    raise exc2
                raise

    model_chain = _model_chain(model)
    preview: MarketResearchPreview | None = None
    for i, chain_model in enumerate(model_chain):
        try:
            preview = _invoke_synthesis_for_model(chain_model)
            break
        except Exception as exc:
            has_next = i + 1 < len(model_chain)
            if _is_token_limit_error(exc) or _should_fallback(exc):
                if has_next:
                    nxt = model_chain[i + 1]
                    print(
                        f"Groq model {chain_model} failed ({exc}), trying {nxt}...",
                        file=sys.stderr,
                    )
                    continue
                if _is_token_limit_error(exc):
                    return MarketResearchPreview(
                        ran=False,
                        skip_reason="synthesis_token_limit",
                        plan_rationale=plan.rationale,
                        search_count=len(search_payloads),
                    )
            raise
    if preview is None:
        return MarketResearchPreview(
            ran=False,
            skip_reason="synthesis_token_limit",
            plan_rationale=plan.rationale,
            search_count=len(search_payloads),
        )
    preview.ran = True
    preview.plan_rationale = plan.rationale
    preview.search_count = len(search_payloads)
    return preview


# ── Conditional research entry ────────────────────────────────────────────────

def run_conditional_research(
    *,
    model: str,
    idea: IdeaValidationExtraction,
    prelude: WorkflowPrelude,
    mode: ResearchMode,
    startup_profile: StartupProfile | None = None,
) -> MarketResearchPreview:
    if not _idea_core_complete(idea):
        return MarketResearchPreview(ran=False, skip_reason="incomplete_idea_core")

    hard_ok = _hard_allow_exa(idea)
    if not hard_ok and mode != "force":
        return MarketResearchPreview(
            ran=False,
            skip_reason="hard_skip_no_conversations_and_assumption",
        )

    if mode == "auto" and not _auto_should_research(idea):
        return MarketResearchPreview(ran=False, skip_reason="auto_heuristic_not_met")

    if not os.environ.get("EXA_API_KEY"):
        return MarketResearchPreview(ran=False, skip_reason="missing_exa_api_key")

    print("Planning conditional Exa research...\n")
    plan = plan_research(model=model, idea=idea, prelude=prelude, startup_profile=startup_profile)
    if not plan.should_research or not plan.searches:
        return MarketResearchPreview(
            ran=False,
            skip_reason="planner_declined",
            plan_rationale=plan.rationale,
        )

    payloads: list[str] = []
    for req in plan.searches[:MAX_EXA_SEARCHES]:
        print(f"Exa search ({req.purpose}): {req.query}")
        payloads.append(exa_web_search(req))
    print()

    print("Synthesizing market research preview...\n")
    return synthesize_research(
        model=model,
        idea=idea,
        plan=plan,
        search_payloads=payloads,
    )
