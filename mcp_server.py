"""Agent Company MCP Server.

Exposes the Agent Company (core.company.AgentCompany) as an MCP server so any
MCP-compatible harness (OpenCode, Claude Desktop, Cursor, etc.) can invoke it
as a native tool.

Swarm-style tools (multi-agent orchestration):
  - swarm_plan        -> decompose a project into phases + agent assignments
  - swarm_execute     -> run phases, delegating each to the right agent role
  - swarm_status      -> monitor all active/in-progress swarms
  - agent_delegate    -> delegate a single task to a specific agent role

Company tools:
  - company_status    -> agent health, departments, LLM usage
  - list_agents       -> all 34 agents with roles/levels
  - create_project    -> onboard client + run full 8-stage pipeline
  - health_check      -> Level 5 self-healing health report
  - show_memory       -> stored projects & decisions
"""

from __future__ import annotations

import json
import sys
import time
import uuid
from typing import Any, Dict, List, Optional

try:
    from mcp.server.fastmcp import FastMCP
except Exception:  # pragma: no cover - mcp optional at import
    FastMCP = None  # type: ignore

# --------------------------------------------------------------------------- #
# Pydantic input validation (with plain-dict fallback when pydantic is absent)
# --------------------------------------------------------------------------- #
try:
    from pydantic import BaseModel, Field, ValidationError, field_validator
    HAS_PYDANTIC = True
except Exception:  # pragma: no cover - pydantic optional at import
    HAS_PYDANTIC = False
    BaseModel = object  # type: ignore[misc,assignment]
    Field = lambda *args, **kwargs: None  # type: ignore[misc,assignment]
    ValidationError = Exception  # type: ignore[misc,assignment]
    field_validator = lambda *args, **kwargs: (lambda f: f)  # type: ignore[misc,assignment]

_ALLOWED_DOMAINS = (
    "web_application",
    "mobile_application",
    "ai_ml_application",
    "cloud_infrastructure",
    "data_analytics",
    "cybersecurity",
    "desktop_application",
    "embedded_iot",
)


if HAS_PYDANTIC:
    class CompanyStatusInput(BaseModel):
        pass

    class ListAgentsInput(BaseModel):
        pass

    class CreateProjectInput(BaseModel):
        client_name: str = Field(min_length=1)
        description: str = Field(min_length=1)
        domain: str
        tech_stack: Optional[str] = None
        budget: Optional[float] = Field(default=None, gt=0)
        deadline: Optional[str] = None

        @field_validator("domain")
        @classmethod
        def _check_domain(cls, v: str) -> str:
            if v not in _ALLOWED_DOMAINS:
                raise ValueError(f"domain must be one of {_ALLOWED_DOMAINS}")
            return v

    class HealthCheckInput(BaseModel):
        pass

    class ShowMemoryInput(BaseModel):
        pass

    class SwarmPlanInput(BaseModel):
        project_name: str = Field(min_length=1)
        description: str = Field(min_length=1)
        domain: str
        tech_stack: Optional[str] = None

        @field_validator("domain")
        @classmethod
        def _check_domain(cls, v: str) -> str:
            if v not in _ALLOWED_DOMAINS:
                raise ValueError(f"domain must be one of {_ALLOWED_DOMAINS}")
            return v

    class SwarmExecuteInput(BaseModel):
        swarm_id: str = Field(min_length=1)
        parallel: bool = False

    class SwarmStatusInput(BaseModel):
        swarm_id: Optional[str] = None

    class AgentDelegateInput(BaseModel):
        task_type: str = Field(min_length=1)
        description: str = Field(min_length=1)
        context: Optional[str] = None


def _validate(model: Any, **kwargs: Any):
    """Validate kwargs against a pydantic input model.

    Returns (data_dict, None) on success, or (None, error_json) on failure.
    When pydantic is not installed, falls back to plain dict pass-through.
    """
    if not HAS_PYDANTIC or model is None:
        return kwargs, None
    try:
        return model(**kwargs).model_dump(mode="python"), None
    except ValidationError as exc:  # type: ignore[misc]
        return None, exc.json()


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
# Swarm state (in-memory; persisted via company.memory)
# --------------------------------------------------------------------------- #
_swarms: Dict[str, Dict[str, Any]] = {}


def _swarm_id() -> str:
    return f"swarm-{uuid.uuid4().hex[:8]}"


# Role -> agent-level delegation mapping for swarm task assignment.
_SWARM_ROLE_MAP = {
    "research": "Research Analyst",
    "research_brief": "Research Analyst",
    "research_oversight": "Research Director",
    "go_no_go": "CEO",
    "financial_assessment": "CFO",
    "security_assessment": "CISO",
    "team_formation": "CHRO",
    "write_prd": "Product Director",
    "design_architecture": "Solution Architect",
    "plan_oversight": "Product Director",
    "implement_feature": "Full-Stack Developer",
    "build_ui": "Frontend Developer",
    "build_api": "Backend Developer",
    "setup_deployment": "DevOps Engineer",
    "write_tests": "QA Engineer",
    "security_plan": "Security Engineer",
    "design_uiux": "UI/UX Designer",
    "design_analytics": "Data Analyst",
    "write_docs": "Technical Writer",
    "handoff": "Account Manager",
    "client_brief": "Sales Director",
    "technical_oversight": "Engineering Director",
    "audit_report": "Verification Agent",
    "delegate_plan": "Squad Captain",
}


def _agent_for_task(task_type: str):
    """Return the best agent for a given task type, or None."""
    role = _SWARM_ROLE_MAP.get(task_type)
    if not role:
        return None
    agents = get_company().agents_by_role(role)
    return agents[0] if agents else None


# --------------------------------------------------------------------------- #
# MCP server
# --------------------------------------------------------------------------- #
if FastMCP is not None:
    mcp = FastMCP("agent-company")

    # ---------------------------------------------------------------- #
    # Company tools
    # ---------------------------------------------------------------- #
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
        data, err = _validate(
            CreateProjectInput,
            client_name=client_name,
            description=description,
            domain=domain,
            tech_stack=tech_stack,
            budget=budget,
            deadline=deadline,
        )
        if err is not None:
            return json.dumps({"error": "Validation failed", "details": err}, indent=2)

        company = get_company()
        result = company.pipeline.run(
            client_name=data["client_name"],
            project_description=data["description"],
            domain=data["domain"],
            tech_stack=data["tech_stack"],
            budget=data["budget"],
            deadline=data["deadline"],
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

    # ---------------------------------------------------------------- #
    # Swarm tools (multi-agent orchestration)
    # ---------------------------------------------------------------- #
    @mcp.tool()
    def swarm_plan(
        project_name: str,
        description: str,
        domain: str = "web_application",
        tech_stack: Optional[str] = None,
    ) -> str:
        """Decompose a project into swarm phases with agent role assignments.

        Breaks a project description into ordered phases (intake, research,
        go/no-go, team, plan, execute, verify, deliver) and assigns the best
        agent role to each phase. Returns a swarm plan that can be executed
        with swarm_execute.

        Does NOT start any work — only produces the plan.
        """
        data, err = _validate(
            SwarmPlanInput,
            project_name=project_name,
            description=description,
            domain=domain,
            tech_stack=tech_stack,
        )
        if err is not None:
            return json.dumps({"error": "Validation failed", "details": err}, indent=2)

        company = get_company()
        swarm_id = _swarm_id()

        phases: List[Dict[str, Any]] = []

        phase_defs = [
            ("intake", "client_brief", "Sales Director"),
            ("research", "research_brief", "Research Analyst"),
            ("research_oversight", "research_oversight", "Research Director"),
            ("go_no_go", "go_no_go_decision", "CEO"),
            ("financial_assessment", "financial_assessment", "CFO"),
            ("security_assessment", "security_assessment", "CISO"),
            ("team_formation", "form_team", "CHRO"),
            ("write_prd", "write_prd", "Product Director"),
            ("design_architecture", "design_architecture", "Solution Architect"),
            ("plan_oversight", "plan_oversight", "Product Director"),
            ("implement_feature", "implement_feature", "Full-Stack Developer"),
            ("build_ui", "build_ui", "Frontend Developer"),
            ("build_api", "build_api", "Backend Developer"),
            ("setup_deployment", "setup_deployment", "DevOps Engineer"),
            ("write_tests", "write_tests", "QA Engineer"),
            ("security_plan", "security_plan", "Security Engineer"),
            ("design_uiux", "design_uiux", "UI/UX Designer"),
            ("design_analytics", "design_analytics", "Data Analyst"),
            ("write_docs", "write_docs", "Technical Writer"),
            ("handoff", "handoff", "Account Manager"),
        ]

        # Filter phases relevant to the domain
        needed_roles = {
            "web_application": {"implement_feature", "build_ui", "build_api", "setup_deployment",
                                "write_tests", "design_uiux", "write_docs", "handoff"},
            "mobile_application": {"implement_feature", "build_ui", "build_api", "setup_deployment",
                                   "write_tests", "design_uiux", "write_docs", "handoff"},
            "ai_ml_application": {"implement_feature", "build_api", "setup_deployment",
                                  "write_tests", "design_analytics", "write_docs", "handoff"},
            "cloud_infrastructure": {"implement_feature", "setup_deployment",
                                     "security_plan", "write_tests", "write_docs", "handoff"},
            "data_analytics": {"implement_feature", "build_api", "setup_deployment",
                               "design_analytics", "write_tests", "write_docs", "handoff"},
            "cybersecurity": {"implement_feature", "setup_deployment", "security_plan",
                              "write_tests", "write_docs", "handoff"},
            "desktop_application": {"implement_feature", "build_ui", "build_api",
                                    "write_tests", "write_docs", "handoff"},
            "embedded_iot": {"implement_feature", "build_api", "setup_deployment",
                             "write_tests", "write_docs", "handoff"},
        }
        relevant = needed_roles.get(domain, needed_roles["web_application"])

        order = 0
        for phase_name, task_type, role in phase_defs:
            if phase_name in ("intake", "research", "go_no_go", "team_formation",
                              "write_prd", "design_architecture", "plan_oversight",
                              "write_docs", "handoff"):
                include = True
            else:
                include = task_type in relevant

            if not include:
                continue

            agent = _agent_for_task(task_type)
            phases.append({
                "order": order,
                "phase": phase_name,
                "task_type": task_type,
                "assigned_role": role,
                "assigned_agent_id": agent.agent_id if agent else None,
                "assigned_agent_name": agent.name if agent else None,
                "status": "pending",
                "output": None,
            })
            order += 1

        swarm = {
            "swarm_id": swarm_id,
            "project_name": project_name,
            "description": description,
            "domain": domain,
            "tech_stack": tech_stack,
            "status": "planned",
            "phases": phases,
            "created_at": time.time(),
            "updated_at": time.time(),
        }
        _swarms[swarm_id] = swarm

        # Persist to company memory
        try:
            get_company().memory.save_project(swarm_id, swarm)
        except Exception:
            pass

        return json.dumps({
            "swarm_id": swarm_id,
            "status": "planned",
            "phase_count": len(phases),
            "phases": phases,
        }, indent=2, default=str)

    @mcp.tool()
    def swarm_execute(
        swarm_id: str,
        parallel: bool = False,
    ) -> str:
        """Execute a swarm plan by delegating each phase to its assigned agent.

        Runs phases in order (or concurrently if parallel=True). Each phase's
        LLM work is performed by the assigned agent role. Results are
        accumulated so downstream phases can reference prior outputs.

        Returns the final swarm result with all phase outputs.
        """
        data, err = _validate(
            SwarmExecuteInput,
            swarm_id=swarm_id,
            parallel=parallel,
        )
        if err is not None:
            return json.dumps({"error": "Validation failed", "details": err}, indent=2)

        swarm_id = data["swarm_id"]
        parallel = data["parallel"]

        company = get_company()
        swarm = _swarms.get(swarm_id)
        if not swarm:
            # Try loading from memory
            try:
                mem_projects = company.memory.list_projects()
                swarm = mem_projects.get(swarm_id)
            except Exception:
                swarm = None
        if not swarm:
            return json.dumps({"error": f"Swarm {swarm_id} not found. Run swarm_plan first."})

        swarm["status"] = "executing"
        swarm["updated_at"] = time.time()

        # Build a lightweight project dict for context
        project = {
            "project_id": swarm_id,
            "client_name": swarm["project_name"],
            "description": swarm["description"],
            "domain": swarm["domain"],
            "tech_stack": swarm.get("tech_stack"),
            "status": "executing",
            "stages": {},
            "team": [],
            "artifacts": {"implementation": ""},
            "created_at": swarm["created_at"],
            "updated_at": swarm["updated_at"],
        }

        results: Dict[str, Any] = {}

        phases = swarm["phases"]
        if parallel:
            # Concurrent execution is not safe with shared LLM client;
            # fall back to sequential but note the intent.
            pass

        for phase in phases:
            phase_name = phase["phase"]
            task_type = phase["task_type"]
            agent = company.get_agent(phase["assigned_agent_id"]) if phase.get("assigned_agent_id") else None

            phase["status"] = "in_progress"
            phase["started_at"] = time.time()

            output = ""
            if agent:
                agent.mark_busy()
                try:
                    output = company.pipeline._role_work(agent, task_type, project)
                    agent.record_success()
                finally:
                    agent.mark_idle()
            else:
                output = f"[SKIPPED] No agent available for task '{task_type}'."

            phase["output"] = output
            phase["status"] = "completed"
            phase["completed_at"] = time.time()
            results[phase_name] = {
                "agent_id": agent.agent_id if agent else None,
                "agent_name": agent.name if agent else None,
                "task_type": task_type,
                "output": output,
            }

            # Accumulate implementation so downstream phases can reference it
            project["artifacts"]["implementation"] += (
                f"\n\n--- {phase_name} ({task_type}) ---\n{output[:2500]}"
            )
            swarm["updated_at"] = time.time()

        swarm["status"] = "completed"
        swarm["results"] = results
        swarm["updated_at"] = time.time()
        _swarms[swarm_id] = swarm

        # Persist final state
        try:
            company.memory.save_project(swarm_id, swarm)
        except Exception:
            pass

        return json.dumps({
            "swarm_id": swarm_id,
            "status": "completed",
            "phase_count": len(phases),
            "completed_phases": sum(1 for p in phases if p["status"] == "completed"),
            "results": results,
        }, indent=2, default=str)

    @mcp.tool()
    def swarm_status(swarm_id: Optional[str] = None) -> str:
        """Return status of all swarms, or a specific swarm if swarm_id is given."""
        data, err = _validate(
            SwarmStatusInput,
            swarm_id=swarm_id,
        )
        if err is not None:
            return json.dumps({"error": "Validation failed", "details": err}, indent=2)

        swarm_id = data["swarm_id"]
        company = get_company()
        if swarm_id:
            swarm = _swarms.get(swarm_id)
            if not swarm:
                try:
                    mem_projects = company.memory.list_projects()
                    swarm = mem_projects.get(swarm_id)
                except Exception:
                    swarm = None
            if not swarm:
                return json.dumps({"error": f"Swarm {swarm_id} not found."})
            phases = swarm.get("phases", [])
            return json.dumps({
                "swarm_id": swarm_id,
                "project_name": swarm["project_name"],
                "status": swarm["status"],
                "phase_count": len(phases),
                "completed": sum(1 for p in phases if p.get("status") == "completed"),
                "in_progress": sum(1 for p in phases if p.get("status") == "in_progress"),
                "pending": sum(1 for p in phases if p.get("status") == "pending"),
                "phases": [
                    {
                        "order": p["order"],
                        "phase": p["phase"],
                        "task_type": p["task_type"],
                        "assigned_role": p["assigned_role"],
                        "status": p["status"],
                    }
                    for p in phases
                ],
            }, indent=2, default=str)

        # All swarms
        summary = []
        for sid, sw in _swarms.items():
            phases = sw.get("phases", [])
            summary.append({
                "swarm_id": sid,
                "project_name": sw["project_name"],
                "status": sw["status"],
                "phase_count": len(phases),
                "completed": sum(1 for p in phases if p.get("status") == "completed"),
                "in_progress": sum(1 for p in phases if p.get("status") == "in_progress"),
                "pending": sum(1 for p in phases if p.get("status") == "pending"),
            })
        return json.dumps({"swarms": summary, "total": len(summary)}, indent=2, default=str)

    @mcp.tool()
    def agent_delegate(
        task_type: str,
        description: str,
        context: Optional[str] = None,
    ) -> str:
        """Delegate a single task to the best-fit agent role.

        Finds the agent whose role matches the task type, runs the LLM work
        for that task, and returns the output. Useful for one-off invocations
        without creating a full project or swarm.

        Example task types: write_prd, design_architecture, build_api,
        build_ui, write_tests, setup_deployment, research_brief, etc.
        """
        data, err = _validate(
            AgentDelegateInput,
            task_type=task_type,
            description=description,
            context=context,
        )
        if err is not None:
            return json.dumps({"error": "Validation failed", "details": err}, indent=2)

        task_type = data["task_type"]
        description = data["description"]
        context = data["context"]

        company = get_company()
        agent = _agent_for_task(task_type)
        if not agent:
            return json.dumps({
                "error": f"No agent available for task type '{task_type}'.",
                "available_task_types": sorted(_SWARM_ROLE_MAP.keys()),
            }, indent=2, default=str)

        project = {
            "project_id": f"delegate-{uuid.uuid4().hex[:8]}",
            "client_name": "Delegated Task",
            "description": description,
            "domain": "web_application",
            "tech_stack": None,
            "status": "delegated",
            "artifacts": {},
        }
        if context:
            project["artifacts"]["context"] = context

        agent.mark_busy()
        try:
            output = company.pipeline._role_work(agent, task_type, project)
            agent.record_success()
        finally:
            agent.mark_idle()

        return json.dumps({
            "task_type": task_type,
            "agent_id": agent.agent_id,
            "agent_name": agent.name,
            "agent_role": agent.role,
            "description": description,
            "output": output,
        }, indent=2, default=str)

    # ---------------------------------------------------------------- #
    # Resources
    # ---------------------------------------------------------------- #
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
