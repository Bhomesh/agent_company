# 🏢 Agent Company — Phase 1 Core

A complete, runnable **agent-based company** where every person is an agent.
Supports **all IT industries**, uses a **full-team model**, and lets the **tech stack vary per project**.

Built with self-healing, replication, and multi-hierarchy verification gates.

---

## What this is (Phase 1)

- **28 agents** across 5 hierarchy levels (Founder → Executive → Department Head → Squad Captain → Specialist → Self-Healing/Replication)
- **Full-team formation**: Squad Captain + domain-matched specialists per project
- **Industry-agnostic**: web, mobile, AI/ML, cloud, data, security, desktop, embedded/IoT
- **Variable tech stack**: chosen per project from `config/tech_stacks.yaml`
- **Self-healing**: health monitor, auto-restart, role-based failover, circuit breaker
- **Replication**: spawns replica agents on failure/load, restores context from memory
- **Project pipeline**: intake → research gate → go/no-go → team → plan → execute → verify → deliver
- **5 verification gates** before anything ships (self → peer → domain → business → system)

---

## Quick Start

```bash
# 1. Go into the project folder
cd "C:\Users\bhome\agent_company"

# 2. Install optional YAML support (for config loading)
pip install pyyaml

# 3. Run the company
python main.py
```

### Menu options
1. **Create new project / onboard account** — enters a client, picks an IT domain + tech stack, runs the full pipeline
2. **View company status** — agent health, departments, running state
3. **List all agents** — full roster by hierarchy level
4. **Run health check** — triggers self-healing on unhealthy agents
5. **Show memory / decisions** — stored projects & Go/No-Go decisions
6. **Exit**

---

## Project Lifecycle (per client project)

```
1. INTAKE          → Sales Director logs the account
2. RESEARCH GATE   → Research Director + Research Analyst (mandatory before any work)
3. GO / NO-GO      → CEO + CFO + CISO approve budget, risk, security
4. TEAM FORMATION  → CHRO + Department Heads assemble a FULL squad
5. PLAN & DESIGN   → Product Director + Solution Architect (PRD + architecture)
6. EXECUTE         → Squad Captain delegates to specialists (self-healing active)
7. VERIFY          → 5 hierarchical gates must all pass
8. DELIVER & CLOSE → Account Manager hands off; Technical Writer docs
```

> **No project starts without the research gate + Go/No-Go approval.** This matches your "first we need to research" requirement.

---

## Tech Stack (varies per requirement)

Defined in `config/tech_stacks.yaml`. Current domains:

| Domain | Example stacks |
|--------|----------------|
| Web Application | React + Node.js + PostgreSQL; Next.js + PostgreSQL |
| Mobile Application | React Native + Node.js; Flutter + FastAPI + PostgreSQL |
| AI / ML Application | Python FastAPI + React + Vector DB (LangChain/LlamaIndex) |
| Cloud Infrastructure | Terraform + Kubernetes + Docker + CI/CD |
| Data Analytics | Python + SQL + Airflow + PowerBI/Tableau |
| Cybersecurity | Python + React + SIEM/SOAR stack |
| Desktop Application | Electron + Node.js + SQLite |
| Embedded / IoT | C/C++ + Python + MQTT + Cloud IoT |

Add new domains/stacks in `config/tech_stacks.yaml` — no code change needed.

---

## Self-Healing & Replication

- **Health Monitor** (always-on): pings every agent every 30s
- **Self-Healing Agent**: restarts failed agents, applies role-based failover, rolls back bad changes
- **Replication Agent**: clones an agent (same role/tools), restores its context from `memory/`, caps at 2 replicas per role
- **Circuit breaker**: if a department is unhealthy, it's paused and leadership is alerted

---

## File Layout

```
agent_company/
├── main.py              # CLI entry point
├── README.md
├── config/
│   ├── company.yaml     # Company charter, hierarchy, gates, pipeline
│   └── tech_stacks.yaml # Per-domain tech stacks (variable)
├── core/
│   ├── agent.py         # Base Agent class
│   ├── memory.py        # Shared consensus memory (JSON)
│   ├── company.py       # Company orchestrator + roster
│   ├── health_monitor.py# Level 5 watchdog
│   ├── replicator.py    # Level 5 scaler / failover
│   └── pipeline.py      # Project lifecycle pipeline
├── agents/
│   ├── executive.py     # Level 1: CEO, COO, CFO, CTO, CISO, CHRO
│   ├── department.py    # Level 2: 7 department heads
│   ├── squad.py         # Level 3: Squad Captains
│   ├── specialist.py    # Level 4: 13 specialist agents
│   └── healing.py       # Level 5: Health, Healing, Replication, Verification, Memory Keeper
├── memory/              # Shared memory (projects, consensus, decisions, artifacts)
├── projects/            # Workspace for generated projects
└── logs/                # Company logs
```

---

## Next Phases (planned)

- **Phase 2**: Wire real LLM tool-use into agents (each agent calls an LLM for its role)
- **Phase 3**: Web dashboard to view agent health & project status live
- **Phase 4**: Persistent project artifacts (actual code/doc generation per workstream)

---

## License

MIT — build on it, replicate it, scale it.
