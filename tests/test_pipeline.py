"""Tests for the ProjectPipeline in simulated mode (no LLM, no API key).

In simulated mode the pipeline runs every stage up to Go/No-Go, where it is
rejected because there is no LLM approval text. The important contract is that
``pipeline.run()`` completes and produces a project dict with stages.
"""

from __future__ import annotations

from core.company import AgentCompany


def test_pipeline_run_simulated_produces_stages(company: AgentCompany):
    project = company.pipeline.run(
        client_name="Acme Corp",
        project_description="A customer-facing web application",
        domain="web_application",
        tech_stack="React + Node.js",
        budget=50000,
        deadline="2027-03-31",
    )

    # Identity / input passthrough
    assert project["project_id"].startswith("proj-")
    assert project["client_name"] == "Acme Corp"
    assert project["description"] == "A customer-facing web application"
    assert project["domain"] == "web_application"
    assert project["tech_stack"] == "React + Node.js"
    assert project["budget"] == 50000
    assert project["deadline"] == "2027-03-31"

    # Terminal status (delivered or rejected at Go/No-Go without an LLM)
    assert project["status"] in ("delivered", "rejected")

    # Stages produced
    stages = project["stages"]
    assert isinstance(stages, dict) and len(stages) >= 1
    assert "intake" in stages
    assert "research" in stages
    assert "go_no_go" in stages
    assert stages["intake"]["owner"] == "Sales Director"
    assert stages["research"]["owner"] == "Research Director"

    # Research artifact was recorded
    assert "research" in project["artifacts"]
    assert project["artifacts"]["research"]["feasibility"] == "High"

    # Every stage carries a completed_at timestamp
    for stage_name, stage_data in stages.items():
        assert "completed_at" in stage_data, f"stage {stage_name} missing completed_at"

    # If approved (requires LLM), later stages exist; if rejected, they don't.
    if project["status"] == "delivered":
        assert "team_formation" in stages
        assert "plan" in stages
        assert "execute" in stages
        assert "verify" in stages
        assert "deliver" in stages
        assert len(project["team"]) > 0
    else:
        assert project["stages"]["go_no_go"]["approved"] is False
        assert "team_formation" not in stages
