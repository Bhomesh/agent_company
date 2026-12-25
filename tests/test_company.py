"""Tests for AgentCompany: bootstrap roster, status, list_agents, add_agent, agents_by_role.

All tests run in simulated mode (use_llm=False), so no NVIDIA_API_KEY is needed.
"""

from __future__ import annotations

from core.company import AgentCompany


# --------------------------------------------------------------------------- #
# Bootstrap
# --------------------------------------------------------------------------- #
def test_bootstrap_creates_34_agents(company: AgentCompany):
    assert len(company.agents) == 34, f"expected 34 agents, got {len(company.agents)}"


def test_bootstrap_is_simulated(company: AgentCompany):
    assert company.use_llm is False
    assert company.llm is None


# --------------------------------------------------------------------------- #
# status()
# --------------------------------------------------------------------------- #
def test_status(company: AgentCompany):
    st = company.status()
    # name comes from config/company.yaml, overriding the constructor arg
    assert st["name"] == "Agent Company"
    assert st["running"] is False
    assert st["total_agents"] == 34
    assert st["healthy_agents"] == 34
    assert st["use_llm"] is False
    assert isinstance(st["departments"], list) and len(st["departments"]) > 0
    assert isinstance(st["roles"], dict)
    # every agent reports healthy by default
    assert st["healthy_agents"] == st["total_agents"]


# --------------------------------------------------------------------------- #
# list_agents()
# --------------------------------------------------------------------------- #
def test_list_agents(company: AgentCompany):
    agents = company.list_agents()
    assert len(agents) == 34
    for entry in agents:
        assert "agent_id" in entry
        assert "name" in entry
        assert "role" in entry
        assert "level" in entry
        assert "status" in entry


# --------------------------------------------------------------------------- #
# add_agent()
# --------------------------------------------------------------------------- #
def test_add_agent(company: AgentCompany):
    before = len(company.agents)
    ag = company.add_agent(
        name="New Agent",
        role="Tester",
        level="specialist",
        department="QA",
        capabilities=["testing"],
        tools=["pytest"],
    )
    assert ag.agent_id in company.agents
    assert company.get_agent(ag.agent_id) is ag
    assert len(company.agents) == before + 1
    assert ag.role == "Tester"
    assert ag.department == "QA"


# --------------------------------------------------------------------------- #
# agents_by_role()
# --------------------------------------------------------------------------- #
def test_agents_by_role(company: AgentCompany):
    ceos = company.agents_by_role("CEO")
    assert len(ceos) == 1
    assert ceos[0].role == "CEO"

    research = company.agents_by_role("Research Analyst")
    assert len(research) == 1
    assert research[0].role == "Research Analyst"

    squad_captains = company.agents_by_role("Squad Captain")
    assert len(squad_captains) == 3

    assert company.agents_by_role("No Such Role") == []


def test_agents_by_role_returns_actual_agent_instances(company: AgentCompany):
    from core.agent import Agent

    cfo = company.agents_by_role("CFO")[0]
    assert isinstance(cfo, Agent)
    assert cfo.level.value == "executive"
