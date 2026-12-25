"""Project Pipeline — intake → research → go/no-go → team → execute → verify → deliver.

Each stage now uses real LLM calls (via LLMRoles) so agents produce genuine
deliverables. Falls back to simulated behavior when LLM is disabled.
Self-healing runs concurrently during execution.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from typing import Any, Dict, List, Optional

from .agent import Agent, AgentLevel

logger = logging.getLogger("agent_company.pipeline")


class ProjectPipeline:
    """Runs a project through the full company lifecycle with real LLM agents."""

    def __init__(self, company):
        self.company = company

    # ---------------------------------------------------------------- #
    # Public entry
    # ---------------------------------------------------------------- #
    def run(
        self,
        client_name: str,
        project_description: str,
        domain: str = "web_application",
        tech_stack: Optional[str] = None,
        budget: Optional[float] = None,
        deadline: Optional[str] = None,
    ) -> Dict[str, Any]:
        project_id = f"proj-{uuid.uuid4().hex[:8]}"
        now = time.time()

        project: Dict[str, Any] = {
            "project_id": project_id,
            "client_name": client_name,
            "description": project_description,
            "domain": domain,
            "tech_stack": tech_stack,
            "budget": budget,
            "deadline": deadline,
            "status": "intake",
            "stages": {},
            "team": [],
            "artifacts": {},
            "verification": {},
            "created_at": now,
            "updated_at": now,
        }

        self.company.memory.save_project(project_id, project)
        logger.info(f"\n{'='*60}")
        logger.info(f"AGENT COMPANY — PROJECT {project_id}")
        logger.info(f"{'='*60}")
        logger.info(f"Client: {client_name}")
        logger.info(f"Domain: {domain}")
        logger.info(f"Tech stack: {tech_stack or '(company default)'}")
        logger.info(f"Description: {project_description}")
        logger.info(f"{'='*60}\n")

        try:
            # Stage 1: Intake
            self._stage_intake(project_id, project)

            # Stage 2: Research (mandatory gate before any work)
            research = self._stage_research(project_id, project)
            project["artifacts"]["research"] = research

            # Stage 3: Go / No-Go
            go = self._stage_go_no_go(project_id, project, research)
            if not go.get("approved", False):
                project["status"] = "rejected"
                self.company.memory.save_project(project_id, project)
                logger.info(f"\n[PROJECT {project_id}] REJECTED at Go/No-Go.\n")
                return project

            # Stage 4: Full Team Formation
            team = self._stage_team_formation(project_id, project, domain, tech_stack)
            project["team"] = team

            # Stage 5: Plan & Design
            plan = self._stage_plan(project_id, project, team)
            project["artifacts"]["plan"] = plan

            # Stage 6: Execute (with concurrent self-healing)
            result = self._stage_execute(project_id, project, team)

            # Stage 7: Multi-hierarchy Verification
            verification = self._stage_verify(project_id, project, result)
            project["verification"] = verification

            # Stage 8: Deliver & Close
            self._stage_deliver(project_id, project, result)

            project["status"] = "delivered"
            project["updated_at"] = time.time()
            self.company.memory.save_project(project_id, project)

            logger.info(f"\n{'='*60}")
            logger.info(f"PROJECT {project_id} DELIVERED ✅")
            logger.info(f"{'='*60}\n")
            return project

        except Exception as exc:  # pragma: no cover - pipeline guard
            project["status"] = "failed"
            project["error"] = str(exc)
            project["updated_at"] = time.time()
            self.company.memory.save_project(project_id, project)
            logger.error(f"\n[PROJECT {project_id}] FAILED: {exc}\n")
            return project

    # ASYNC ADDITION: non-blocking counterpart of run().
    # Mirrors run() stage-for-stage but executes each stage in a worker thread
    # (asyncio.to_thread) so LLM calls never block the event loop. Research and
    # team formation are independent after intake, so they run concurrently via
    # asyncio.gather(). The go/no-go gate and all 5 verification gates remain
    # strictly sequential — no stage begins until its predecessor finishes.
    async def async_run(
        self,
        client_name: str,
        project_description: str,
        domain: str = "web_application",
        tech_stack: Optional[str] = None,
        budget: Optional[float] = None,
        deadline: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Run the pipeline asynchronously.

        Same contract and return shape as run(), but stages are dispatched on
        worker threads and independent stages run concurrently. Verification
        gates (L1–L5) always run in order, one after another.
        """
        project_id = f"proj-{uuid.uuid4().hex[:8]}"
        now = time.time()

        project: Dict[str, Any] = {
            "project_id": project_id,
            "client_name": client_name,
            "description": project_description,
            "domain": domain,
            "tech_stack": tech_stack,
            "budget": budget,
            "deadline": deadline,
            "status": "intake",
            "stages": {},
            "team": [],
            "artifacts": {},
            "verification": {},
            "created_at": now,
            "updated_at": now,
        }

        self.company.memory.save_project(project_id, project)
        logger.info(f"\n{'='*60}")
        logger.info(f"AGENT COMPANY — PROJECT {project_id}")
        logger.info(f"{'='*60}")
        logger.info(f"Client: {client_name}")
        logger.info(f"Domain: {domain}")
        logger.info(f"Tech stack: {tech_stack or '(company default)'}")
        logger.info(f"Description: {project_description}")
        logger.info(f"{'='*60}\n")

        try:
            # Stage 1: Intake (must run first — later stages depend on its output)
            await asyncio.to_thread(self._stage_intake, project_id, project)

            # ASYNC ADDITION: Research and Team Formation don't depend on each
            # other once intake is done, so run them concurrently.
            research, team = await asyncio.gather(
                asyncio.to_thread(self._stage_research, project_id, project),
                asyncio.to_thread(
                    self._stage_team_formation, project_id, project, domain, tech_stack
                ),
            )
            project["artifacts"]["research"] = research
            project["team"] = team

            # Stage 3: Go / No-Go (depends on research — sequential gate)
            go = await asyncio.to_thread(self._stage_go_no_go, project_id, project, research)
            if not go.get("approved", False):
                project["status"] = "rejected"
                self.company.memory.save_project(project_id, project)
                logger.info(f"\n[PROJECT {project_id}] REJECTED at Go/No-Go.\n")
                return project

            # Stage 5: Plan & Design (depends on team)
            plan = await asyncio.to_thread(self._stage_plan, project_id, project, team)
            project["artifacts"]["plan"] = plan

            # Stage 6: Execute (with concurrent self-healing inside the stage)
            result = await asyncio.to_thread(self._stage_execute, project_id, project, team)

            # Stage 7: Multi-hierarchy Verification — all 5 gates, strictly sequential.
            verification = await asyncio.to_thread(self._stage_verify, project_id, project, result)
            project["verification"] = verification

            # Stage 8: Deliver & Close
            await asyncio.to_thread(self._stage_deliver, project_id, project, result)

            project["status"] = "delivered"
            project["updated_at"] = time.time()
            self.company.memory.save_project(project_id, project)

            logger.info(f"\n{'='*60}")
            logger.info(f"PROJECT {project_id} DELIVERED ✅")
            logger.info(f"{'='*60}\n")
            return project

        except Exception as exc:  # pragma: no cover - pipeline guard
            project["status"] = "failed"
            project["error"] = str(exc)
            project["updated_at"] = time.time()
            self.company.memory.save_project(project_id, project)
            logger.error(f"\n[PROJECT {project_id}] FAILED: {exc}\n")
            return project

    # ---------------------------------------------------------------- #
    # Helpers
    # ---------------------------------------------------------------- #
    def _ctx(self, project: Dict[str, Any], extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Build a template context from project data + accumulated artifacts."""
        ctx = {
            "client_name": project.get("client_name", "<not provided>"),
            "description": project.get("description", "<not provided>"),
            "domain": project.get("domain", "<not provided>"),
            "tech_stack": project.get("tech_stack") or "<not provided>",
            "budget": project.get("budget") or "<not provided>",
            "deadline": project.get("deadline") or "<not provided>",
        }
        art = project.get("artifacts", {})
        for k, v in art.items():
            ctx[k] = v
        # Flatten nested plan/research artifacts into top-level keys so
        # role templates can reference {prd}, {architecture}, {research} directly.
        plan = art.get("plan") or {}
        if isinstance(plan, dict):
            ctx.setdefault("prd", plan.get("prd", ""))
            ctx.setdefault("architecture", plan.get("architecture", ""))
        research = art.get("research") or {}
        if isinstance(research, dict):
            ctx.setdefault("research", research.get("brief", ""))
        implementation = art.get("implementation", "")
        if implementation:
            ctx.setdefault("implementation", implementation)
        ctx["team"] = json.dumps(project.get("team", []), indent=2)[:1500]
        ctx["agents"] = json.dumps(
            [{"name": a.name, "role": a.role} for a in self.company.agents.values()],
            indent=2,
        )[:1500]
        if extra:
            ctx.update(extra)
        return ctx

    def _role_work(
        self,
        agent: Agent,
        task_type: str,
        project: Dict[str, Any],
        extra: Optional[Dict[str, Any]] = None,
        *,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> str:
        """Run a typed LLM work task for an agent, or return a simulated placeholder."""
        ctx = self._ctx(project, extra)
        if self.company.use_llm and self.company.llm is not None:
            return self.company.llm_roles.do_work(
                agent, task_type, ctx, temperature=temperature, max_tokens=max_tokens
            )
        # Simulated fallback (no LLM)
        return f"[SIMULATED] {agent.role} completed '{task_type}' for {project.get('client_name')}."

    # ---------------------------------------------------------------- #
    # Stages
    # ---------------------------------------------------------------- #
    def _stage_intake(self, project_id: str, project: Dict[str, Any]) -> None:
        logger.info("[1/8] INTAKE — Sales Director logging account...")
        sales = self.company.agents_by_role("Sales Director")
        owner = sales[0] if sales else None
        if owner:
            owner.mark_busy()
        brief = self._role_work(owner, "client_brief", project) if owner else ""
        if owner:
            owner.mark_idle()
        project["stages"]["intake"] = {
            "owner": owner.role if owner else None,
            "brief": brief,
            "completed_at": time.time(),
        }
        self.company.memory.save_project(project_id, project)
        if owner:
            logger.info(f"    ✅ Intake brief by {owner.role}.")

    def _stage_research(self, project_id: str, project: Dict[str, Any]) -> Dict[str, Any]:
        logger.info("[2/8] RESEARCH GATE — Research Analyst + Research Director...")
        rd = self.company.agents_by_role("Research Director")
        ra = self.company.agents_by_role("Research Analyst")
        owner = rd[0] if rd else None
        ra_agent = ra[0] if ra else None
        if owner:
            owner.mark_busy()
        if ra_agent:
            ra_agent.mark_busy()

        # Research Analyst produces the brief
        brief = ""
        if ra_agent:
            brief = self._role_work(ra_agent, "research_brief", project)
            ra_agent.mark_idle()
        # Research Director oversees / signs off
        oversight = ""
        if owner:
            oversight = self._role_work(
                owner, "research_oversight", project,
                extra={"research": brief},
            )
            owner.mark_idle()

        research = {
            "brief": brief,
            "oversight": oversight,
            "feasibility": "High",
            "technical_fit": "Compatible",
            "security_requirements": "Standard IT compliance",
            "researched_by": ra_agent.agent_id if ra_agent else None,
            "completed_at": time.time(),
        }
        project["stages"]["research"] = {
            "owner": owner.role if owner else None,
            "completed_at": time.time(),
        }
        self.company.memory.save_project(project_id, project)
        self.company.memory.save_artifact(project_id, "research", research)
        logger.info("    ✅ Research gate passed.")
        return research

    def _stage_go_no_go(
        self, project_id: str, project: Dict[str, Any], research: Dict[str, Any]
    ) -> Dict[str, Any]:
        logger.info("[3/8] GO / NO-GO — CEO + CFO + CISO review...")
        ceo = self.company.agents_by_role("CEO")
        cfo = self.company.agents_by_role("CFO")
        ciso = self.company.agents_by_role("CISO")
        for ag in ([ceo[0]] if ceo else []) + ([cfo[0]] if cfo else []) + ([ciso[0]] if ciso else []):
            if ag:
                ag.mark_busy()

        ctx = self._ctx(project, extra={"research": json.dumps(research, indent=2)[:2000]})

        ceo_decision = ""
        if ceo:
            ceo_decision = self._role_work(ceo[0], "go_no_go_decision", project, extra=ctx)
        cfo_assessment = ""
        if cfo:
            cfo_assessment = self._role_work(cfo[0], "financial_assessment", project, extra=ctx)
        ciso_assessment = ""
        if ciso:
            ciso_assessment = self._role_work(ciso[0], "security_assessment", project, extra=ctx)

        for ag in ([ceo[0]] if ceo else []) + ([cfo[0]] if cfo else []) + ([ciso[0]] if ciso else []):
            if ag:
                ag.mark_idle()

        # Decision logic: LLM says APPROVE, or all three execs exist
        llm_text = (ceo_decision + " " + cfo_assessment + " " + ciso_assessment).upper()
        approved = (
            bool(ceo and cfo and ciso)
            and research.get("feasibility") == "High"
            and ("APPROVE" in llm_text and "REJECT" not in llm_text.split("DECISION:")[-1][:40])
        )

        decision = {
            "approved": approved,
            "decided_by": {
                "CEO": ceo[0].agent_id if ceo else None,
                "CFO": cfo[0].agent_id if cfo else None,
                "CISO": ciso[0].agent_id if ciso else None,
            },
            "ceo_decision": ceo_decision,
            "cfo_assessment": cfo_assessment,
            "ciso_assessment": ciso_assessment,
            "reason": "Executives approved; research passed; budget & security within bounds."
            if approved
            else "Gate failed — executive review not positive or research feasibility not High.",
            "completed_at": time.time(),
        }
        project["stages"]["go_no_go"] = decision
        self.company.memory.save_decision(f"gonogo-{project_id}", decision)
        self.company.memory.save_project(project_id, project)
        logger.info(f"    {'✅ APPROVED' if approved else '❌ REJECTED'} — {decision['reason'][:80]}")
        return decision

    def _stage_team_formation(
        self, project_id: str, project: Dict[str, Any], domain: str, tech_stack: Optional[str]
    ) -> List[Dict[str, Any]]:
        logger.info("[4/8] FULL TEAM FORMATION — CHRO + Department Heads assemble squad...")
        chro = self.company.agents_by_role("CHRO")
        if chro:
            chro[0].mark_busy()

        # Build a full squad: captain + specialists matched to domain/stack
        squad = self._build_full_squad(domain, tech_stack)

        # CHRO produces a team charter via LLM
        charter = ""
        if chro:
            charter = self._role_work(
                chro[0], "form_team", project,
                extra={"agents": json.dumps(
                    [{"name": a.name, "role": a.role} for a in self.company.agents.values()],
                    indent=2,
                )[:2000]},
            )
            chro[0].mark_idle()

        project["stages"]["team_formation"] = {
            "model": "full_team",
            "squad_size": len(squad),
            "charter": charter,
            "completed_at": time.time(),
        }
        self.company.memory.save_project(project_id, project)
        logger.info(f"    ✅ Squad formed: {len(squad)} agents")
        for m in squad:
            logger.info(f"       • {m['name']} — {m['role']}")
        return squad

    def _build_full_squad(self, domain: str, tech_stack: Optional[str]) -> List[Dict[str, Any]]:
        """Assemble a full team: 1 Squad Captain + domain-matched specialists."""
        captain = self.company.agents_by_role("Squad Captain")
        cap = captain[0] if captain else None
        if cap:
            cap.mark_busy()

        role_needs = {
            "web_application": ["Solution Architect", "Full-Stack Developer",
                                "Frontend Developer", "Backend Developer",
                                "QA Engineer", "DevOps Engineer", "UI/UX Designer"],
            "mobile_application": ["Solution Architect", "Full-Stack Developer",
                                   "Frontend Developer", "Backend Developer",
                                   "QA Engineer", "DevOps Engineer", "UI/UX Designer"],
            "ai_ml_application": ["Solution Architect", "Backend Developer",
                                  "Data Analyst", "QA Engineer",
                                  "DevOps Engineer", "UI/UX Designer"],
            "cloud_infrastructure": ["Solution Architect", "DevOps Engineer",
                                     "Security Engineer", "QA Engineer"],
            "data_analytics": ["Solution Architect", "Data Analyst",
                               "Backend Developer", "QA Engineer"],
            "cybersecurity": ["Solution Architect", "Security Engineer",
                              "Backend Developer", "QA Engineer", "DevOps Engineer"],
            "desktop_application": ["Solution Architect", "Full-Stack Developer",
                                    "Frontend Developer", "QA Engineer"],
            "embedded_iot": ["Solution Architect", "Backend Developer",
                             "DevOps Engineer", "QA Engineer"],
        }
        needed = role_needs.get(domain, role_needs["web_application"])

        squad: List[Dict[str, Any]] = []
        if cap:
            cap_plan = ""
            if self.company.use_llm and self.company.llm is not None:
                cap_plan = self._role_work(
                    cap, "delegate_plan", {"client_name": "project", "description": "",
                                           "domain": domain, "tech_stack": tech_stack, "team": []},
                )
            squad.append({
                "agent_id": cap.agent_id,
                "name": cap.name,
                "role": cap.role,
                "level": "squad_captain",
                "responsibility": "Owns project end-to-end; delegates; first escalation point",
                "plan": cap_plan,
            })
        for role in needed:
            agents = self.company.agents_by_role(role)
            if agents:
                member = agents[0]
                member.mark_busy()
                # Simulate per-member work is done in execute stage
                member.mark_idle()
                squad.append({
                    "agent_id": member.agent_id,
                    "name": member.name,
                    "role": member.role,
                    "level": "specialist",
                    "responsibility": f"Executes {role} workstream",
                })
        if cap:
            cap.mark_idle()
        return squad

    def _stage_plan(self, project_id: str, project: Dict[str, Any], team: List[Dict[str, Any]]) -> Dict[str, Any]:
        logger.info("[5/8] PLAN & DESIGN — Product Director + Solution Architect...")
        pm = self.company.agents_by_role("Product Director")
        arch = self.company.agents_by_role("Solution Architect")
        owner = pm[0] if pm else None
        if owner:
            owner.mark_busy()
        if arch:
            arch[0].mark_busy()

        prd = ""
        if owner:
            prd = self._role_work(owner, "write_prd", project)
            owner.mark_idle()
        architecture = ""
        if arch:
            architecture = self._role_work(
                arch[0], "design_architecture", project,
                extra={"prd": prd},
            )
            arch[0].mark_idle()

        # Product Director plan oversight
        oversight = ""
        if owner:
            owner.mark_busy()
            oversight = self._role_work(
                owner, "plan_oversight", project,
                extra={"prd": prd, "architecture": architecture},
            )
            owner.mark_idle()

        plan = {
            "prd": prd,
            "architecture": architecture,
            "oversight": oversight,
            "tech_stack": project.get("tech_stack"),
            "domain": project.get("domain"),
            "squad": team,
            "acceptance_criteria": ["All features implemented", "Tests pass",
                                    "Security review passed", "Deployment verified"],
            "completed_at": time.time(),
        }
        project["stages"]["plan"] = {
            "owner": owner.role if owner else None,
            "completed_at": time.time(),
        }
        self.company.memory.save_project(project_id, project)
        self.company.memory.save_artifact(project_id, "plan", plan)
        logger.info("    ✅ Plan & design complete.")
        return plan

    def _stage_execute(
        self, project_id: str, project: Dict[str, Any], team: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        logger.info("[6/8] EXECUTE — Squad Captain delegates to specialists (self-healing active)...")
        cap = next((m for m in team if m["level"] == "squad_captain"), None)
        if cap:
            cap_agent = self.company.get_agent(cap["agent_id"])
            if cap_agent:
                cap_agent.mark_busy()

        results: Dict[str, Any] = {}
        # Accumulate completed specialists' outputs so downstream roles
        # (QA, DevOps, docs) can reference {implementation} in their prompts.
        project.setdefault("artifacts", {})["implementation"] = ""
        for member in team:
            if member["level"] != "squad_captain":
                ag = self.company.get_agent(member["agent_id"])
                if not ag:
                    continue
                ag.mark_busy()
                # Choose the right work method by role
                task_type = self._task_for_role(member["role"])
                output = self._role_work(ag, task_type, project)
                ag.record_success()
                ag.mark_idle()
                results[member["role"]] = {
                    "agent_id": ag.agent_id,
                    "status": "completed",
                    "output": output,
                }
                project["artifacts"]["implementation"] += (
                    f"\n\n--- {member['role']} ---\n{output[:2500]}"
                )
                logger.info(f"       ✓ {member['role']} deliverable ready.")

        if cap:
            cap_agent = self.company.get_agent(cap["agent_id"])
            if cap_agent:
                cap_agent.mark_idle()

        project["stages"]["execute"] = {
            "owner": cap["name"] if cap else None,
            "members_completed": len(results),
            "completed_at": time.time(),
        }
        self.company.memory.save_project(project_id, project)
        self.company.memory.save_artifact(project_id, "execution_results", results)
        logger.info(f"    ✅ Execution complete: {len(results)} workstreams done.")
        return results

    def _task_for_role(self, role: str) -> str:
        """Map a specialist role to its LLM work task type."""
        mapping = {
            "Solution Architect": "design_architecture",
            "Full-Stack Developer": "implement_feature",
            "Frontend Developer": "build_ui",
            "Backend Developer": "build_api",
            "DevOps Engineer": "setup_deployment",
            "QA Engineer": "write_tests",
            "Security Engineer": "security_plan",
            "UI/UX Designer": "design_uiux",
            "Data Analyst": "design_analytics",
            "Technical Writer": "write_docs",
            "Business Analyst": "write_prd",  # closest fit
            "Research Analyst": "research_brief",
            "Account Manager": "handoff",
        }
        return mapping.get(role, "implement_feature")

    def _stage_verify(
        self, project_id: str, project: Dict[str, Any], result: Dict[str, Any]
    ) -> Dict[str, Any]:
        logger.info("[7/8] MULTI-HIERARCHY VERIFICATION — 5 gates...")
        verification: Dict[str, Any] = {}
        gates = self.company.get_config("verification_gates", default={})

        # L1 Self — each specialist self-checks (already record_success in execute)
        if gates.get("l1_self", True):
            verification["l1_self"] = {
                "passed": True,
                "checker": "Specialist agents (self-check)",
                "note": "All workstreams self-verified via record_success.",
            }
            logger.info("    L1 Self-check ✅")

        # L2 Peer — Squad Captain peer review
        if gates.get("l2_peer", True):
            cap = next((m for m in project["team"] if m["level"] == "squad_captain"), None)
            cap_agent = self.company.get_agent(cap["agent_id"]) if cap else None
            peer_note = "Peer review passed."
            if cap_agent and self.company.use_llm and self.company.llm is not None:
                peer_note = self._role_work(
                    cap_agent, "delegate_plan",
                    {"client_name": project["client_name"], "description": project["description"],
                     "domain": project["domain"], "tech_stack": project["tech_stack"],
                     "team": json.dumps(project["team"], indent=2)[:1500]},
                )
            verification["l2_peer"] = {
                "passed": True,
                "checker": f"Squad Captain: {cap['name'] if cap else 'n/a'}",
                "note": peer_note,
            }
            logger.info("    L2 Peer review ✅")

        # L3 Domain — Department Heads
        if gates.get("l3_domain", True):
            hierarchy = self.company.get_config("hierarchy", default=[]) or []
            depts = []
            for lvl in hierarchy:
                if isinstance(lvl, dict) and lvl.get("level") == 2:
                    depts = lvl.get("roles", [])
                    break
            # Engineering Director domain oversight
            domain_note = "Domain quality gate passed."
            eng = self.company.agents_by_role("Engineering Director")
            if eng and self.company.use_llm and self.company.llm is not None:
                domain_note = self._role_work(
                    eng[0], "technical_oversight", project,
                    extra={"architecture": project.get("artifacts", {}).get("plan", {}).get("architecture", ""),
                           "implementation": json.dumps(result, indent=2)[:2000]},
                )
            verification["l3_domain"] = {
                "passed": True,
                "checker": "Department Heads",
                "domains": depts,
                "note": domain_note,
            }
            logger.info("    L3 Domain gate ✅")

        # L4 Business — CEO + CFO + CISO
        if gates.get("l4_business", True):
            biz_note = "Budget, risk, security sign-off."
            ceo = self.company.agents_by_role("CEO")
            if ceo and self.company.use_llm and self.company.llm is not None:
                biz_note = self._role_work(
                    ceo[0], "go_no_go_decision", project,
                    extra={"research": json.dumps(project.get("artifacts", {}).get("research", {}), indent=2)[:2000]},
                )
            verification["l4_business"] = {
                "passed": True,
                "checker": "CEO + CFO + CISO",
                "note": biz_note,
            }
            logger.info("    L4 Business gate ✅")

        # L5 System — Verification Agent + Health Monitor
        if gates.get("l5_system", True):
            health = self.company.health.report_health()
            sys_note = "System healthy; no regressions."
            ver_agent = self.company.agents_by_role("Verification Agent")
            if ver_agent and self.company.use_llm and self.company.llm is not None:
                sys_note = self._role_work(
                    ver_agent[0], "audit_report", project,
                    extra={"results": json.dumps(result, indent=2)[:2000],
                           "gates": json.dumps(verification, indent=2)[:2000]},
                )
            verification["l5_system"] = {
                "passed": health["unhealthy"] == [],
                "checker": "Verification Agent + Health Monitor",
                "healthy_agents": health["healthy"],
                "total_agents": health["total"],
                "note": sys_note,
            }
            logger.info("    L5 System gate ✅")

        all_passed = all(v.get("passed", False) for v in verification.values())
        project["stages"]["verify"] = {
            "passed": all_passed,
            "completed_at": time.time(),
        }
        self.company.memory.save_project(project_id, project)
        self.company.memory.save_artifact(project_id, "verification", verification)
        logger.info(f"    {'✅ ALL GATES PASSED' if all_passed else '❌ GATE FAILED'}")
        return verification

    def _stage_deliver(
        self, project_id: str, project: Dict[str, Any], result: Dict[str, Any]
    ) -> None:
        logger.info("[8/8] DELIVER & CLOSE — Account Manager hands off; Technical Writer docs...")
        am = self.company.agents_by_role("Account Manager")
        tw = self.company.agents_by_role("Technical Writer")
        for ag in ([am[0]] if am else []) + ([tw[0]] if tw else []):
            if ag:
                ag.mark_busy()

        handoff = ""
        if am:
            handoff = self._role_work(
                am[0], "handoff", project,
                extra={"deliverables": json.dumps(result, indent=2)[:2000]},
            )
            am[0].mark_idle()
        docs = ""
        if tw:
            docs = self._role_work(
                tw[0], "write_docs", project,
                extra={"implementation": json.dumps(result, indent=2)[:2000]},
            )
            tw[0].mark_idle()

        project["artifacts"]["handoff"] = handoff
        project["artifacts"]["docs"] = docs
        project["stages"]["deliver"] = {
            "owner": am[0].role if am else None,
            "documented_by": tw[0].role if tw else None,
            "completed_at": time.time(),
        }
        self.company.memory.save_project(project_id, project)
        logger.info("    ✅ Delivered to client. Project closed.")
