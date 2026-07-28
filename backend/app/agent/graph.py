"""The complaint intake graph.

                        ┌──────────────┐
      START ───────────▶│   extract    │  gemma2-9b-it, JSON extraction
                        └──────┬───────┘
                               │ (nothing extractable → END)
                        ┌──────▼───────┐
                        │  normalize   │  no LLM: enum coercion, date parsing,
                        └──────┬───────┘  cross-field validation
                   ┌───────────┴───────────┐   ← fan-out, these run concurrently
            ┌──────▼───────┐        ┌──────▼───────┐
            │check_complete│        │scan_duplicate│  no LLM: SQL + rapidfuzz
            └──────┬───────┘        └──────┬───────┘
                   └───────────┬───────────┘   ← fan-in
                        ┌──────▼───────┐
                        │ assess_risk  │  llama-3.3-70b, sees duplicate history
                        └──────┬───────┘
                        ┌──────▼───────┐
                        │   rca_capa   │  llama-3.3-70b, sees the risk verdict
                        └──────┬───────┘
                        ┌──────▼───────┐
                        │  summarize   │  gemma2-9b-it
                        └──────┬───────┘
                             END

Why a graph and not a for-loop: `check_completeness` and `scan_duplicates` have no
dependency on each other, so LangGraph runs them in the same superstep and the
user waits for one of them, not both. Everything downstream genuinely depends on
what came before -- `assess_risk` is deliberately placed after duplicate detection
so a recurring defect can escalate its own risk level.

Node names deliberately differ from the state keys they write (`assess_risk`
-> `risk`): LangGraph rejects a node whose name collides with a state key.
"""

from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from app.agent.nodes import (
    completeness_check,
    duplicate_scan,
    extract_fields,
    normalize,
    risk_assessment,
    root_cause_capa,
    summarize,
)
from app.agent.state import IntakeState

# Ordered pipeline shown in the UI so the user can see what is coming.
PIPELINE = [
    {"id": "extract", "label": "Extract fields"},
    {"id": "normalize", "label": "Validate & normalise"},
    {"id": "check_completeness", "label": "Completeness check"},
    {"id": "scan_duplicates", "label": "Duplicate detection"},
    {"id": "assess_risk", "label": "Risk classification"},
    {"id": "rca_capa", "label": "Root cause & CAPA"},
    {"id": "summarize", "label": "Summary"},
]


def _route_after_extract(state: IntakeState) -> str:
    """Stop early if extraction itself failed -- the rest would analyse nothing."""
    if state.get("errors"):
        return END
    return "normalize"


def _route_after_normalize(state: IntakeState) -> list[str] | str:
    """Fan out to the two independent checks, unless there is nothing to check.

    Skipping the analysis branches on an empty extraction saves four LLM calls
    on input that was never a complaint (a blank page, a signature block, an
    out-of-office reply).
    """
    form = state.get("form") or {}
    if not form.get("product_name") and not form.get("description"):
        return END
    return ["check_completeness", "scan_duplicates"]


def build_graph():
    builder = StateGraph(IntakeState)

    builder.add_node("extract", extract_fields)
    builder.add_node("normalize", normalize)
    builder.add_node("check_completeness", completeness_check)
    builder.add_node("scan_duplicates", duplicate_scan)
    builder.add_node("assess_risk", risk_assessment)
    builder.add_node("rca_capa", root_cause_capa)
    builder.add_node("summarize", summarize)

    builder.add_edge(START, "extract")
    builder.add_conditional_edges("extract", _route_after_extract, ["normalize", END])
    builder.add_conditional_edges(
        "normalize", _route_after_normalize, ["check_completeness", "scan_duplicates", END]
    )
    builder.add_edge("check_completeness", "assess_risk")
    builder.add_edge("scan_duplicates", "assess_risk")
    builder.add_edge("assess_risk", "rca_capa")
    builder.add_edge("rca_capa", "summarize")
    builder.add_edge("summarize", END)

    return builder.compile()


# Compiled once at import: the graph topology is static, so rebuilding it per
# request would just re-walk the same edges.
intake_graph = build_graph()
