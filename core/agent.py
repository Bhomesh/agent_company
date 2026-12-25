"""Base Agent class — every person in the company is an agent."""

from __future__ import annotations

import uuid
import time
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional
from enum import Enum


class AgentStatus(str, Enum):
    IDLE = "idle"
    BUSY = "busy"
    HEALTHY = "healthy"
    UNHEALTHY = "unhealthy"
    FAILED = "failed"
    RESTARTING = "restarting"
    RETIRED = "retired"


class AgentLevel(str, Enum):
    FOUNDER = "founder"          # Level 0 — you
    EXECUTIVE = "executive"      # Level 1
    DEPARTMENT_HEAD = "department_head"  # Level 2
    SQUAD_CAPTAIN = "squad_captain"      # Level 3
    SPECIALIST = "specialist"      # Level 4
    HEALING = "healing"            # Level 5


@dataclass
class Agent:
    """Base agent — the atomic unit of the company."""

    name: str
    role: str
    level: AgentLevel
    department: Optional[str] = None
    capabilities: List[str] = field(default_factory=list)
    tools: List[str] = field(default_factory=list)
    agent_id: str = field(default_factory=lambda: f"agt-{uuid.uuid4().hex[:8]}")
    status: AgentStatus = AgentStatus.IDLE
    consecutive_errors: int = 0
    last_heartbeat: float = field(default_factory=time.time)
    tasks_completed: int = 0
    tasks_failed: int = 0
    context: Dict[str, Any] = field(default_factory=dict)
    replica_of: Optional[str] = None  # id of the agent this replicates
    llm_enabled: bool = False  # whether this agent calls a real LLM
    llm_call_count: int = 0
    llm_tokens: int = 0
    # LLM client is injected by the Company; not part of dataclass serialization
    _llm_client: Any = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        if isinstance(self.level, str):
            self.level = AgentLevel(self.level)
        if isinstance(self.status, str):
            self.status = AgentStatus(self.status)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d.pop("_llm_client", None)
        d["level"] = self.level.value
        d["status"] = self.status.value
        return d

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Agent":
        d = dict(d)
        d["level"] = AgentLevel(d.get("level", "specialist"))
        d["status"] = AgentStatus(d.get("status", "idle"))
        return cls(**d)

    def heartbeat(self) -> None:
        self.last_heartbeat = time.time()
        self.status = AgentStatus.HEALTHY

    def is_healthy(self, timeout_seconds: int = 300, max_errors: Optional[int] = None) -> bool:
        if self.status in (AgentStatus.FAILED, AgentStatus.RETIRED):
            return False
        if (time.time() - self.last_heartbeat) > timeout_seconds:
            return False
        if max_errors is not None and self.consecutive_errors >= max_errors:
            return False
        return True

    def record_success(self) -> None:
        self.tasks_completed += 1
        self.consecutive_errors = 0
        self.status = AgentStatus.HEALTHY
        self.heartbeat()

    def record_failure(self) -> None:
        self.tasks_failed += 1
        self.consecutive_errors += 1
        self.status = AgentStatus.UNHEALTHY

    def mark_busy(self) -> None:
        self.status = AgentStatus.BUSY
        self.heartbeat()

    def mark_idle(self) -> None:
        self.status = AgentStatus.IDLE
        self.heartbeat()

    # ----- LLM capability -----
    def set_llm_client(self, llm_client: Any) -> None:
        """Inject the shared LLM client (called by Company at bootstrap)."""
        self._llm_client = llm_client
        self.llm_enabled = llm_client is not None

    def think(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        json_mode: bool = False,
    ) -> str:
        """Ask the LLM for a role-specific completion.

        Falls back to a simulated (empty) response if no LLM client is
        attached, so the agent system still runs without an API key.
        """
        if not self.llm_enabled or self._llm_client is None:
            return ""
        text = self._llm_client.chat(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=json_mode,
            role_label=self.role,
        )
        self.llm_call_count += 1
        return text

    def __repr__(self) -> str:
        return f"<Agent {self.agent_id} {self.role} [{self.level.value}] status={self.status.value}>"
