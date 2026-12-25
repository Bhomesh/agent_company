"""Level 4 — Specialist agents (the doers)."""

SPECIALIST_AGENTS = [
    # Research
    {
        "name": "Research Analyst",
        "role": "Research Analyst",
        "level": "specialist",
        "department": "Research",
        "capabilities": ["deep_web_research", "company_research", "data_gathering", "source_attribution", "research_synthesis"],
        "tools": ["web_search", "source_citer"],
    },
    {
        "name": "Business Analyst",
        "role": "Business Analyst",
        "level": "specialist",
        "department": "Product",
        "capabilities": ["requirement_analysis", "user_stories", "process_mapping", "gap_analysis"],
        "tools": ["requirement_template", "process_mapper"],
    },
    # Architecture / Product
    {
        "name": "Solution Architect",
        "role": "Solution Architect",
        "level": "specialist",
        "department": "Engineering",
        "capabilities": ["system_design", "tech_selection", "api_design", "database_schema", "infra_diagrams"],
        "tools": ["architecture_diagrams", "api_spec_writer"],
    },
    # Development
    {
        "name": "Full-Stack Developer",
        "role": "Full-Stack Developer",
        "level": "specialist",
        "department": "Engineering",
        "capabilities": ["frontend_implementation", "backend_implementation", "feature_coding", "integration"],
        "tools": ["code_editor", "version_control"],
    },
    {
        "name": "Frontend Developer",
        "role": "Frontend Developer",
        "level": "specialist",
        "department": "Engineering",
        "capabilities": ["ui_implementation", "responsive_design", "component_library"],
        "tools": ["ui_framework", "design_system"],
    },
    {
        "name": "Backend Developer",
        "role": "Backend Developer",
        "level": "specialist",
        "department": "Engineering",
        "capabilities": ["api_development", "services", "business_logic", "database_integration"],
        "tools": ["api_framework", "orm"],
    },
    # DevOps
    {
        "name": "DevOps Engineer",
        "role": "DevOps Engineer",
        "level": "specialist",
        "department": "Operations",
        "capabilities": ["ci_cd", "containerization", "deployment", "monitoring", "infrastructure_as_code"],
        "tools": ["docker", "kubernetes", "ci_cd_pipeline"],
    },
    # QA
    {
        "name": "QA Engineer",
        "role": "QA Engineer",
        "level": "specialist",
        "department": "Quality Assurance",
        "capabilities": ["test_case_authoring", "automated_testing", "bug_reproduction", "regression_testing"],
        "tools": ["test_runner", "bug_tracker"],
    },
    # Security
    {
        "name": "Security Engineer",
        "role": "Security Engineer",
        "level": "specialist",
        "department": "Security",
        "capabilities": ["security_scanning", "auth_implementation", "vulnerability_remediation"],
        "tools": ["security_scanner", "auth_library"],
    },
    # Design
    {
        "name": "UI/UX Designer",
        "role": "UI/UX Designer",
        "level": "specialist",
        "department": "Product",
        "capabilities": ["wireframes", "prototypes", "design_system", "usability_review"],
        "tools": ["design_tool", "prototyping_tool"],
    },
    # Writing / Data / Account
    {
        "name": "Technical Writer",
        "role": "Technical Writer",
        "level": "specialist",
        "department": "Product",
        "capabilities": ["documentation", "api_docs", "runbooks", "user_guides", "changelog"],
        "tools": ["doc_generator", "changelog_template"],
    },
    {
        "name": "Data Analyst",
        "role": "Data Analyst",
        "level": "specialist",
        "department": "Operations",
        "capabilities": ["data_pipelines", "reporting", "analytics", "metric_dashboards"],
        "tools": ["sql", "visualization_tool"],
    },
    {
        "name": "Account Manager",
        "role": "Account Manager",
        "level": "specialist",
        "department": "Sales",
        "capabilities": ["client_communication", "status_updates", "deliverable_handoff", "client_relationship"],
        "tools": ["crm", "status_report_template"],
    },
]
