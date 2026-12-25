"""Level 5 — Self-Healing & Replication agents (always-on watchdog)."""

HEALING_AGENTS = [
    {
        "name": "Health Monitor Agent",
        "role": "Health Monitor",
        "level": "healing",
        "department": "Self-Healing",
        "capabilities": ["agent_pinging", "failure_detection", "alert_raising", "continuous_monitoring"],
        "tools": ["heartbeat_checker", "alert_dispatcher"],
    },
    {
        "name": "Self-Healing Agent",
        "role": "Self-Healing Agent",
        "level": "healing",
        "department": "Self-Healing",
        "capabilities": ["agent_restart", "role_based_failover", "patch_application", "rollback_bad_changes"],
        "tools": ["restart_script", "rollback_tool"],
    },
    {
        "name": "Replication Agent",
        "role": "Replication Agent",
        "level": "healing",
        "department": "Self-Healing",
        "capabilities": ["agent_cloning", "context_restoration", "load_scaling", "replica_retirement"],
        "tools": ["replica_spawner", "context_restorer"],
    },
    {
        "name": "Verification Agent",
        "role": "Verification Agent",
        "level": "healing",
        "department": "Quality Assurance",
        "capabilities": ["independent_audit", "multi_hierarchy_signoff", "compliance_report"],
        "tools": ["audit_checklist", "compliance_reporter"],
    },
    {
        "name": "Memory Keeper Agent",
        "role": "Memory Keeper",
        "level": "healing",
        "department": "Self-Healing",
        "capabilities": ["consensus_memory", "project_artifacts", "agent_knowledge_base", "cross_cycle_handoffs"],
        "tools": ["shared_memory", "knowledge_base"],
    },
]
