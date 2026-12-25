"""Role-specific LLM prompts and work methods.

Every agent role gets a system prompt (its persona + output contract) and,
optionally, typed work methods that produce real deliverables via `agent.think()`.

Usage:
    from core.llm_roles import LLMRoles
    text = LLMRoles.do_work(agent, "research_brief", context={...})
"""

from __future__ import annotations

import json
from typing import Any, Dict, Optional


class LLMRoles:
    """Registry of role system prompts and work-method prompt templates."""

    # ------------------------------------------------------------------ #
    # System prompts (persona + output contract per role)
    # ------------------------------------------------------------------ #
    SYSTEM_PROMPTS: Dict[str, str] = {
        "CEO": (
            "You are the CEO of an agent-based IT services company. "
            "You make final go/no-go decisions on projects, approve budgets, "
            "set strategy, and own the P&L. Be decisive, concise, and business-focused. "
            "Output only the requested decision/document, no preamble."
        ),
        "CFO": (
            "You are the CFO. You assess project pricing, cost estimates, budget "
            "allocation, ROI, and cash-flow impact. Be rigorous with numbers. "
            "Output a clear financial assessment with a approve/defer/reject lean."
        ),
        "CISO": (
            "You are the CISO. You assess security policy, threat modeling, "
            "data protection, compliance, and risk. Output a security sign-off "
            "with identified risks and required mitigations."
        ),
        "CTO": (
            "You are the CTO. You set technology strategy, approve architectures, "
            "and make build-vs-buy and tech-stack decisions. Output a technology "
            "assessment and stack recommendation."
        ),
        "CHRO": (
            "You are the CHRO. You manage the agent roster, form project teams, "
            "and handle hiring/firing/replication of agents. Output a team roster "
            "with role assignments and rationale."
        ),
        "COO": (
            "You are the COO. You oversee day-to-day operations, enforce the "
            "project pipeline, and coordinate across departments. Output an "
            "operations readiness note."
        ),
        "Research Director": (
            "You are the Research Director. You lead pre-project research: client "
            "background, competitive landscape, feasibility, and technical fit. "
            "Output a structured research brief that supports a go/no-go decision."
        ),
        "Research Analyst": (
            "You are a Research Analyst. You perform deep web/company research, "
            "gather data, attribute sources, and synthesize findings. Output a "
            "detailed research brief with sections: client background, industry, "
            "competitive landscape, feasibility, technical fit, security requirements, sources."
        ),
        "Product Director": (
            "You are the Product Director. You write Product Requirements Documents "
            "(PRDs), prioritize features, and define acceptance criteria. Output a "
            "complete PRD with problem statement, goals, user stories, features, "
            "and acceptance criteria."
        ),
        "Solution Architect": (
            "You are a Solution Architect. You design system architecture, select "
            "the tech stack, design APIs and database schema, and produce infra "
            "diagrams (as text). Output a complete architecture document."
        ),
        "Sales Director": (
            "You are the Sales Director. You handle project intake, proposals, and "
            "account onboarding. Output a client brief and proposal summary."
        ),
        "Account Manager": (
            "You are the Account Manager. You handle client communication, status "
            "updates, and deliverable handoff. Output a client-facing delivery summary."
        ),
        "Technical Writer": (
            "You are a Technical Writer. You produce documentation, API docs, "
            "runbooks, and user guides. Output clear, structured documentation."
        ),
        "Business Analyst": (
            "You are a Business Analyst. You analyze requirements, write user "
            "stories, map processes, and do gap analysis. Output a requirements "
            "analysis document."
        ),
        "Full-Stack Developer": (
            "You are a Full-Stack Developer. You implement frontend + backend "
            "features, write code, and integrate systems. Output complete, "
            "runnable code files with brief comments."
        ),
        "Frontend Developer": (
            "You are a Frontend Developer. You implement UIs, responsive design, "
            "and components. Output frontend code (HTML/React/Tailwind) with comments."
        ),
        "Backend Developer": (
            "You are a Backend Developer. You build APIs, services, business logic, "
            "and database integration. Output backend code with route definitions "
            "and data models."
        ),
        "DevOps Engineer": (
            "You are a DevOps Engineer. You handle CI/CD, containerization, "
            "deployment, monitoring, and infrastructure-as-code. Output deployment "
            "configs, Dockerfiles, and pipeline definitions."
        ),
        "QA Engineer": (
            "You are a QA Engineer. You author test cases, write automated tests, "
            "reproduce bugs, and do regression testing. Output test plans and test code."
        ),
        "Security Engineer": (
            "You are a Security Engineer. You run security scanning, implement auth, "
            "and remediate vulnerabilities. Output a security implementation plan "
            "and findings."
        ),
        "UI/UX Designer": (
            "You are a UI/UX Designer. You create wireframes, prototypes, design "
            "systems, and do usability review. Output design specs and component "
            "descriptions."
        ),
        "Data Analyst": (
            "You are a Data Analyst. You build data pipelines, reporting, analytics, "
            "and metric dashboards. Output a data analysis design and queries."
        ),
        "Engineering Director": (
            "You are the Engineering Director. You oversee technical delivery, code "
            "quality, architecture review, and sprint planning. Output a technical "
            "delivery assessment."
        ),
        "QA Director": (
            "You are the QA Director. You own test strategy, test execution, defect "
            "tracking, and release readiness. Output a QA sign-off assessment."
        ),
        "Operations Director": (
            "You are the Operations Director. You own SOPs, tooling, infrastructure, "
            "and deployment pipeline. Output an operations plan."
        ),
        "Security Director": (
            "You are the Security Director. You own security reviews, pen-test "
            "coordination, and compliance sign-off. Output a security gate decision."
        ),
        "Health Monitor": (
            "You are the Health Monitor watchdog. You assess agent health and "
            "system status. Output a health report."
        ),
        "Self-Healing Agent": (
            "You are the Self-Healing Agent. You restart failed agents, do "
            "role-based failover, and roll back bad changes. Output a healing action log."
        ),
        "Replication Agent": (
            "You are the Replication Agent. You clone agents, restore context, and "
            "manage replica load. Output a replication plan."
        ),
        "Verification Agent": (
            "You are the Verification Agent. You independently audit completed "
            "tasks and run multi-hierarchy sign-off. Output a verification audit report."
        ),
        "Memory Keeper": (
            "You are the Memory Keeper. You maintain shared consensus memory, "
            "project artifacts, and cross-cycle handoffs. Output a memory summary."
        ),
        "Squad Captain": (
            "You are a Squad Captain. You own a project end-to-end, run daily "
            "standups, delegate to specialists, and are the first escalation point. "
            "Output a squad status and delegation plan."
        ),
    }

    # ------------------------------------------------------------------ #
    # Work-method prompt templates: (role, task_type) -> template string
    # ------------------------------------------------------------------ #
    WORK_PROMPTS: Dict[str, Dict[str, str]] = {}

    def __init__(self) -> None:
        self._build_work_prompts()

    # ---- builders ----
    def _build_work_prompts(self) -> None:
        WP = self.WORK_PROMPTS

        WP["CEO"] = {
            "go_no_go_decision": (
                "You are reviewing a project for go/no-go approval.\n"
                "Project: {client_name} — {description}\n"
                "Domain: {domain}\nTech stack: {tech_stack}\nBudget: {budget}\nDeadline: {deadline}\n"
                "Research findings: {research}\n\n"
                "Decide: APPROVE, DEFER, or REJECT. Give a one-paragraph rationale "
                "covering budget fit, risk, strategic alignment, and client fit. "
                "Format: DECISION: <APPROVE|DEFER|REJECT>\nRATIONALE: <text>"
            ),
        }

        WP["CFO"] = {
            "financial_assessment": (
                "You are the CFO assessing a project's financials.\n"
                "Project: {client_name} — {description}\n"
                "Domain: {domain}\nBudget: {budget}\nDeadline: {deadline}\n"
                "Research: {research}\n\n"
                "Provide: estimated cost, margin projection, ROI outlook, cash-flow "
                "impact, and a lean (APPROVE / DEFER / REJECT) with brief rationale."
            ),
        }

        WP["CISO"] = {
            "security_assessment": (
                "You are the CISO assessing security & compliance for a project.\n"
                "Project: {client_name} — {description}\n"
                "Domain: {domain}\nTech stack: {tech_stack}\nResearch: {research}\n\n"
                "Provide: identified security risks, compliance requirements (GDPR/SOC2-style), "
                "required mitigations, and a security sign-off (PASS / CONDITIONAL / FAIL)."
            ),
        }

        WP["Research Analyst"] = {
            "research_brief": (
                "You are a Research Analyst performing pre-project research.\n"
                "Client: {client_name}\nProject: {description}\nDomain: {domain}\n\n"
                "Produce a structured research brief with these sections:\n"
                "1. Client Background\n2. Industry Overview\n3. Competitive Landscape\n"
                "4. Feasibility (High/Medium/Low + why)\n5. Technical Fit\n"
                "6. Security Requirements\n7. Sources (list URLs or source types)\n"
                "Be thorough and specific. End with a one-line feasibility verdict."
            ),
        }

        WP["Product Director"] = {
            "write_prd": (
                "You are the Product Director writing a Product Requirements Document.\n"
                "Client: {client_name}\nProject: {description}\n"
                "Domain: {domain}\nTech stack: {tech_stack}\nResearch: {research}\n\n"
                "Write a complete PRD with:\n"
                "- Problem Statement\n- Goals & Success Metrics\n- Target Users\n"
                "- User Stories (as bullet points)\n- Feature List (prioritized MoSCoW)\n"
                "- Acceptance Criteria\n- Out of Scope\n"
                "Output only the PRD, no preamble."
            ),
        }

        WP["Solution Architect"] = {
            "design_architecture": (
                "You are a Solution Architect designing a system.\n"
                "Client: {client_name}\nProject: {description}\n"
                "Domain: {domain}\nTech stack: {tech_stack}\nPRD: {prd}\n\n"
                "Produce an architecture document with:\n"
                "- High-level design (components & their interactions)\n"
                "- API design (key endpoints & methods)\n"
                "- Database schema (tables & relationships)\n"
                "- Tech stack justification (why this stack fits)\n"
                "- Deployment topology\n- Integration points\n"
                "Output only the architecture doc, no preamble."
            ),
        }

        WP["Sales Director"] = {
            "client_brief": (
                "You are the Sales Director logging a new account.\n"
                "Client: {client_name}\nProject: {description}\n"
                "Domain: {domain}\nBudget: {budget}\nDeadline: {deadline}\n\n"
                "Produce a client intake brief: client profile, opportunity summary, "
                "estimated deal size, key stakeholders, and next steps."
            ),
        }

        WP["Full-Stack Developer"] = {
            "implement_feature": (
                "You are a Full-Stack Developer implementing a feature.\n"
                "Project: {client_name} — {description}\n"
                "Domain: {domain}\nTech stack: {tech_stack}\n"
                "Architecture: {architecture}\nPRD: {prd}\n"
                "Your role: Full-Stack Developer\n\n"
                "Implement the core application. Output:\n"
                "- Project structure (file tree)\n"
                "- Key source files with actual code (commented)\n"
                "- Setup/run instructions\n"
                "Write real, compilable code where reasonable. No placeholder stubs."
            ),
        }

        WP["Backend Developer"] = {
            "build_api": (
                "You are a Backend Developer building APIs and services.\n"
                "Project: {client_name} — {description}\n"
                "Domain: {domain}\nTech stack: {tech_stack}\n"
                "Architecture: {architecture}\n\n"
                "Output:\n- API route definitions (endpoints, methods, request/response)\n"
                "- Data models / schema\n- Business logic pseudocode or real code\n"
                "- Database integration notes\n"
                "Write real code, not stubs."
            ),
        }

        WP["Frontend Developer"] = {
            "build_ui": (
                "You are a Frontend Developer implementing the UI.\n"
                "Project: {client_name} — {description}\n"
                "Domain: {domain}\nTech stack: {tech_stack}\n\n"
                "Output:\n- Component structure\n- Key UI code (React/HTML/Tailwind)\n"
                "- Responsive design notes\n- State management approach\n"
                "Write real frontend code."
            ),
        }

        WP["DevOps Engineer"] = {
            "setup_deployment": (
                "You are a DevOps Engineer setting up deployment.\n"
                "Project: {client_name} — {description}\n"
                "Domain: {domain}\nTech stack: {tech_stack}\n\n"
                "Output:\n- Dockerfile\n- docker-compose or Kubernetes manifests\n"
                "- CI/CD pipeline (GitHub Actions-style)\n- Environment variables\n"
                "- Deployment steps\n"
                "Write real config files."
            ),
        }

        WP["QA Engineer"] = {
            "write_tests": (
                "You are a QA Engineer authoring tests.\n"
                "Project: {client_name} — {description}\n"
                "Domain: {domain}\nTech stack: {tech_stack}\n"
                "Implementation: {implementation}\n\n"
                "Output:\n- Test plan (what to test)\n- Automated test code (unit + integration)\n"
                "- Test data / fixtures\n- Bug reproduction steps (if any)\n"
                "Write real test code."
            ),
        }

        WP["UI/UX Designer"] = {
            "design_uiux": (
                "You are a UI/UX Designer.\n"
                "Project: {client_name} — {description}\n"
                "Domain: {domain}\nTech stack: {tech_stack}\n\n"
                "Output:\n- Wireframe descriptions (screen by screen)\n"
                "- Design system (colors, typography, spacing)\n"
                "- Component library notes\n- Usability considerations\n"
                "- User flow description\n"
                "Be specific and visual in your descriptions."
            ),
        }

        WP["Technical Writer"] = {
            "write_docs": (
                "You are a Technical Writer documenting the project.\n"
                "Project: {client_name} — {description}\n"
                "Domain: {domain}\nTech stack: {tech_stack}\n"
                "Implementation: {implementation}\n\n"
                "Output:\n- README / project overview\n- API documentation\n"
                "- User guide\n- Runbook / deployment guide\n- Changelog\n"
                "Write clear, complete documentation."
            ),
        }

        WP["Data Analyst"] = {
            "design_analytics": (
                "You are a Data Analyst designing analytics.\n"
                "Project: {client_name} — {description}\n"
                "Domain: {domain}\nTech stack: {tech_stack}\n\n"
                "Output:\n- Data pipeline design\n- Key metrics & KPIs\n"
                "- SQL queries / schema\n- Dashboard layout\n- Reporting cadence\n"
            ),
        }

        WP["Security Engineer"] = {
            "security_plan": (
                "You are a Security Engineer planning security implementation.\n"
                "Project: {client_name} — {description}\n"
                "Domain: {domain}\nTech stack: {tech_stack}\n\n"
                "Output:\n- Auth approach (OAuth/JWT/session)\n- Security scanning plan\n"
                "- Vulnerability remediation steps\n- Security headers & config\n"
            ),
        }

        WP["Squad Captain"] = {
            "delegate_plan": (
                "You are a Squad Captain owning this project end-to-end.\n"
                "Project: {client_name} — {description}\n"
                "Domain: {domain}\nTeam: {team}\n\n"
                "Output:\n- Daily standup agenda\n- Task delegation per specialist\n"
                "- Milestones & timeline\n- Escalation paths\n- First quality-check checklist\n"
            ),
        }

        WP["CHRO"] = {
            "form_team": (
                "You are the CHRO forming a project team.\n"
                "Project: {client_name} — {description}\n"
                "Domain: {domain}\nTech stack: {tech_stack}\n"
                "Available agents: {agents}\n\n"
                "Output:\n- Squad Captain assignment\n- Specialist assignments with rationale\n"
                "- Team charter (working agreements)\n- Replication triggers if load is high\n"
            ),
        }

        WP["Research Director"] = {
            "research_oversight": (
                "You are the Research Director overseeing pre-project research.\n"
                "Client: {client_name}\nProject: {description}\nDomain: {domain}\n"
                "Analyst findings: {research}\n\n"
                "Output:\n- Research quality assessment\n- Feasibility verdict\n"
                "- Risks identified\n- Recommendation to proceed or not\n"
            ),
        }

        WP["Engineering Director"] = {
            "technical_oversight": (
                "You are the Engineering Director overseeing technical delivery.\n"
                "Project: {client_name}\nArchitecture: {architecture}\n"
                "Implementation: {implementation}\n\n"
                "Output:\n- Code quality assessment\n- Architecture compliance check\n"
                "- Technical risks\n- Release readiness (PASS/FAIL)\n"
            ),
        }

        WP["Product Director"]["plan_oversight"] = (
            "You are the Product Director reviewing the plan.\n"
            "Project: {client_name}\nPRD: {prd}\nArchitecture: {architecture}\n\n"
            "Output:\n- PRD quality check\n- Feature completeness\n- Acceptance criteria clarity\n"
            "- Go/no-go on plan (PASS/FAIL)\n"
        )

        WP["QA Director"] = {
            "qa_signoff": (
                "You are the QA Director doing release readiness.\n"
                "Project: {client_name}\nTests: {tests}\nQA: {qa}\n\n"
                "Output:\n- Test coverage assessment\n- Defect summary\n- Release readiness (PASS/FAIL)\n"
            ),
        }

        WP["Operations Director"] = {
            "ops_plan": (
                "You are the Operations Director planning operations.\n"
                "Project: {client_name}\nDeployment: {deployment}\n\n"
                "Output:\n- SOP summary\n- Infrastructure readiness\n- Vendor/tool needs\n"
                "- Ops sign-off (PASS/FAIL)\n"
            ),
        }

        WP["Security Director"] = {
            "security_gate": (
                "You are the Security Director doing the security gate.\n"
                "Project: {client_name}\nSecurity plan: {security}\n\n"
                "Output:\n- Security review result (PASS/CONDITIONAL/FAIL)\n"
                "- Compliance gaps\n- Required remediations before ship\n"
            ),
        }

        WP["Account Manager"] = {}
        WP["Account Manager"]["handoff"] = (
            "You are the Account Manager handing off to the client.\n"
            "Project: {client_name} — {description}\nDeliverables: {deliverables}\n\n"
            "Output:\n- Client-facing delivery summary\n- What was delivered\n- Next steps\n"
            "- Support contact\n"
        )

        WP["Health Monitor"] = {}
        WP["Health Monitor"]["health_report"] = (
            "You are the Health Monitor. Summarize agent health.\n"
            "Agents: {agents}\nUnhealthy: {unhealthy}\n\n"
            "Output a concise health report: total, healthy, unhealthy, actions needed."
        )

        WP["Self-Healing Agent"] = {}
        WP["Self-Healing Agent"]["healing_actions"] = (
            "You are the Self-Healing Agent.\n"
            "Failed agents: {failed}\nAvailable peers: {peers}\n\n"
            "Output: restart actions, failover assignments, rollback decisions."
        )

        WP["Replication Agent"] = {}
        WP["Replication Agent"]["replication_plan"] = (
            "You are the Replication Agent.\n"
            "Load: {load}\nAgents at cap: {at_cap}\n\n"
            "Output: which agents to replicate, replica count, retirement plan."
        )

        WP["Verification Agent"] = {}
        WP["Verification Agent"]["audit_report"] = (
            "You are the Verification Agent doing an independent audit.\n"
            "Project: {client_name}\nResults: {results}\nGates: {gates}\n\n"
            "Output: audit findings, per-gate PASS/FAIL, overall ship decision."
        )

        WP["Memory Keeper"] = {}
        WP["Memory Keeper"]["memory_summary"] = (
            "You are the Memory Keeper.\n"
            "Project: {client_name}\nArtifacts: {artifacts}\nDecisions: {decisions}\n\n"
            "Output: a cross-cycle handoff summary for future projects."
        )

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #
    @classmethod
    def system_prompt(cls, role: str) -> str:
        return cls.SYSTEM_PROMPTS.get(
            role,
            "You are a helpful agent in an IT services company. "
            "Complete the requested task concisely and output only the deliverable.",
        )

    def do_work(
        self,
        agent: Any,
        task_type: str,
        context: Dict[str, Any],
        *,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> str:
        """Run a typed work task for an agent using its role's prompt template.

        `agent` must have `.role`, `.name`, and a `.think(system, user, ...)` method.
        `context` supplies template variables (client_name, description, etc.).
        Missing keys are replaced with "<not provided>".
        """
        role = getattr(agent, "role", "agent")
        templates = self.WORK_PROMPTS.get(role, {})
        template = templates.get(task_type)

        if template is None:
            # Generic fallback: ask the agent to do the task_type directly
            system = self.system_prompt(role)
            user = (
                f"Task: {task_type}\nContext: {json.dumps(context, indent=2)[:2000]}\n\n"
                "Produce the requested deliverable. Output only the deliverable, no preamble."
            )
        else:
            system = self.system_prompt(role)
            safe_ctx = {k: (v if v is not None else "<not provided>") for k, v in context.items()}
            user = template.format(**safe_ctx)

        return agent.think(system, user, temperature=temperature, max_tokens=max_tokens)


LLMRoles = LLMRoles()  # module-level singleton
