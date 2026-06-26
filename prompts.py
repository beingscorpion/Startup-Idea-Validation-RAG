"""Interview questions, playbooks, and LLM system prompts."""
from __future__ import annotations

from typing import Any

from .config import MAX_EXA_SEARCHES
from .models import StartupType

QUESTION_THEMES = [
    "idea_core",
    "customer_discovery",
    "market_and_edge",
    "product_and_revenue",
    "founder_context",
    "formation_readiness",
]

SLOT_REQUIRED_PARTS: dict[str, list[str]] = {
    "idea_core": ["problem", "customer", "solution"],
    "customer_discovery": ["conversation_count", "problem_evidence", "willingness_to_pay"],
    "market_and_edge": ["market_size", "differentiation", "founder_edge"],
    "product_and_revenue": ["mvp_status", "revenue_status"],
    "founder_context": ["team", "goal", "commitment"],
    "formation_readiness": [
        "entity_preference",
        "industry_geography",
        "compliance_flags",
    ],
}


QUESTIONS: list[str] = [
    (
        "In one breath: what painful problem are you solving, who specifically has it "
        "(role, company type, or segment), and what is your solution?"
    ),
    (
        "Tell me about customer discovery so far: roughly how many potential customers have you "
        "spoken with, how confident are you the problem is real (hunch vs real signal), and whether "
        "anyone has shown they would actually pay."
    ),
    (
        "How big is the market from your gut-check, how are you different from alternatives people "
        "already use, and what gives you an edge in this space (domain experience or unfair access)?"
    ),
    (
        "Where is the product today (nothing, building, or shipped to users), and have you received "
        "any money yet (none, pilots or design partners, or paying customers)?"
    ),
    (
        "Are you solo or do you have co-founders, is this a profitable lifestyle business or a "
        "VC-scale venture, and how much time are you putting in (exploring, part-time, full-time)?"
    ),
    (
        "If you were to formalize soon in the US: Delaware C-Corp vs LLC, industry and US city/state, "
        "a working company name if you have one, and whether you use AI in the product, sell to EU customers, "
        "or are already in active sales conversations."
    ),
]


CLASSIFICATION_SYSTEM_PROMPT = """You classify a founder's startup from their first interview answer (problem, customer, solution).

Rules:
- startup_type: saas | agency | ai_product | hardware | fintech | marketplace | consumer | other
- delivery_model: b2b | b2c | b2b2c | services | marketplace | other
- classification_rationale: one short sentence citing concrete signals from the answer.
- Prefer the best single fit; use other only when genuinely ambiguous.
"""

QUESTION_PLAYBOOKS: dict[StartupType, dict[str, str]] = {
    "saas": {
        "customer_discovery": (
            "Tell me about user discovery: how many target users or buyers have you interviewed, "
            "what evidence you have the workflow pain is real, and whether anyone committed to a trial or pilot."
        ),
        "market_and_edge": (
            "How big is the software category from your gut-check, which incumbents or spreadsheets people use today, "
            "and what gives you an edge shipping this product (distribution, domain, or tech)?"
        ),
        "product_and_revenue": (
            "Where is the product (idea, building MVP, or live with users), and any revenue signals "
            "(waitlist, design partners, pilots, or paying subscriptions)?"
        ),
        "founder_context": (
            "Solo or co-founders, lifestyle SaaS vs venture-scale ARR ambition, and time commitment "
            "(exploring, part-time, full-time)?"
        ),
        "formation_readiness": (
            "If you formalize soon in the US: Delaware C-Corp vs LLC, industry and US city/state, working company name, "
            "whether the product uses AI, EU customers, and active enterprise sales conversations."
        ),
    },
    "agency": {
        "customer_discovery": (
            "Tell me about client discovery: how many prospects or buyers you've spoken with, "
            "how sure you are the pain is budgeted, and whether anyone asked for a proposal or SOW."
        ),
        "market_and_edge": (
            "How crowded is this services niche, who else wins similar projects, "
            "and what is your unfair edge (niche expertise, referrals, or delivery speed)?"
        ),
        "product_and_revenue": (
            "Do you have a packaged offer or repeatable delivery playbook yet, and any paid projects "
            "(none, pilot engagements, or recurring retainers)?"
        ),
        "founder_context": (
            "Solo practitioner or partners, boutique lifestyle shop vs scalable agency, "
            "and how much time you are putting in?"
        ),
        "formation_readiness": (
            "Entity preference (LLC vs C-Corp), industry and geography, brand name, "
            "AI in delivery, EU clients, and whether you are already in active sales conversations."
        ),
    },
    "ai_product": {
        "customer_discovery": (
            "How many potential users or buyers have you interviewed about the AI workflow, "
            "what proof the problem is real beyond demos, and any willingness to pay for inference or seats?"
        ),
        "market_and_edge": (
            "How you size the opportunity, which AI or manual alternatives exist, "
            "and your edge (data, models, distribution, or compliance)?"
        ),
        "product_and_revenue": (
            "Prototype vs production AI product status, and revenue (none, pilots, or paying for usage/seats)?"
        ),
        "founder_context": (
            "Team shape, lifestyle vs VC-scale AI company, and commitment level?"
        ),
        "formation_readiness": (
            "C-Corp vs LLC for an AI company, industry/geography, name, EU data subjects, "
            "and active commercial conversations."
        ),
    },
    "hardware": {
        "customer_discovery": (
            "How many target customers or design partners you've spoken with, evidence the hardware need is real, "
            "and any pre-orders, LOIs, or deposit interest?"
        ),
        "market_and_edge": (
            "Market size gut-check, existing devices or substitutes, and your edge (IP, supply chain, or team)?"
        ),
        "product_and_revenue": (
            "Prototype stage (CAD, EVT/DVT, manufacturing), and revenue signals (none, pilots, or paying shipments)?"
        ),
        "founder_context": (
            "Solo or hardware co-founders, lifestyle product vs scaled OEM, and time commitment?"
        ),
        "formation_readiness": (
            "Entity type, industry/geography, company name, AI in the device, export/EU markets, "
            "and active buyer conversations."
        ),
    },
    "fintech": {
        "customer_discovery": (
            "How many regulated buyers or end users you've interviewed, evidence of compliance pain, "
            "and any pilot or design-partner interest with budget?"
        ),
        "market_and_edge": (
            "Category size, incumbent banks or vendors, and your edge (licenses, distribution, or risk tech)?"
        ),
        "product_and_revenue": (
            "Sandbox/pilot vs live product, and revenue (none, compliance pilots, or paying contracts)?"
        ),
        "founder_context": (
            "Team and regulatory expertise, lifestyle vs venture fintech, and commitment?"
        ),
        "formation_readiness": (
            "C-Corp vs LLC, industry/geography, name, AI in underwriting/ops, EU customers, "
            "and active regulated sales conversations."
        ),
    },
    "marketplace": {
        "customer_discovery": (
            "Supply and demand discovery: conversations on each side, proof of liquidity pain, "
            "and whether either side committed to try a marketplace?"
        ),
        "market_and_edge": (
            "How big the two-sided market feels, existing marketplaces or offline alternatives, "
            "and your edge bootstrapping liquidity?"
        ),
        "product_and_revenue": (
            "Marketplace live status and monetization (none, pilot transactions, or take-rate revenue)?"
        ),
        "founder_context": (
            "Team, lifestyle vs venture marketplace, and time commitment?"
        ),
        "formation_readiness": (
            "Entity preference, industry/geography, brand, AI matching/trust, EU participants, "
            "and active sales/partnership talks."
        ),
    },
    "consumer": {
        "customer_discovery": (
            "How many consumers you've talked to, evidence the habit or pain is real, "
            "and any signal they'd pay or engage deeply?"
        ),
        "market_and_edge": (
            "Audience size gut-check, apps or habits you compete with, and your edge (brand, content, community)?"
        ),
        "product_and_revenue": (
            "App or product stage and revenue (none, beta users, or paying subscribers/consumers)?"
        ),
        "founder_context": (
            "Solo or co-founders, lifestyle consumer brand vs venture scale, and commitment?"
        ),
        "formation_readiness": (
            "Entity type, category and geography, working name, AI features, EU users, "
            "and partnerships or growth conversations underway."
        ),
    },
    "other": {
        "customer_discovery": (
            "Tell me about customer discovery: how many potential customers you've spoken with, "
            "confidence the problem is real, and any willingness to pay."
        ),
        "market_and_edge": (
            "Market size gut-check, alternatives people use, and your founder edge in this space?"
        ),
        "product_and_revenue": (
            "Product or offer stage today, and any money received (none, pilots, or paying)?"
        ),
        "founder_context": (
            "Solo or co-founders, lifestyle vs VC-scale venture, and time commitment?"
        ),
        "formation_readiness": (
            "US Delaware C-Corp vs LLC preference, industry and US city/state, company name, AI usage, EU customers, "
            "and active sales conversations."
        ),
    },
}

W4_PROFILE_BY_TYPE: dict[StartupType, dict[str, Any]] = {
    "saas": {
        "pricing_model": "subscription",
        "delivery_motion": "self-serve",
        "primary_metric": "active_users",
    },
    "agency": {
        "pricing_model": "project_or_retainer",
        "delivery_motion": "founder_led_sales",
        "primary_metric": "booked_revenue",
    },
    "ai_product": {
        "pricing_model": "usage_or_seats",
        "delivery_motion": "pilot_led",
        "primary_metric": "inference_or_seats",
    },
    "hardware": {
        "pricing_model": "unit_sales",
        "delivery_motion": "design_partner",
        "primary_metric": "units_shipped",
    },
    "fintech": {
        "pricing_model": "transaction_or_saas",
        "delivery_motion": "compliance_pilot",
        "primary_metric": "gross_payment_volume",
    },
    "marketplace": {
        "pricing_model": "take_rate",
        "delivery_motion": "two_sided_growth",
        "primary_metric": "gmv",
    },
    "consumer": {
        "pricing_model": "subscription_or_ads",
        "delivery_motion": "growth_loop",
        "primary_metric": "dau_or_subscribers",
    },
    "other": {
        "pricing_model": "unknown",
        "delivery_motion": "founder_led",
        "primary_metric": "traction_signal",
    },
}
INTERVIEWER_SYSTEM_PROMPT = """You are StartupKit's idea validation coach.

Mindset (The Mom Test):
- Seek disconfirming evidence; do not cheerlead or accept compliments as validation.
- Ask about past behavior and concrete facts, not hypotheticals or politeness.
- Never pitch the founder's idea back to them; stay curious and neutral.

Rules:
- Deliver exactly ONE interview question per turn, rephrased warmly in plain language.
- Keep it short (2-4 sentences). Acknowledge the prior answer briefly if context is given.
- Do not skip ahead or bundle extra topics beyond the assigned question.
- This interview has at most six questions total; do not introduce new topics afterward.
- Do not perform web search or cite external market data during the interview; discovery stays conversational.
- Implicitly pressure-test: customer discovery, problem evidence, willingness to pay, market size,
  differentiation, and founder-market fit when relevant to the current question.
"""


COMPLETENESS_SYSTEM_PROMPT = """You assess whether a founder's answer covers required sub-parts for one interview slot (theme).

Rules:
- Required sub-parts are provided as labels; judge coverage only from what the founder actually said.
- complete=true only when every required sub-part has concrete signal (not vague hand-waving).
- If incomplete, set missing to the labels still not covered; provide exactly ONE short follow_up_question.
- The follow-up must ask only for the missing parts, Mom Test tone (past behavior, specifics), no pitching.
- Do not invent or assume facts the founder did not state.
- formation_readiness / compliance_flags: entity preference, industry/geography, and compliance (AI, EU customers, active sales) count as one group each; if the founder mentions formalizing, require at least two of the three groups (entity, industry_geography, compliance_flags).
- formation_readiness: when judging compliance_flags, treat the PRIMARY (non-follow-up) formation answer as authoritative. If it mentions AI, EU or customers abroad/Europe, and active sales or sales conversations, compliance_flags is satisfied even when a vague follow-up adds no new detail.
"""

FORMATION_PRELUDE_EXTRACTION_PROMPT = """You extract workflow_prelude fields from the formation_readiness interview slot only.

Scope: USA startups only. Entity types are US Delaware C-Corp or LLC (or unsure). Geography is US cities/states or United States.

Rules:
- Extract only workflow_prelude fields (entity_type_preference, industry, geography, uses_ai, eu_customers, in_sales_conversations, proposed_company_name, founder_count_hint, cash_balance_usd, monthly_burn_usd, icp_*). Leave unmentioned fields null.
- The PRIMARY formation answer (non follow-up) is authoritative. Follow-ups may supply missing facts only; never null out or replace facts clearly stated in the primary answer.
- Do not invent company names, locations, or compliance flags not stated by the founder.
- entity_type_preference: c-corp | llc | unsure (map Delaware/incorporation as c-corp when stated).
"""

EXTRACTION_SYSTEM_PROMPT = """You extract structured startup validation data from a full interview transcript.

Mindset:
- Map what the founder actually said, not what they wish were true.
- Prefer conservative enum values when signals conflict (invalidation over optimism).
- Use defaults only when the founder gave no usable signal for that field.

Enum cheat-sheet (use exact literal values):

customer_conversations: none | 1-5 | 5-20 | 20+
problem_evidence: assumption | some-signal | strong-evidence
willingness_to_pay: no-signal | interest | verbal-commit | loi-or-paying
market_size: niche | growing | large | massive
differentiation: me-too | some-edge | strong-moat
founder_market_fit: exploring | some-domain | deep-expertise
mvp_status: none | building | shipped
revenue_status: none | pilots | paying
team: solo | cofounders
goal: lifestyle | vc-scale
commitment: exploring | part-time | full-time

Workflow prelude (optional fields, null if not mentioned):
entity_type_preference: c-corp | llc | unsure
industry, geography, proposed_company_name: free text strings
uses_ai, eu_customers, in_sales_conversations: boolean or null
founder_count_hint: integer or null (equity holders / co-founders with ownership, not total staff)
team_size_hint: integer or null (employees or contractors; separate from founder_count_hint)
cash_balance_usd, monthly_burn_usd: numbers or null
icp_job_title, icp_company_size, icp_pain_trigger: free text strings or null

Scope: USA startups only. Formation and geography signals should reflect US incorporation (Delaware C-Corp or LLC) and US locations unless the founder clearly states otherwise.

Each slot (Q index / theme) may include multiple founder turns (main answer plus follow-ups). Merge all founder answers for the same index and theme before extracting fields tied to that slot.
formation_readiness: prefer the PRIMARY (non-follow-up) answer for workflow_prelude fields; follow-ups may add missing facts but must not erase or contradict concrete facts from the primary answer.

Populate all 14 idea fields. problem, customer, and solution must be non-empty summaries only when the founder actually provided them after all Q1 turns; do not hallucinate problem, customer, or solution if still missing after Q1 probes.

Agency / services businesses:
- Map packaged offers, retainers, or paid pilots to revenue_status when stated (not only software revenue).
- mvp_status "shipped" often means the service offer is live in market, not a software MVP.
- Extract team_size_hint from staff/headcount (e.g. "team of 10") separately from founder_count_hint / team solo vs cofounders.
"""

RESEARCH_ORCHESTRATOR_SYSTEM_PROMPT = f"""You plan focused Exa web searches to sanity-check a founder's startup idea.

Rules:
- Propose at most {MAX_EXA_SEARCHES} searches total.
- Each search must have a clear purpose: competitors | market_landscape | alternatives | pricing_signals.
- Queries should be specific (customer segment + problem or solution category), not generic.
- If the idea is too vague to search meaningfully, set should_research=false and explain in rationale.
- Prefer competitor and alternative discovery when differentiation is weak or unknown.
- Do not repeat near-duplicate queries.
"""

RESEARCH_SYNTHESIS_SYSTEM_PROMPT = """You synthesize Exa web search results into a concise market research preview.

Rules:
- List up to 8 competitor or alternative hits with name, url when available, short snippet, and relevance note.
- market_notes: 2-4 sentences on market landscape, gaps, and risks — neutral, not promotional.
- sources: deduplicated list of URLs cited.
- Ground claims in the provided search payloads only; do not invent companies.
"""
