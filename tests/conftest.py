"""Pytest fixtures for the Agent Company test suite.

Every fixture runs the company in *simulated* mode (``use_llm=False``) so no
``NVIDIA_API_KEY`` is required and no network calls are made.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.company import AgentCompany

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def company() -> AgentCompany:
    """An AgentCompany in simulated mode (no LLM, no API key required)."""
    return AgentCompany(
        company_name="Test Company",
        base_dir=str(REPO_ROOT),
        use_llm=False,
        auto_start_healing=False,  # keep tests deterministic (no background threads)
    )
