"""Export the output contracts as JSON Schema files for the docs site.

Usage:
    uv run python -m morning_agents.contracts.export_schemas

Writes one file per public contract into docs/schemas/. MkDocs copies them
to the published site as is. evals/test_schemas.py fails when the files
drift from the models, so re-run this after changing models.py.
"""
from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel

from morning_agents.contracts.models import (
    AgentResult,
    BriefingOutput,
    CrossReference,
    Finding,
)

BASE_URL = "https://leeflannery.github.io/morning-agents/schemas"
SCHEMA_DIR = Path(__file__).resolve().parents[2] / "docs" / "schemas"

# file name -> (model, description)
SCHEMAS: dict[str, tuple[type[BaseModel], str]] = {
    "briefing-output.schema.json": (
        BriefingOutput,
        "Top-level output of one morning-agents run. Written to stdout and to runs/.",
    ),
    "agent-result.schema.json": (
        AgentResult,
        "One agent's complete output: status, timing, findings and tool calls.",
    ),
    "finding.schema.json": (
        Finding,
        "A single piece of intel produced by an agent.",
    ),
    "cross-reference.schema.json": (
        CrossReference,
        "A correlation between findings from different agents.",
    ),
}


def build_schema(filename: str) -> dict:
    model, description = SCHEMAS[filename]
    body = model.model_json_schema(mode="serialization")
    body.pop("title", None)
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"{BASE_URL}/{filename}",
        "title": model.__name__,
        "description": description,
        **body,
    }


def render(filename: str) -> str:
    return json.dumps(build_schema(filename), indent=2) + "\n"


def main() -> None:
    SCHEMA_DIR.mkdir(parents=True, exist_ok=True)
    for filename in SCHEMAS:
        path = SCHEMA_DIR / filename
        path.write_text(render(filename))
        print(f"wrote {path.relative_to(SCHEMA_DIR.parents[1])}")


if __name__ == "__main__":
    main()
