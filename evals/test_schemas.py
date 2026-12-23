"""
The published JSON Schemas in docs/schemas/ must match the Pydantic models.
No API calls.

If this fails, run:
    uv run python -m morning_agents.contracts.export_schemas
"""
from __future__ import annotations

import json

import pytest

from morning_agents.contracts.export_schemas import SCHEMA_DIR, SCHEMAS, build_schema


@pytest.mark.parametrize("filename", sorted(SCHEMAS))
def test_published_schema_matches_models(filename: str) -> None:
    path = SCHEMA_DIR / filename
    assert path.exists(), f"{path} is missing; run the export script"
    assert json.loads(path.read_text()) == build_schema(filename)


def test_no_stray_schema_files() -> None:
    published = {p.name for p in SCHEMA_DIR.glob("*.json")}
    assert published == set(SCHEMAS)
