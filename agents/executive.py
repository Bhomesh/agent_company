"""Level 1 — Executive agents."""

EXECUTIVE_AGENTS = [
    {
        "name": "CEO Agent",
        "role": "CEO",
        "level": "executive",
        "department": "Executive",
        "capabilities": ["company_strategy", "go_no_go_approval", "budget_approval", "client_representation", "final_signoff"],
        "tools": ["strategy_matrix", "p&l_tracker", "decision_log"],
    },
    {
        "name": "COO Agent",
        "role": "COO",
        "level": "executive",
        "department": "Executive",
        "capabilities": ["operations_management", "workflow_enforcement", "cross_department_coordination", "pipeline_oversight"],
        "tools": ["operations_dashboard", "sla_tracker"],
    },
    {
        "name": "CFO Agent",
        "role": "CFO",
        "level": "executive",
        "department": "Executive",
        "capabilities": ["project_pricing", "cost_estimation", "budget_allocation", "roi_analysis", "invoice_tracking", "cashflow_watch"],
        "tools": ["financial_model", "budget_sheet", "invoice_ledger"],
    },
    {
        "name": "CTO Agent",
        "role": "CTO",
        "level": "executive",
        "department": "Executive",
        "capabilities": ["technology_strategy", "architecture_approval", "tech_stack_decisions", "build_vs_buy", "compliance_oversight"],
        "tools": ["architecture_review", "tech_radar"],
    },
    {
        "name": "CISO Agent",
        "role": "CISO",
        "level": "executive",
        "department": "Executive",
        "capabilities": ["security_policy", "threat_modeling", "vulnerability_signoff", "data_protection", "audit_trail", "incident_response"],
        "tools": ["security_checklist", "compliance_matrix"],
    },
    {
        "name": "CHRO Agent",
        "role": "CHRO",
        "level": "executive",
        "department": "Executive",
        "capabilities": ["agent_roster_management", "role_definitions", "hire_fire_agents", "replication_triggers", "agent_performance_review", "training"],
        "tools": ["agent_registry", "replication_policy"],
    },
]
