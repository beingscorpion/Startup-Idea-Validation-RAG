# StartupKit Idea Validation

An AI-powered CLI that runs a structured founder interview, extracts validation signals, and optionally researches the market — all in one session. Built for **StartupKit** to help US founders decide whether to keep validating or move toward formation.

The interview follows [**The Mom Test**](https://www.momtestbook.com/) principles: it asks about past behavior and concrete facts, not hypotheticals or polite encouragement.

---

## What it does

1. **Conducts a 6-question interview** — problem, customer discovery, market edge, product/revenue, founder context, and US formation readiness.
2. **Adapts questions to your startup type** — after Q1, the tool classifies you (SaaS, agency, AI product, fintech, marketplace, etc.) and tailors follow-up wording.
3. **Probes incomplete answers** — an LLM checks whether each answer covers required sub-parts and asks targeted follow-ups (up to 3 on Q1, 2 on other slots).
4. **Extracts structured data** — problem, customer, solution, validation enums, and workflow prelude fields (entity type, geography, compliance flags, ICP hints).
5. **Optionally runs market research** — uses [Exa](https://exa.ai/) to find competitors and landscape notes when signals warrant it.
6. **Produces a readiness summary** — readiness score, suggested route (`validate-more` or `form-now`), and pre-filled workflow inputs for downstream StartupKit steps.

---

## Quick start

### Prerequisites

- Python 3.11+
- A [Groq](https://console.groq.com/) API key (required)
- An [Exa](https://exa.ai/) API key (optional — only needed for market research)

### Install dependencies

```bash
pip install pydantic langchain-groq langchain-core langchain-exa groq
```

### Set environment variables

Create a `.env` file in the project parent directory or at the repo root. The loader checks both locations automatically.

```env
GROQ_API_KEY=your_groq_api_key_here
EXA_API_KEY=your_exa_api_key_here   # optional
```

You can also export variables in your shell:

```bash
export GROQ_API_KEY="your_groq_api_key_here"
export EXA_API_KEY="your_exa_api_key_here"
```

### Run the interview

From the parent folder (`idea val`):

```bash
python idea_validation/main.py
```

Or from inside this directory:

```bash
python main.py
```

Answer each question in the terminal. When the interview finishes, you'll see a structured summary on stdout.

---

## CLI options

| Flag | Description |
|------|-------------|
| `--model MODEL` | Groq chat model (default: `llama-3.3-70b-versatile`) |
| `--no-fallback` | Disable automatic fallback to alternate Groq models on rate limits or errors |
| `--with-research` | Force Exa market research after the interview |
| `--output PATH` | Save full `InterviewResult` JSON to a file |
| `--json` | Also print the full JSON result to stdout |

### Examples

```bash
# Standard interview
python main.py

# Save structured output for downstream tooling
python main.py --output results/my-idea.json

# Force market research even when auto-heuristics would skip it
python main.py --with-research --output results/with-research.json

# Use a specific model without fallback chain
python main.py --model llama-3.1-8b-instant --no-fallback
```

---

## Interview flow

```mermaid
flowchart TD
    A[Start CLI] --> B[Q1: Idea core]
    B --> C[Classify startup type]
    C --> D[Q2–Q6: Tailored questions]
    D --> E[Extract structured fields]
    E --> F{Research mode}
    F -->|auto / force| G[Exa web search]
    F -->|skip| H[Assemble result]
    G --> H
    H --> I[Print summary + optional JSON]
```

### The six question themes

| # | Theme | What it captures |
|---|--------|------------------|
| 1 | `idea_core` | Problem, customer, solution |
| 2 | `customer_discovery` | Conversation count, problem evidence, willingness to pay |
| 3 | `market_and_edge` | Market size, differentiation, founder-market fit |
| 4 | `product_and_revenue` | MVP / offer status, revenue signals |
| 5 | `founder_context` | Team, lifestyle vs VC-scale goal, time commitment |
| 6 | `formation_readiness` | Entity type, industry, geography, AI/EU/sales flags |

After Q1, questions are rephrased for your startup type (e.g. agency vs SaaS vs marketplace).

---

## Market research

Research runs in **auto** mode by default. It is skipped when:

- Problem, customer, or solution are incomplete
- There are zero customer conversations **and** problem evidence is still an assumption (unless `--with-research` is set)
- Auto-heuristics don't flag a need (strong evidence + clear differentiation + payment signal)
- `EXA_API_KEY` is missing
- The research planner decides the idea is too vague to search

When research runs, the tool plans up to **2 Exa searches**, synthesizes competitor hits and market notes, and attaches them to the result.

---

## Output

### Terminal summary

The CLI prints a human-readable report covering:

- Idea snapshot (problem, customer, solution)
- Startup profile and assessment (readiness score, verdict, suggested route)
- Validation techniques assessed
- Workflow blocks **W0–W7** (stage signals, formation, compliance, runway, product profile, market/ICP, GTM)
- Intake seed for downstream onboarding
- Market research status

### JSON (`InterviewResult`)

Use `--output` to persist the full structured result. Key top-level fields:

| Field | Description |
|-------|-------------|
| `idea` | Extracted validation enums and summaries |
| `workflow_prelude` | Formation, geography, compliance, ICP, runway hints |
| `transcript` | Full Q&A including follow-ups |
| `startup_profile` | Classified startup type and delivery model |
| `assessment` | Readiness score and recommendation (when StartupKit core is available) |
| `suggested_route` | `validate-more` or `form-now` |
| `workflow_inputs_ready` | Pre-filled inputs for StartupKit workflows W0–W7 |
| `intake_seed` | Onboarding seed (company name, entity type, jurisdiction, etc.) |
| `market_research_preview` | Competitors, market notes, sources |

---

## Project structure

```
idea_validation/
├── main.py        # CLI entry point
├── config.py      # Environment loading, model defaults, limits
├── models.py      # Pydantic schemas (InterviewResult, enums, etc.)
├── prompts.py     # System prompts, question scripts, playbooks
├── llm.py         # Groq client with model fallback chain
├── interview.py   # 6-question flow, completeness checks, extraction
├── research.py    # Conditional Exa market research
├── output.py      # Workflow assembly and summary formatting
└── README.md
```

---

## Configuration

### Default Groq model

`llama-3.3-70b-versatile`

### Fallback models

On rate limits, token errors, or model unavailability, the client automatically tries:

1. `llama-3.1-70b-versatile`
2. `llama-3.1-8b-instant`
3. `mixtral-8x7b-32768`

Override with the `GROQ_FALLBACK_MODELS` env var (comma-separated). Disable fallback entirely with `--no-fallback`.

### Scope

This tool is scoped to **US startups** — formation questions assume Delaware C-Corp or LLC and US geography.

---

## Integration with StartupKit

When run inside the full StartupKit monorepo, `output.py` can import `startupkit.core.services.idea_validation` to compute a formal readiness assessment and recommendation. In standalone use, the interview and extraction still work; the assessment block may be empty.

The `workflow_inputs_ready` and `intake_seed` fields are designed to feed directly into StartupKit formation, compliance, and GTM workflows without re-entering interview answers.

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `GROQ_API_KEY is not set` | Add the key to `.env` or export it in your shell |
| Research skipped (`missing_exa_api_key`) | Set `EXA_API_KEY` or use `--with-research` only after adding the key |
| Groq rate limits | Let fallback run (default), or retry later |
| Empty assessment fields | Expected in standalone mode without StartupKit core installed |

---

## License

Part of the StartupKit project. See the parent repository for license terms.
