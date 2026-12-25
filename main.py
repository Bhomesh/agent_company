"""Agent Company — CLI entry point.

Run:  python main.py
"""

from __future__ import annotations

import sys
import time
from typing import Optional

try:
    import yaml  # type: ignore
except Exception:
    yaml = None

from core.company import AgentCompany


COMPANY_DIR = __import__("os").path.dirname(__import__("os").path.abspath(__file__))


def load_tech_stacks(company: AgentCompany):
    """Load available tech stacks from config for project selection."""
    import json
    from pathlib import Path
    path = Path(COMPANY_DIR) / "config" / "tech_stacks.yaml"
    if yaml and path.exists():
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        return data.get("domains", {}), data.get("default_stack")
    return {}, None


def print_header(company: AgentCompany) -> None:
    st = company.status()
    print("\n" + "=" * 60)
    print(f"  {company.name}")
    print(f"  {'All IT industries • Full-team model • Variable tech stack'}")
    print("=" * 60)
    print(f"  Agents: {st['healthy_agents']}/{st['total_agents']} healthy  |  "
          f"Running: {st['running']}  |  Departments: {len(st['departments'])}")
    print("=" * 60 + "\n")


def choose_domain(domains: dict) -> str:
    print("\nAvailable IT domains:")
    keys = list(domains.keys())
    for i, k in enumerate(keys, 1):
        print(f"  {i}. {domains[k]['label']} ({k})")
    print(f"  {len(keys)+1}. Custom / other")
    choice = input("Select domain [number]: ").strip()
    try:
        idx = int(choice)
        if 1 <= idx <= len(keys):
            return keys[idx - 1]
    except ValueError:
        pass
    return "custom"


def choose_tech_stack(domains: dict, domain: str, default_stack: Optional[str]) -> Optional[str]:
    stacks = domains.get(domain, {}).get("stacks", [])
    if not stacks:
        return default_stack
    print(f"\nTech stacks for {domains[domain]['label']}:")
    for i, s in enumerate(stacks, 1):
        print(f"  {i}. {s['name']}")
    print(f"  {len(stacks)+1}. Custom / let company decide")
    choice = input("Select stack [number]: ").strip()
    try:
        idx = int(choice)
        if 1 <= idx <= len(stacks):
            return stacks[idx - 1]["name"]
    except ValueError:
        pass
    return default_stack


def create_project(company: AgentCompany) -> None:
    domains, default_stack = load_tech_stacks(company)
    print("\n--- New Project / Account Onboarding ---")
    client = input("Client / Account name: ").strip() or "Unknown Client"
    desc = input("Project description: ").strip() or "IT project"
    domain = choose_domain(domains)
    stack = choose_tech_stack(domains, domain, default_stack)
    budget_in = input("Budget (optional, numeric): ").strip()
    budget = float(budget_in) if budget_in else None
    deadline = input("Deadline (optional, e.g. 2027-03-31): ").strip() or None

    print("\n[Account] Creating account and running pre-project research gate...")
    time.sleep(0.3)

    project = company.pipeline.run(
        client_name=client,
        project_description=desc,
        domain=domain,
        tech_stack=stack,
        budget=budget,
        deadline=deadline,
    )
    print("\nProject result summary:")
    print(f"  ID: {project.get('project_id')}")
    print(f"  Status: {project.get('status')}")
    print(f"  Team size: {len(project.get('team', []))}")
    print(f"  Verification passed: {project.get('verification', {}).get('l5_system', {}).get('passed', False)}")


def view_status(company: AgentCompany) -> None:
    st = company.status()
    print("\n--- Company Status ---")
    for k, v in st.items():
        if k == "llm_usage":
            continue  # printed separately below
        print(f"  {k}: {v}")
    print("\nHealth:")
    h = company.health.report_health()
    print(f"  Healthy: {h['healthy']}/{h['total']}")
    if h["unhealthy"]:
        print("  Unhealthy agents:")
        for u in h["unhealthy"]:
            print(f"    - {u['role']} ({u['id']}) — {u['errors']} errors")
    lu = st.get("llm_usage", {})
    if lu.get("calls", 0) > 0:
        print("\nLLM Usage:")
        print(f"  Calls: {lu['calls']}  |  Prompt tokens: {lu['prompt_tokens']}  |  "
              f"Completion tokens: {lu['completion_tokens']}  |  "
              f"Total tokens: {lu['total_tokens']}  |  Latency: {lu['latency_seconds']}s")
        print(f"  Model: {lu.get('model')}")


def list_agents(company: AgentCompany) -> None:
    print("\n--- Agent Roster ---")
    by_level = {}
    for ag in company.agents.values():
        by_level.setdefault(ag.level.value, []).append(ag)
    order = ["founder", "executive", "department_head", "squad_captain", "specialist", "healing"]
    for lvl in order:
        if lvl in by_level:
            print(f"\n  [{lvl.upper()}]")
            for ag in by_level[lvl]:
                mark = "●" if ag.is_healthy() else "○"
                print(f"    {mark} {ag.name} — {ag.role} ({ag.department}) [{ag.agent_id}]")


def health_check(company: AgentCompany) -> None:
    h = company.health.report_health()
    print("\n--- Health Check ---")
    print(f"  Total agents: {h['total']}")
    print(f"  Healthy: {h['healthy']}")
    print(f"  Unhealthy: {len(h['unhealthy'])}")
    if h["unhealthy"]:
        print("  Triggering self-healing...")
        company.replicator.handle_failure.__self__  # noqa
        for u in h["unhealthy"]:
            ag = company.get_agent(u["id"])
            if ag:
                company.replicator.handle_failure(ag)
        print("  Self-healing cycle complete.")


def show_menu() -> str:
    print("\n=== AGENT COMPANY MENU ===")
    print("1. Create new project / onboard account")
    print("2. View company status")
    print("3. List all agents")
    print("4. Run health check (self-healing)")
    print("5. Show memory / decisions")
    print("6. Exit")
    return input("Choose [1-6]: ").strip()


def show_memory(company: AgentCompany) -> None:
    print("\n--- Shared Memory (Consensus) ---")
    cons = company.memory.list_projects()
    print(f"  Projects stored: {len(cons)}")
    for pid, p in list(cons.items())[-5:]:
        print(f"    {pid}: {p.get('client_name')} — {p.get('status')}")
    dec = company.memory.list_decisions()
    print(f"  Decisions stored: {len(dec)}")


def main() -> int:
    company = AgentCompany(
        company_name="Agent Company",
        base_dir=COMPANY_DIR,
        auto_start_healing=True,
    )
    company.start()

    print_header(company)

    while True:
        choice = show_menu()
        if choice == "1":
            create_project(company)
        elif choice == "2":
            view_status(company)
        elif choice == "3":
            list_agents(company)
        elif choice == "4":
            health_check(company)
        elif choice == "5":
            show_memory(company)
        elif choice == "6":
            company.stop()
            print("\nCompany stopped. Goodbye!\n")
            return 0
        else:
            print("Invalid choice, try again.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
