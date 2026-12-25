"""Agent Company MCP Server.

Exposes the Agent Company (core.company.AgentCompany) as an MCP server so any
MCP-compatible harness (OpenCode, Claude Desktop, Cursor, etc.) can invoke it
as a native tool.

Tools:
  - company_status        -> agent health, departments, LLM usage
  - list_agents           -> all 34 agents with roles/levels
  - create_project        -> onboard client + run full 8-stage pipeline
  - health_check          -> Level 5 self-healing health report
  - show_memory           -> stored projects & decisions
"""

from __future__ import annotations

import json
import sys
from typing import Any, Dict, List, Optional

try:
    from mcp.server.fastmcp import FastMCP
except Exception:  # pragma: no cover - mcp optional at import
    FastMCP = None  # type: ignore

# Allow running both as a module and as a script.
sys.path.insert(0, ".")

from core.company import AgentCompany  # noqa: E402


# --------------------------------------------------------------------------- #
# Company singleton (started once when the server loads)
# --------------------------------------------------------------------------- #
_company: Optional[AgentCompany] = None


def get_company() -> AgentCompany:
    global _company
    if _company is None:
        _company = AgentCompany(
            base_dir=".",
            auto_start_healing=True,
            use_llm=True,
        )
        _company.start()
    return _company


# --------------------------------------------------------------------------- #
# MCP server
# --------------------------------------------------------------------------- #
if FastMCP is not None:
    mcp = FastMCP("agent-company")

    @mcp.tool()
    def company_status() -> str:
        """Return company status: agent health, department counts, LLM usage."""
        st = get_company().status()
        return json.dumps(st, indent=2, default=str)

    @mcp.tool()
    def list_agents() -> str:
        """Return all agents with name, role, level, department, capabilities."""
        agents = get_company().list_agents()
        return json.dumps(agents, indent=2, default=str)

    @mcp.tool()
    def create_project(
        client_name: str,
        description: str,
        domain: str = "web_application",
        tech_stack: Optional[str] = None,
        budget: Optional[float] = None,
        deadline: Optional[str] = None,
    ) -> str:
        """Onboard a client and run the full 8-stage agent pipeline.

        Stages: intake -> research gate -> go/no-go -> team formation ->
        plan & design -> execute -> verify -> deliver & close.

        Returns the full project result dict as JSON.
        """
        company = get_company()
        result = company.pipeline.run(
            client_name=client_name,
            project_description=description,
            domain=domain,
            tech_stack=tech_stack,
            budget=budget,
            deadline=deadline,
        )
        return json.dumps(result, indent=2, default=str)

    @mcp.tool()
    def health_check() -> str:
        """Run the Level 5 self-healing health report."""
        report = get_company().health.report_health()
        return json.dumps(report, indent=2, default=str)

    @mcp.tool()
    def show_memory() -> str:
        """Return stored projects, decisions, and consensus memory."""
        mem = get_company().memory
        data = {
            "projects": mem.list_projects() if hasattr(mem, "list_projects") else {},
            "decisions": mem.list_decisions() if hasattr(mem, "list_decisions") else {},
            "consensus": mem.list_consensus() if hasattr(mem, "list_consensus") else {},
        }
        return json.dumps(data, indent=2, default=str)

    @mcp.resource("agent_company://status")
    def status_resource() -> str:
        return company_status()

    @mcp.resource("agent_company://agents")
    def agents_resource() -> str:
        return list_agents()


def main() -> None:
    if FastMCP is None:
        print(
            "The 'mcp' package is not installed. Run: pip install mcp",
            file=sys.stderr,
        )
        sys.exit(1)
    mcp.run()


if __name__ == "__main__":
    main()
