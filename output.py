"""Workflow assembly and human-readable result summary."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from .config import DEFAULT_US_JURISDICTION, REGION_SCOPE
from .interview import prelude_us_jurisdiction_signals, transcript_slot_text
from .models import (
    DeliveryModel,
    Goal,
    IdeaValidationExtraction,
    InterviewResult,
    LLMExtractionPayload,
    MarketResearchPreview,
    StartupProfile,
    StartupType,
    SuggestedRoute,
    TranscriptTurn,
    WorkflowPrelude,
)
from .prompts import W4_PROFILE_BY_TYPE

# ── Workflow assembly ─────────────────────────────────────────────────────────

def _techniques_assessed(idea: IdeaValidationExtraction) -> list[str]:
    techniques: list[str] = []
    if idea.customer_conversations != "none":
        techniques.append("customer_discovery")
    if idea.problem_evidence != "assumption":
        techniques.append("problem_evidence")
    if idea.willingness_to_pay != "no-signal":
        techniques.append("willingness_to_pay")
    if idea.market_size in ("niche", "large", "massive"):
        techniques.append("market_sizing")
    if idea.differentiation != "me-too":
        techniques.append("differentiation")
    if idea.founder_market_fit != "exploring":
        techniques.append("founder_market_fit")
    seen: set[str] = set()
    ordered: list[str] = []
    for item in techniques:
        if item not in seen:
            seen.add(item)
            ordered.append(item)
    return ordered


def _messaging_angle(
    delivery_model: DeliveryModel | None,
    customer: str,
    problem: str,
    goal: Goal,
) -> str:
    dm = delivery_model or "other"
    goal_note = "venture-scale" if goal == "vc-scale" else "lifestyle"
    return (
        f"{dm} motion for {customer.strip() or 'target buyers'} "
        f"solving {problem.strip() or 'core pain'} ({goal_note})"
    )


def build_intake_seed(result: InterviewResult) -> dict[str, Any]:
    idea = result.idea
    prelude = result.workflow_prelude
    assessment = result.assessment or {}
    pref = prelude.entity_type_preference
    entity_type = pref if pref in ("c-corp", "llc") else None
    formation_text = transcript_slot_text(result.transcript, "formation_readiness")
    jurisdiction = (
        DEFAULT_US_JURISDICTION
        if prelude_us_jurisdiction_signals(prelude, formation_text)
        else None
    )
    founder_goals = (
        "Build a VC-scale venture" if idea.goal == "vc-scale" else "Build a profitable lifestyle business"
    )
    seed: dict[str, Any] = {
        "problem": idea.problem,
        "customer": idea.customer,
        "solution": idea.solution,
        "company_name": prelude.proposed_company_name,
        "one_liner": idea.solution,
        "industry": prelude.industry,
        "time_commitment": idea.commitment,
        "entity_type": entity_type,
        "jurisdiction": jurisdiction,
        "founder_goals": founder_goals,
    }
    if assessment:
        if assessment.get("readiness_score") is not None:
            seed["readiness_score"] = assessment["readiness_score"]
        if assessment.get("detected_stage") is not None:
            seed["stage"] = assessment["detected_stage"]
    return seed


def build_workflow_inputs_ready(
    idea: IdeaValidationExtraction,
    prelude: WorkflowPrelude,
    research: MarketResearchPreview | None = None,
    startup_profile: StartupProfile | None = None,
) -> dict[str, Any]:
    st: StartupType = startup_profile.startup_type if startup_profile else "other"
    dm: DeliveryModel = startup_profile.delivery_model if startup_profile else "other"

    w5: dict[str, Any] = {
        "industry": prelude.industry,
        "geography": prelude.geography,
        "icp_seeds": {
            "customer": idea.customer,
            "problem": idea.problem,
        },
        "differentiation": idea.differentiation,
        "icp_job_title": prelude.icp_job_title,
        "icp_company_size": prelude.icp_company_size,
        "icp_pain_trigger": prelude.icp_pain_trigger,
    }
    if research and research.ran and research.competitors:
        w5["competitor_seeds"] = [
            {
                "name": hit.name,
                "url": hit.url,
                "snippet": hit.snippet,
                "relevance": hit.relevance,
            }
            for hit in research.competitors
        ]
    if research and research.ran and research.market_notes:
        w5["market_context_note"] = research.market_notes

    w4_base = dict(W4_PROFILE_BY_TYPE.get(st, W4_PROFILE_BY_TYPE["other"]))
    w4_base.update(
        {
            "startup_type": st,
            "delivery_model": dm,
            "mvp_status": idea.mvp_status,
            "uses_ai": prelude.uses_ai,
        }
    )

    equity_holders_count = prelude.founder_count_hint
    if equity_holders_count is None:
        equity_holders_count = 1 if idea.team == "solo" else 2

    w0: dict[str, Any] = {
        "stage_signals": {
            "customer_conversations": idea.customer_conversations,
            "problem_evidence": idea.problem_evidence,
            "willingness_to_pay": idea.willingness_to_pay,
            "mvp_status": idea.mvp_status,
            "revenue_status": idea.revenue_status,
        },
        "equity_holders_count": equity_holders_count,
        "founder_count": equity_holders_count,
        "goal": idea.goal,
        "commitment": idea.commitment,
    }
    if prelude.team_size_hint is not None:
        w0["team_size"] = prelude.team_size_hint

    workflow: dict[str, Any] = {
        "region_scope": REGION_SCOPE,
        "startup_type": st,
        "delivery_model": dm,
        "w0": w0,
        "w1": {
            "entity_type_preference": prelude.entity_type_preference,
            "proposed_company_name": prelude.proposed_company_name,
            "jurisdiction": (
                DEFAULT_US_JURISDICTION
                if prelude.entity_type_preference in ("c-corp", "llc") or prelude.geography
                else None
            ),
        },
        "w2": {
            "uses_ai": prelude.uses_ai,
            "eu_customers": prelude.eu_customers,
            "in_sales_conversations": prelude.in_sales_conversations,
        },
        "w3": {
            "cash_balance_usd": prelude.cash_balance_usd,
            "monthly_burn_usd": prelude.monthly_burn_usd,
        },
        "w4": w4_base,
        "w5": w5,
        "w6": {
            "revenue_status": idea.revenue_status,
            "goal": idea.goal,
        },
        "w7": {
            "messaging_angle": _messaging_angle(dm, idea.customer, idea.problem, idea.goal),
        },
    }
    if st == "agency":
        workflow["agency_business"] = {
            "business_name": prelude.proposed_company_name,
            "service_offering": idea.solution,
            "client_segment": idea.customer,
            "pricing_model": w4_base.get("pricing_model"),
            "team_size": prelude.team_size_hint,
            "equity_holders": equity_holders_count,
        }
    return workflow


def _try_assess_idea(idea: IdeaValidationExtraction) -> dict[str, Any] | None:
    try:
        root = Path(__file__).resolve().parent.parent.parent / "src"
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        from startupkit.core.services.idea_validation import IdeaValidationAnswers, assess_idea

        answers = IdeaValidationAnswers(**idea.model_dump())
        assessment = assess_idea(answers)
        return assessment.model_dump()
    except Exception:
        return None


def assemble_result(
    payload: LLMExtractionPayload,
    transcript: list[TranscriptTurn],
    *,
    include_assessment: bool = True,
    market_research_preview: MarketResearchPreview | None = None,
    startup_profile: StartupProfile | None = None,
) -> InterviewResult:
    research = market_research_preview or MarketResearchPreview()
    techniques = _techniques_assessed(payload.idea)
    workflow_ready = build_workflow_inputs_ready(
        payload.idea,
        payload.workflow_prelude,
        research=research,
        startup_profile=startup_profile,
    )
    assessment = _try_assess_idea(payload.idea) if include_assessment else None
    route: SuggestedRoute = "validate-more"
    if assessment and assessment.get("recommendation", {}).get("action") in (
        "validate-more",
        "form-now",
    ):
        route = assessment["recommendation"]["action"]  # type: ignore[assignment]
    result = InterviewResult(
        idea=payload.idea,
        workflow_prelude=payload.workflow_prelude,
        transcript=transcript,
        startup_profile=startup_profile,
        techniques_assessed=techniques,
        workflow_inputs_ready=workflow_ready,
        suggested_route=route,
        assessment=assessment,
        market_research_preview=research,
    )
    result.intake_seed = build_intake_seed(result)
    return result


# ── Result summary formatting ─────────────────────────────────────────────────

def _display(value: Any) -> str:
    if value is None:
        return "\u2014"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, str) and not value.strip():
        return "\u2014"
    if isinstance(value, (list, dict, tuple)) and len(value) == 0:
        return "\u2014"
    return str(value)


def _summary_line(label: str, value: Any) -> str:
    return f"  {label}: {_display(value)}"


def format_result_summary(result: InterviewResult) -> str:
    wir = result.workflow_inputs_ready or {}
    w0 = wir.get("w0") or {}
    w1 = wir.get("w1") or {}
    w2 = wir.get("w2") or {}
    w3 = wir.get("w3") or {}
    w4 = wir.get("w4") or {}
    w5 = wir.get("w5") or {}
    w6 = wir.get("w6") or {}
    w7 = wir.get("w7") or {}
    intake = result.intake_seed or {}
    assessment = result.assessment or {}
    rec = assessment.get("recommendation") or {}
    research = result.market_research_preview
    profile = result.startup_profile
    stage_signals = w0.get("stage_signals") or {}
    startup_type = profile.startup_type if profile else wir.get("startup_type")
    is_agency = startup_type == "agency"
    agency_business = wir.get("agency_business") or {}

    lines: list[str] = []
    lines.append("STARTUPKIT IDEA VALIDATION SUMMARY (USA)")
    lines.append("=" * 48)
    lines.append("")
    lines.append("IDEA")
    lines.append(_summary_line("Problem", result.idea.problem))
    lines.append(_summary_line("Customer", result.idea.customer))
    lines.append(_summary_line("Solution", result.idea.solution))
    lines.append("")
    lines.append("STARTUP PROFILE")
    if profile:
        lines.append(_summary_line("Startup type", profile.startup_type))
        lines.append(_summary_line("Delivery model", profile.delivery_model))
        lines.append(_summary_line("Rationale", profile.classification_rationale))
    else:
        lines.append(_summary_line("Startup type", wir.get("startup_type")))
        lines.append(_summary_line("Delivery model", wir.get("delivery_model")))
        lines.append("  Rationale: \u2014")
    lines.append("")
    lines.append("ASSESSMENT")
    lines.append(_summary_line("Readiness score", assessment.get("readiness_score")))
    lines.append(_summary_line("Detected stage", assessment.get("detected_stage")))
    lines.append(_summary_line("Verdict", assessment.get("verdict")))
    lines.append(_summary_line("Suggested route", result.suggested_route))
    lines.append(_summary_line("Recommendation", rec.get("headline")))
    if rec.get("detail"):
        lines.append(f"  Detail: {rec['detail']}")
    lines.append("")
    lines.append("VALIDATION TECHNIQUES")
    techniques = result.techniques_assessed or []
    if techniques:
        lines.append(f"  Assessed: {', '.join(techniques)}")
    else:
        lines.append("  Assessed: \u2014")
    lines.append("")
    lines.append("W0 (Stage signals)")
    lines.append(
        _summary_line(
            "Equity holders (co-founders)",
            w0.get("equity_holders_count", w0.get("founder_count")),
        )
    )
    if w0.get("team_size") is not None:
        lines.append(_summary_line("Team size (staff)", w0.get("team_size")))
    lines.append(_summary_line("Goal", w0.get("goal")))
    lines.append(_summary_line("Commitment", w0.get("commitment")))
    mvp_label = "Service / offer status" if is_agency else "MVP status"
    for key, label in (
        ("customer_conversations", "Customer conversations"),
        ("problem_evidence", "Problem evidence"),
        ("willingness_to_pay", "Willingness to pay"),
        ("mvp_status", mvp_label),
        ("revenue_status", "Revenue status"),
    ):
        if key in stage_signals:
            lines.append(_summary_line(label, stage_signals.get(key)))
    lines.append("")
    if is_agency:
        lines.append("AGENCY / SERVICES BUSINESS")
        lines.append(_summary_line("Business name", agency_business.get("business_name")))
        lines.append(_summary_line("Service offering", agency_business.get("service_offering")))
        lines.append(_summary_line("Client segment", agency_business.get("client_segment")))
        lines.append(_summary_line("Pricing model", agency_business.get("pricing_model")))
        lines.append(_summary_line("Team size", agency_business.get("team_size")))
        lines.append(_summary_line("Equity holders", agency_business.get("equity_holders")))
        lines.append("")
    w1_title = "W1 (Formation US — business name)" if is_agency else "W1 (Formation US)"
    lines.append(w1_title)
    lines.append(_summary_line("Company name", w1.get("proposed_company_name")))
    lines.append(_summary_line("Entity type", w1.get("entity_type_preference")))
    lines.append(_summary_line("Jurisdiction", w1.get("jurisdiction")))
    lines.append("")
    lines.append("W2")
    lines.append(_summary_line("Uses AI", w2.get("uses_ai")))
    lines.append(_summary_line("EU customers", w2.get("eu_customers")))
    lines.append(_summary_line("In sales conversations", w2.get("in_sales_conversations")))
    lines.append("")
    lines.append("W3 (Runway)")
    lines.append(_summary_line("Cash balance (USD)", w3.get("cash_balance_usd")))
    if w3.get("monthly_burn_usd") is not None:
        lines.append(_summary_line("Monthly burn (USD)", w3.get("monthly_burn_usd")))
    lines.append("")
    w4_title = "W4 (Agency profile)" if is_agency else "W4 (Product profile)"
    lines.append(w4_title)
    for key in (
        "startup_type",
        "delivery_model",
        "pricing_model",
        "delivery_motion",
        "primary_metric",
        "mvp_status",
        "uses_ai",
    ):
        if key in w4:
            if key == "mvp_status" and is_agency:
                label = "Service / offer status"
            else:
                label = key.replace("_", " ").title()
            lines.append(_summary_line(label, w4.get(key)))
    lines.append("")
    lines.append("W5 (Market & ICP)")
    lines.append(_summary_line("Industry", w5.get("industry")))
    lines.append(_summary_line("Geography", w5.get("geography")))
    icp = w5.get("icp_seeds") or {}
    if icp:
        lines.append(_summary_line("ICP customer", icp.get("customer")))
        lines.append(_summary_line("ICP problem", icp.get("problem")))
    lines.append(_summary_line("Differentiation", w5.get("differentiation")))
    if w5.get("icp_job_title") is not None or w5.get("icp_company_size") is not None:
        lines.append(_summary_line("ICP job title", w5.get("icp_job_title")))
        lines.append(_summary_line("ICP company size", w5.get("icp_company_size")))
        lines.append(_summary_line("ICP pain trigger", w5.get("icp_pain_trigger")))
    competitors = w5.get("competitor_seeds") or []
    if not competitors and research.ran and research.competitors:
        competitors = [
            {"name": h.name, "url": h.url, "relevance": h.relevance}
            for h in research.competitors
        ]
    if competitors:
        lines.append("  Competitors:")
        for i, hit in enumerate(competitors, start=1):
            if isinstance(hit, dict):
                name = hit.get("name")
                url = hit.get("url")
                rel = hit.get("relevance")
            else:
                name = getattr(hit, "name", None)
                url = getattr(hit, "url", None)
                rel = getattr(hit, "relevance", None)
            extra = []
            if url:
                extra.append(str(url))
            if rel:
                extra.append(str(rel))
            suffix = f" ({'; '.join(extra)})" if extra else ""
            lines.append(f"    {i}. {name or chr(0x2014)}{suffix}")
    market_note = w5.get("market_context_note") or research.market_notes
    if market_note:
        snippet = str(market_note).replace(chr(10), " ").strip()
        if len(snippet) > 300:
            snippet = snippet[:297] + "..."
        lines.append(f"  Market note: {snippet}")
    lines.append("")
    lines.append("W6 / W7 (GTM)")
    lines.append(_summary_line("Revenue status", w6.get("revenue_status")))
    lines.append(_summary_line("Goal", w6.get("goal")))
    lines.append(_summary_line("Messaging angle", w7.get("messaging_angle")))
    lines.append("")
    lines.append("INTAKE SEED")
    lines.append(_summary_line("Company name", intake.get("company_name")))
    lines.append(_summary_line("Entity type", intake.get("entity_type")))
    lines.append(_summary_line("Jurisdiction", intake.get("jurisdiction")))
    lines.append(_summary_line("Readiness", intake.get("readiness_score")))
    lines.append(_summary_line("Stage", intake.get("stage")))
    lines.append("")
    lines.append("MARKET RESEARCH")
    lines.append(_summary_line("Ran", research.ran))
    if not research.ran and research.skip_reason:
        lines.append(_summary_line("Skip reason", research.skip_reason))
    comp_count = len(research.competitors) if research.ran else len(competitors)
    lines.append(_summary_line("Competitor count", comp_count if (research.ran or competitors) else 0))
    return chr(10).join(lines)
