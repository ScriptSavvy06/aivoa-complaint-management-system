"""Run the intake agent against a sample document, straight from the terminal.

Useful for checking the pipeline without the UI, and for seeing exactly what
each node produced when a prompt needs tuning.

    python scripts/run_agent.py sample_data/complaint_email_metformin.eml
    python scripts/run_agent.py                # defaults to the metformin email
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Allow `python scripts/run_agent.py` from the backend directory.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.agent.graph import intake_graph  # noqa: E402
from app.config import settings  # noqa: E402
from app.services.document import extract_text  # noqa: E402

DEFAULT = "sample_data/complaint_email_metformin.eml"


def rule(title: str) -> None:
    print(f"\n{'=' * 78}\n  {title}\n{'=' * 78}")


def main() -> int:
    if not settings.groq_api_key or settings.groq_api_key.startswith("gsk_replace"):
        print(
            "GROQ_API_KEY is not set.\n"
            "Copy backend/.env.example to backend/.env and add a key from "
            "https://console.groq.com/keys"
        )
        return 1

    path = Path(sys.argv[1] if len(sys.argv) > 1 else DEFAULT)
    if not path.exists():
        print(f"No such file: {path}")
        return 1

    text = extract_text(path.name, path.read_bytes())
    print(f"Read {path.name} — {len(text):,} characters")
    print(f"Models: fast={settings.groq_model_fast}  heavy={settings.groq_model_heavy}")

    final = {}
    seen = 0
    for state in intake_graph.stream(
        {
            "source_text": text,
            "document_name": path.name,
            "prefilled": {},
            "log": [],
            "warnings": [],
            "errors": [],
            "models_used": {},
            "total_latency_ms": 0,
        },
        stream_mode="values",
    ):
        final = state
        for entry in (state.get("log") or [])[seen:]:
            print(f"  [{entry['progress']:>3}%] {entry['node']:<20} {entry['message']}")
        seen = len(state.get("log") or [])

    rule("EXTRACTED FORM")
    for key, value in (final.get("form") or {}).items():
        if value not in (None, "", []):
            confidence = (final.get("confidence") or {}).get(key)
            mark = f"  ({confidence:.0%})" if isinstance(confidence, float) else ""
            print(f"  {key:<20} {value}{mark}")

    if final.get("warnings"):
        rule("VALIDATION WARNINGS")
        for warning in final["warnings"]:
            print(f"  - {warning}")

    if final.get("errors"):
        rule("ERRORS")
        for error in final["errors"]:
            print(f"  - {error}")

    rule("COMPLETENESS")
    print(json.dumps(final.get("completeness") or {}, indent=2, default=str))

    rule("DUPLICATES")
    print(json.dumps(final.get("duplicates") or [], indent=2, default=str))

    rule("RISK")
    print(json.dumps(final.get("risk") or {}, indent=2, default=str))

    rule("ROOT CAUSE")
    print(json.dumps(final.get("root_causes") or [], indent=2, default=str))

    rule("CAPA")
    print(json.dumps(final.get("capa") or {}, indent=2, default=str))

    rule("SUMMARY")
    print(final.get("summary") or "(none)")

    rule("TELEMETRY")
    print(f"  models: {final.get('models_used')}")
    print(f"  total model time: {(final.get('total_latency_ms') or 0) / 1000:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
