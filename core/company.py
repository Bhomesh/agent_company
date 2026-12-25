"""Company orchestrator — registers agents, departments, and runs the pipeline."""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any, Dict, List, Optional
from pathlib import Path

from .agent import Agent, AgentLevel, AgentStatus
from .memory import MemoryKeeper
from .health_monitor import HealthMonitor
from .replicator import Replicator
from .pipeline import ProjectPipeline
from .llm_client import LLMClient
from .llm_roles import LLMRoles

try:
    import yaml  # type: ignore
except Exception:  # pragma: no cover - yaml optional at import
    yaml = None


class AgentCompany:
    """The complete agent company. Every employee is an Agent."""

    def __init__(
        self,
        company_name: str = "Agent Company",
        base_dir: str = ".",
        config_path: Optional[str] = None,
        auto_start_healing: bool = True,
        use_llm: bool = True,
        llm_model: Optional[str] = None,
        llm_temperature: float = 0.3,
        llm_max_tokens: int = 1500,
    ):
        self.base_dir = Path(base_dir)
        self.config_path = Path(config_path) if config_path else self.base_dir / "config" / "company.yaml"
        self.config = self._load_config(self.config_path)
        self.name = self.config.get("company", {}).get("name", company_name)

        # LLM config (config/llm.yaml)
        self.llm_config = self._load_config(self.base_dir / "config" / "llm.yaml").get("llm", {}) or {}

        # Shared memory
        self.memory = MemoryKeeper(str(self.base_dir / "memory"))

        # Agent registry: agent_id -> Agent
        self.agents: Dict[str, Agent] = {}
        # Index by role for fast lookup & replication
        self.by_role: Dict[str, List[str]] = {}
        # Index by level
        self.by_level: Dict[str, List[str]] = {}
        # Departments: dept_name -> list of agent_ids
        self.departments: Dict[str, List[str]] = {}

        # LLM subsystem
        self.use_llm = use_llm
        self.llm: Optional[LLMClient] = None
        self.llm_roles = LLMRoles

        # Sub-systems
        self.health = HealthMonitor(self)
        self.replicator = Replicator(self)
        self.pipeline = ProjectPipeline(self)

        # Lifecycle
        self.running = False
        self.started_at: Optional[float] = None

        # Bootstrap default roster if empty
        self._bootstrap_roster()

        # Wire LLM client into all agents (only if API key available)
        if self.use_llm:
            self._init_llm(llm_model=llm_model, temperature=llm_temperature, max_tokens=llm_max_tokens)

        if auto_start_healing:
            self.health.start()

    # ----- config -----
    @staticmethod
    def _load_config(path: Path) -> Dict[str, Any]:
        if yaml is None:
            return {}
        if not path.exists():
            return {}
        try:
            return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        except Exception:
            return {}

    def get_config(self, *keys, default=None):
        cur = self.config
        for k in keys:
            if not isinstance(cur, dict) or k not in cur:
                return default
            cur = cur[k]
        return default

    # ----- LLM init -----
    def _init_llm(
        self,
        llm_model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> None:
        """Create the LLM client and inject it into every agent.

        Parameters override values from config/llm.yaml; unset values fall
        back to the YAML config, then to the LLMClient defaults.
        """
        enabled = bool(self.llm_config.get("enabled", self.use_llm))
        if not enabled:
            logger.info("[Company] LLM disabled by config — running in simulated mode.")
            self.use_llm = False
            return

        try:
            self.llm = LLMClient(
                model=llm_model or self.llm_config.get("model"),
                temperature=temperature if temperature is not None else self.llm_config.get("temperature", 0.3),
                max_tokens=max_tokens if max_tokens is not None else self.llm_config.get("max_tokens", 1500),
                timeout_seconds=int(self.llm_config.get("timeout_seconds", 90)),
                max_retries=int(self.llm_config.get("max_retries", 3)),
            )
            if not self.llm.api_key:
                logger.warning("[Company] NVIDIA_API_KEY not set — running in simulated mode.")
                self.llm = None
                self.use_llm = False
            else:
                for ag in self.agents.values():
                    ag.set_llm_client(self.llm)
                logger.info("[Company] LLM client attached to %d agents.", len(self.agents))
        except Exception as exc:  # pragma: no cover - network/env dependent
            logger.warning("[Company] LLM init failed (%s) — running in simulated mode.", exc)
            self.llm = None
            self.use_llm = False

    # ----- roster -----
    def _bootstrap_roster(self) -> None:
        """Create the default agent roster defined in the plan."""
        if self.agents:
            return  # already loaded

        from agents.executive import EXECUTIVE_AGENTS
        from agents.department import DEPARTMENT_HEADS
        from agents.squad import SQUAD_CAPTAINS
        from agents.specialist import SPECIALIST_AGENTS
        from agents.healing import HEALING_AGENTS

        all_defs = (
            EXECUTIVE_AGENTS + DEPARTMENT_HEADS + SQUAD_CAPTAINS
            + SPECIALIST_AGENTS + HEALING_AGENTS
        )
        for d in all_defs:
            self.add_agent(**d)

    def add_agent(
        self,
        name: str,
        role: str,
        level: str,
        department: Optional[str] = None,
        capabilities: Optional[List[str]] = None,
        tools: Optional[List[str]] = None,
        agent_id: Optional[str] = None,
    ) -> Agent:
        lvl = AgentLevel(level)
        ag = Agent(
            name=name,
            role=role,
            level=lvl,
            department=department,
            capabilities=capabilities or [],
            tools=tools or [],
            agent_id=agent_id or f"agt-{uuid.uuid4().hex[:8]}",
        )
        # Attach LLM client if already initialized
        if self.llm is not None:
            ag.set_llm_client(self.llm)
        self.agents[ag.agent_id] = ag
        self.by_role.setdefault(role, []).append(ag.agent_id)
        self.by_level.setdefault(lvl.value, []).append(ag.agent_id)
        if department:
            self.departments.setdefault(department, []).append(ag.agent_id)
        return ag

    def get_agent(self, agent_id: str) -> Optional[Agent]:
        return self.agents.get(agent_id)

    def agents_by_role(self, role: str) -> List[Agent]:
        return [self.agents[a_id] for a_id in self.by_role.get(role, [])]

    def agents_by_level(self, level: str) -> List[Agent]:
        return [self.agents[a_id] for a_id in self.by_level.get(level, [])]

    def agents_in_department(self, department: str) -> List[Agent]:
        return [self.agents[a_id] for a_id in self.departments.get(department, [])]

    def list_agents(self) -> List[Dict[str, Any]]:
        return [ag.to_dict() for ag in self.agents.values()]

    # ----- lifecycle -----
    def start(self) -> None:
        self.running = True
        self.started_at = time.time()
        self.memory.save_consensus("company.status", "running")
        self.memory.save_consensus("company.started_at", self.started_at)
        self.health.start()

    def stop(self) -> None:
        self.running = False
        self.health.stop()
        if self.llm is not None:
            self.llm.close()
        self.memory.save_consensus("company.status", "stopped")

    def status(self) -> Dict[str, Any]:
        healthy = sum(1 for a in self.agents.values() if a.is_healthy())
        st: Dict[str, Any] = {
            "name": self.name,
            "running": self.running,
            "total_agents": len(self.agents),
            "healthy_agents": healthy,
            "departments": list(self.departments.keys()),
            "started_at": self.started_at,
            "roles": {r: len(ids) for r, ids in self.by_role.items()},
            "use_llm": self.use_llm,
        }
        if self.llm is not None:
            st["llm_usage"] = self.llm.usage()
        return st

    def llm_usage(self) -> Dict[str, Any]:
        if self.llm is not None:
            return self.llm.usage()
        return {"calls": 0, "model": None, "note": "LLM disabled or not initialized"}


logger = logging.getLogger("agent_company.company")
