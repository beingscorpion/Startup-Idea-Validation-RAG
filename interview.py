"""CLI interview flow: questions, extraction, and prelude enrichment."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .config import MAX_Q1_FOLLOWUPS, MAX_SLOT_FOLLOWUPS
from .llm import ask_llm, ask_structured
from .models import (
    IdeaValidationExtraction,
    LLMExtractionPayload,
    SlotCompleteness,
    StartupProfile,
    TranscriptTurn,
    WorkflowPrelude,
)
from .prompts import (
    CLASSIFICATION_SYSTEM_PROMPT,
    COMPLETENESS_SYSTEM_PROMPT,
    EXTRACTION_SYSTEM_PROMPT,
    FORMATION_PRELUDE_EXTRACTION_PROMPT,
    INTERVIEWER_SYSTEM_PROMPT,
    QUESTIONS,
    QUESTION_PLAYBOOKS,
    QUESTION_THEMES,
    SLOT_REQUIRED_PARTS,
)


@dataclass
class InterviewRun:
    payload: LLMExtractionPayload
    transcript: list[TranscriptTurn]
    startup_profile: StartupProfile | None


# ── Transcript helpers ────────────────────────────────────────────────────────

def format_transcript_for_llm(transcript: list[TranscriptTurn]) -> str:
    lines: list[str] = []
    for turn in transcript:
        label = "Follow-up" if turn.is_follow_up else f"Q{turn.index} ({turn.theme})"
        lines.append(f"{label}: {turn.question}")
        lines.append(f"Founder: {turn.answer}")
        lines.append("")
    return "\n".join(lines).strip()


def transcript_slot_text(
    transcript: list[TranscriptTurn], theme: str, *, primary_only: bool = False
) -> str:
    parts: list[str] = []
    for turn in transcript:
        if turn.theme != theme:
            continue
        if primary_only and turn.is_follow_up:
            continue
        if turn.answer.strip():
            parts.append(turn.answer.strip())
    return "\n\n".join(parts)


# ── Prelude hints ─────────────────────────────────────────────────────────────

_US_STATE_NAMES = (
    "Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado", "Connecticut",
    "Delaware", "Florida", "Georgia", "Hawaii", "Idaho", "Illinois", "Indiana", "Iowa",
    "Kansas", "Kentucky", "Louisiana", "Maine", "Maryland", "Massachusetts", "Michigan",
    "Minnesota", "Mississippi", "Missouri", "Montana", "Nebraska", "Nevada",
    "New Hampshire", "New Jersey", "New Mexico", "New York", "North Carolina",
    "North Dakota", "Ohio", "Oklahoma", "Oregon", "Pennsylvania", "Rhode Island",
    "South Carolina", "South Dakota", "Tennessee", "Texas", "Utah", "Vermont",
    "Virginia", "Washington", "West Virginia", "Wisconsin", "Wyoming",
)
_US_STATE_ABBR = (
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL", "IN",
    "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV",
    "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN",
    "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
)
_US_STATE_PATTERN = "|".join(re.escape(s) for s in _US_STATE_NAMES + _US_STATE_ABBR)


def _text_has_us_city_or_state(text: str) -> bool:
    if not text.strip():
        return False
    lower = text.lower()
    if "united states" in lower or re.search(r"\busa\b", lower) or " u.s." in lower:
        return True
    if re.search(rf"\b(?:{_US_STATE_PATTERN})\b", text, re.IGNORECASE):
        return True
    if re.search(
        rf"\b[A-Za-z][a-z]+(?:\s+[A-Za-z][a-z]+)?\s*,\s*(?:{_US_STATE_PATTERN})\b",
        text,
        re.IGNORECASE,
    ):
        return True
    return False


def _extract_team_size_from_text(text: str) -> int | None:
    if not text.strip():
        return None
    m = re.search(r"team of (\d+)", text, re.IGNORECASE)
    if m:
        return int(m.group(1))
    m = re.search(r"(\d+)\s+people", text, re.IGNORECASE)
    if m:
        return int(m.group(1))
    return None


def _extract_brand_name_from_text(text: str) -> str | None:
    if not text.strip():
        return None
    patterns: list[tuple[str, int, int]] = [
        (r"Name:\s*([^\n.;]+)", 1, 0),
        (r"working name:\s*([^\n.;]+)", 1, re.IGNORECASE),
        (
            r"\b([A-Za-z][A-Za-z0-9]*(?:\s+[A-Za-z][A-Za-z0-9]*){0,3}\s+Studio)\b",
            1,
            0,
        ),
        (
            r"I run (?:a [^,]+,\s*)?([A-Z][A-Za-z0-9]+(?:\s+[A-Z][A-Za-z0-9]+){0,3})",
            1,
            0,
        ),
        (r",\s*([A-Z][\w\s]+Studio)\b", 1, 0),
    ]
    for pattern, group, flags in patterns:
        m = re.search(pattern, text, flags)
        if m:
            name = m.group(group).strip().rstrip(",")
            if name and len(name) >= 2:
                return name
    return None


def _extract_brand_name_from_transcript(transcript: list[TranscriptTurn]) -> str | None:
    idea_primary = transcript_slot_text(transcript, "idea_core", primary_only=True)
    for chunk in (idea_primary, format_transcript_for_llm(transcript)):
        name = _extract_brand_name_from_text(chunk)
        if name:
            return name
    return None


def _parse_founder_count_hint_from_transcript(transcript: list[TranscriptTurn]) -> int | None:
    text = transcript_slot_text(transcript, "founder_context", primary_only=False)
    if not text.strip():
        return None
    lower = text.lower()
    if re.search(r"\bsolo\b", lower) and "co-founder" not in lower and "cofounder" not in lower:
        return 1
    word_to_n = {
        "one": 1,
        "two": 2,
        "three": 3,
        "four": 4,
        "five": 5,
    }
    for word, n in word_to_n.items():
        if re.search(rf"\b{word}\s+partners?\b", lower):
            return n
    m = re.search(r"\b(\d+)\s+partners?\b", lower)
    if m:
        return int(m.group(1))
    return None


def _deterministic_us_prelude_hints(text: str) -> WorkflowPrelude:
    if not text.strip():
        return WorkflowPrelude()
    lower = text.lower()
    hints = WorkflowPrelude()

    if re.search(r"\bc-?corp\b", lower) or "delaware" in lower and "corp" in lower:
        hints.entity_type_preference = "c-corp"
    elif re.search(r"\bllc\b", lower):
        hints.entity_type_preference = "llc"

    name_label = re.search(r"Name:\s*([^\n.;]+)", text, re.IGNORECASE)
    if name_label:
        hints.proposed_company_name = name_label.group(1).strip()

    if hints.proposed_company_name is None:
        name_match = re.search(
            r"\b([A-Za-z][A-Za-z0-9]{0,30}(?:\s+[A-Za-z][A-Za-z0-9]{0,30}){0,3})\s+(?:Inc\.?|LLC)\b",
            text,
        )
        if name_match:
            hints.proposed_company_name = name_match.group(0).strip()

    industry_match = re.search(r"Industry:\s*([^\n.;]+)", text, re.IGNORECASE)
    if industry_match:
        hints.industry = industry_match.group(1).strip()

    geo_match = re.search(
        rf"\b([A-Za-z][a-z]+(?:\s+[A-Za-z][a-z]+)?)\s*,?\s*({_US_STATE_PATTERN})\b",
        text,
        re.IGNORECASE,
    )
    if geo_match:
        city = geo_match.group(1).strip()
        region = geo_match.group(2).strip()
        hints.geography = f"{city}, {region}"
    elif "united states" in lower or re.search(r"\busa\b", lower):
        hints.geography = "United States"

    if (
        re.search(r"\bAI\b", text)
        or "artificial intelligence" in lower
        or "uses ai" in lower
        or "rough cuts" in lower
        or re.search(r"ai for", lower)
    ):
        hints.uses_ai = True
    if (
        re.search(r"\bEU\b", text)
        or "europe" in lower
        or "european" in lower
        or "germany" in lower
        or "customers abroad" in lower
        or "eu client" in lower
        or re.search(r"\bUK\b", text)
    ):
        hints.eu_customers = True
    if (
        "sales conversation" in lower
        or "sales conversations" in lower
        or "active sales" in lower
        or re.search(r"\bin sales\b", lower)
        or "enterprise sales" in lower
        or re.search(r"\b(\d+)\s+prospects\b", lower)
    ):
        hints.in_sales_conversations = True

    team_size = _extract_team_size_from_text(text)
    if team_size is not None:
        hints.team_size_hint = team_size

    return hints


def merge_prelude(
    base: WorkflowPrelude, overlay: WorkflowPrelude, *, later_wins: bool = False
) -> WorkflowPrelude:
    data = base.model_dump()
    for key, value in overlay.model_dump().items():
        if value is None:
            continue
        if isinstance(value, str) and not value.strip():
            continue
        current = data.get(key)
        if later_wins or current is None or (isinstance(current, str) and not str(current).strip()):
            data[key] = value
    return WorkflowPrelude(**data)


def _extract_prelude_hints_from_transcript(transcript: list[TranscriptTurn]) -> WorkflowPrelude:
    full_text = format_transcript_for_llm(transcript)
    idea_primary = transcript_slot_text(transcript, "idea_core", primary_only=True)
    formation_primary = transcript_slot_text(
        transcript, "formation_readiness", primary_only=True
    )
    merged = WorkflowPrelude()
    for chunk in (full_text, idea_primary, formation_primary):
        merged = merge_prelude(
            merged, _deterministic_us_prelude_hints(chunk), later_wins=True
        )
    return merged


def prelude_us_jurisdiction_signals(
    prelude: WorkflowPrelude, formation_text: str = ""
) -> bool:
    if prelude.entity_type_preference in ("c-corp", "llc"):
        return True
    if prelude.geography and prelude.geography.strip():
        return True
    return _text_has_us_city_or_state(formation_text)


# ── Extraction ────────────────────────────────────────────────────────────────

def _extract_formation_prelude(
    *,
    model: str,
    transcript: list[TranscriptTurn],
) -> WorkflowPrelude:
    from langchain_core.messages import HumanMessage, SystemMessage

    primary = transcript_slot_text(transcript, "formation_readiness", primary_only=True)
    full = transcript_slot_text(transcript, "formation_readiness", primary_only=False)
    human = (
        "Formation slot (formation_readiness) transcript excerpt.\n\n"
        f"PRIMARY answer (authoritative):\n{primary or '(none)'}\n\n"
        f"Full slot (primary + follow-ups):\n{full or '(none)'}"
    )
    return ask_structured(
        [
            SystemMessage(content=FORMATION_PRELUDE_EXTRACTION_PROMPT),
            HumanMessage(content=human),
        ],
        model=model,
        schema=WorkflowPrelude,
        temperature=0,
    )


def _enrich_workflow_prelude(
    prelude: WorkflowPrelude,
    *,
    model: str,
    transcript: list[TranscriptTurn],
) -> WorkflowPrelude:
    extracted = _extract_formation_prelude(model=model, transcript=transcript)
    merged = merge_prelude(prelude, extracted)
    primary_text = transcript_slot_text(transcript, "formation_readiness", primary_only=True)
    full_text = transcript_slot_text(transcript, "formation_readiness", primary_only=False)
    merged = merge_prelude(merged, _deterministic_us_prelude_hints(primary_text))
    merged = merge_prelude(merged, _deterministic_us_prelude_hints(full_text))
    brand = _extract_brand_name_from_transcript(transcript)
    if brand:
        merged = merge_prelude(merged, WorkflowPrelude(proposed_company_name=brand))
    merged = merge_prelude(merged, _extract_prelude_hints_from_transcript(transcript))
    fc_hint = _parse_founder_count_hint_from_transcript(transcript)
    if fc_hint is not None:
        merged = merge_prelude(merged, WorkflowPrelude(founder_count_hint=fc_hint))
    if merged.geography is None:
        us_signal = (
            merged.entity_type_preference in ("c-corp", "llc")
            or _text_has_us_city_or_state(primary_text)
            or _text_has_us_city_or_state(full_text)
        )
        if us_signal:
            merged = merged.model_copy(update={"geography": "United States"})
    return merged


def _extract_structured(
    *,
    model: str,
    transcript: list[TranscriptTurn],
) -> LLMExtractionPayload:
    from langchain_core.messages import HumanMessage, SystemMessage

    human = f"Interview transcript:\n\n{format_transcript_for_llm(transcript)}"
    return ask_structured(
        [SystemMessage(content=EXTRACTION_SYSTEM_PROMPT), HumanMessage(content=human)],
        model=model,
        schema=LLMExtractionPayload,
        temperature=0,
    )


# ── Question delivery ─────────────────────────────────────────────────────────

def _merge_slot_answers(answers: list[str]) -> str:
    parts = [a.strip() for a in answers if a.strip()]
    return "\n\n".join(parts)


def resolve_question(theme: str, base_question: str, startup_profile: StartupProfile | None) -> str:
    if startup_profile is None or theme == "idea_core":
        return base_question
    playbooks = QUESTION_PLAYBOOKS.get(startup_profile.startup_type, QUESTION_PLAYBOOKS["other"])
    return playbooks.get(theme, base_question)


def classify_startup_type(
    *,
    model: str,
    q1_answer: str,
) -> StartupProfile:
    from langchain_core.messages import HumanMessage, SystemMessage

    human = f"Founder answer to question 1 (problem, customer, solution):\n\n{q1_answer}"
    return ask_structured(
        [SystemMessage(content=CLASSIFICATION_SYSTEM_PROMPT), HumanMessage(content=human)],
        model=model,
        schema=StartupProfile,
        temperature=0,
    )


def assess_slot_completeness(
    *,
    model: str,
    theme: str,
    main_question: str,
    answers_so_far: list[str],
    required_parts: list[str],
) -> SlotCompleteness:
    from langchain_core.messages import HumanMessage, SystemMessage

    merged = _merge_slot_answers(answers_so_far)
    human = (
        f"Theme: {theme}\n"
        f"Main question: {main_question}\n"
        f"Required sub-parts: {', '.join(required_parts)}\n\n"
        f"Founder answer(s) so far:\n{merged}"
    )
    return ask_structured(
        [SystemMessage(content=COMPLETENESS_SYSTEM_PROMPT), HumanMessage(content=human)],
        model=model,
        schema=SlotCompleteness,
        temperature=0,
    )


def collect_slot_answer(
    *,
    model: str,
    slot_index: int,
    theme: str,
    delivered_question: str,
    hard_gate: bool,
) -> tuple[str, list[TranscriptTurn]]:
    required_parts = SLOT_REQUIRED_PARTS.get(theme, [])
    max_followups = MAX_Q1_FOLLOWUPS if hard_gate else MAX_SLOT_FOLLOWUPS
    q_num = slot_index + 1

    first_answer = input("Your answer: ").strip()

    answers: list[str] = [first_answer]
    turns: list[TranscriptTurn] = [
        TranscriptTurn(
            index=q_num,
            theme=theme,
            question=delivered_question,
            answer=first_answer,
            is_follow_up=False,
        )
    ]
    followup_count = 0

    while True:
        assessment = assess_slot_completeness(
            model=model,
            theme=theme,
            main_question=delivered_question,
            answers_so_far=answers,
            required_parts=required_parts,
        )
        if assessment.complete:
            break
        if followup_count >= max_followups:
            break
        follow_up = (assessment.follow_up_question or "").strip()
        if not follow_up:
            break
        print(follow_up)
        print()
        extra = input("Your answer: ").strip()
        answers.append(extra)
        turns.append(
            TranscriptTurn(
                index=q_num,
                theme=theme,
                question=follow_up,
                answer=extra,
                is_follow_up=True,
            )
        )
        followup_count += 1

    merged_answer = _merge_slot_answers(answers)
    return merged_answer, turns


def deliver_question(
    *,
    model: str,
    base_question: str,
    prior_transcript: list[TranscriptTurn],
    startup_profile: StartupProfile | None = None,
) -> str:
    from langchain_core.messages import HumanMessage, SystemMessage

    context = format_transcript_for_llm(prior_transcript) if prior_transcript else "(first question)"
    profile_note = ""
    if startup_profile is not None:
        profile_note = (
            f"\nStartup profile: type={startup_profile.startup_type}, "
            f"delivery={startup_profile.delivery_model}. "
            f"Keep wording aligned with this business model.\n"
        )
    human = (
        f"Prior transcript:\n{context}\n{profile_note}\n"
        f"Deliver this question (rephrase naturally, same intent):\n{base_question}"
    )
    return ask_llm(
        [SystemMessage(content=INTERVIEWER_SYSTEM_PROMPT), HumanMessage(content=human)],
        model=model,
        temperature=0.4,
    )


# ── Interview loop ────────────────────────────────────────────────────────────

def run_interview(*, model: str) -> InterviewRun:
    transcript: list[TranscriptTurn] = []
    startup_profile: StartupProfile | None = None

    for idx, (theme, base_q) in enumerate(zip(QUESTION_THEMES, QUESTIONS)):
        question_for_turn = (
            resolve_question(theme, base_q, startup_profile) if startup_profile else base_q
        )
        delivered = deliver_question(
            model=model,
            base_question=question_for_turn,
            prior_transcript=transcript,
            startup_profile=startup_profile,
        )
        print(delivered)
        print()

        merged_answer, slot_turns = collect_slot_answer(
            model=model,
            slot_index=idx,
            theme=theme,
            delivered_question=delivered,
            hard_gate=(idx == 0),
        )
        transcript.extend(slot_turns)

        if idx == 0:
            startup_profile = classify_startup_type(
                model=model,
                q1_answer=merged_answer,
            )

    print("Extracting structured fields...\n")
    payload = _extract_structured(model=model, transcript=transcript)
    payload.workflow_prelude = _enrich_workflow_prelude(
        payload.workflow_prelude,
        model=model,
        transcript=transcript,
    )
    return InterviewRun(
        payload=payload,
        transcript=transcript,
        startup_profile=startup_profile,
    )
