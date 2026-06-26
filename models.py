"""Pydantic models and Literal type aliases."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

Conversations = Literal["none", "1-5", "5-20", "20+"]
Evidence = Literal["assumption", "some-signal", "strong-evidence"]
MvpStatus = Literal["none", "building", "shipped"]
RevenueStatus = Literal["none", "pilots", "paying"]
Team = Literal["solo", "cofounders"]
Goal = Literal["lifestyle", "vc-scale"]
Commitment = Literal["exploring", "part-time", "full-time"]
MarketSize = Literal["niche", "growing", "large", "massive"]
WillingnessToPay = Literal["no-signal", "interest", "verbal-commit", "loi-or-paying"]
Differentiation = Literal["me-too", "some-edge", "strong-moat"]
FounderFit = Literal["exploring", "some-domain", "deep-expertise"]
EntityTypePreference = Literal["c-corp", "llc", "unsure"]

StartupType = Literal[
    "saas",
    "agency",
    "ai_product",
    "hardware",
    "fintech",
    "marketplace",
    "consumer",
    "other",
]
DeliveryModel = Literal["b2b", "b2c", "b2b2c", "services", "marketplace", "other"]

ResearchPurpose = Literal["competitors", "market_landscape", "alternatives", "pricing_signals"]


class IdeaValidationExtraction(BaseModel):
    problem: str
    customer: str
    solution: str
    customer_conversations: Conversations = "none"
    problem_evidence: Evidence = "assumption"
    willingness_to_pay: WillingnessToPay = "no-signal"
    market_size: MarketSize = "growing"
    differentiation: Differentiation = "some-edge"
    founder_market_fit: FounderFit = "exploring"
    mvp_status: MvpStatus = "none"
    revenue_status: RevenueStatus = "none"
    team: Team = "solo"
    goal: Goal = "vc-scale"
    commitment: Commitment = "exploring"


class StartupProfile(BaseModel):
    startup_type: StartupType = "other"
    delivery_model: DeliveryModel = "other"
    classification_rationale: str = ""


class WorkflowPrelude(BaseModel):
    entity_type_preference: EntityTypePreference | None = None
    industry: str | None = None
    geography: str | None = None
    uses_ai: bool | None = None
    eu_customers: bool | None = None
    in_sales_conversations: bool | None = None
    proposed_company_name: str | None = None
    founder_count_hint: int | None = None
    team_size_hint: int | None = None
    cash_balance_usd: float | None = None
    monthly_burn_usd: float | None = None
    icp_job_title: str | None = None
    icp_company_size: str | None = None
    icp_pain_trigger: str | None = None


class LLMExtractionPayload(BaseModel):
    idea: IdeaValidationExtraction
    workflow_prelude: WorkflowPrelude = Field(default_factory=WorkflowPrelude)


class TranscriptTurn(BaseModel):
    index: int
    theme: str
    question: str
    answer: str
    is_follow_up: bool = False


class SlotCompleteness(BaseModel):
    complete: bool
    missing: list[str] = Field(default_factory=list)
    follow_up_question: str | None = None


class ExaSearchRequest(BaseModel):
    query: str
    purpose: ResearchPurpose
    num_results: int = Field(default=5, ge=1, le=10)


class ResearchPlan(BaseModel):
    should_research: bool = True
    rationale: str = ""
    searches: list[ExaSearchRequest] = Field(default_factory=list)


class CompetitorHit(BaseModel):
    name: str
    url: str | None = None
    snippet: str | None = None
    relevance: str | None = None


class MarketResearchPreview(BaseModel):
    ran: bool = False
    skip_reason: str | None = None
    plan_rationale: str | None = None
    competitors: list[CompetitorHit] = Field(default_factory=list)
    market_notes: str | None = None
    sources: list[str] = Field(default_factory=list)
    search_count: int = 0


SuggestedRoute = Literal["validate-more", "form-now"]
ResearchMode = Literal["auto", "force"]


class InterviewResult(BaseModel):
    idea: IdeaValidationExtraction
    workflow_prelude: WorkflowPrelude
    transcript: list[TranscriptTurn]
    startup_profile: StartupProfile | None = None
    techniques_assessed: list[str] = Field(default_factory=list)
    workflow_inputs_ready: dict[str, Any] = Field(default_factory=dict)
    intake_seed: dict[str, Any] = Field(default_factory=dict)
    suggested_route: SuggestedRoute = "validate-more"
    assessment: dict[str, Any] | None = None
    market_research_preview: MarketResearchPreview = Field(default_factory=MarketResearchPreview)
