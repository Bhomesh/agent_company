"""Tests for the core Agent dataclass.

Covers: construction/defaults, status transitions, heartbeat,
record_success/failure, mark_busy/idle, and the think() fallback used
when no LLM client is attached (simulated mode).
"""

from __future__ import annotations

from core.agent import Agent, AgentLevel, AgentStatus


class _FakeLLMClient:
    """Stand-in LLM client for testing think() with an attached client."""

    def chat(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature=None,
        max_tokens=None,
        json_mode: bool = False,
        role_label: str = "agent",
    ) -> str:
        return "fake-llm-response"


# --------------------------------------------------------------------------- #
# Dataclass construction / defaults
# --------------------------------------------------------------------------- #
def test_agent_defaults():
    ag = Agent(name="Ada", role="Developer", level=AgentLevel.SPECIALIST)
    assert ag.name == "Ada"
    assert ag.role == "Developer"
    assert ag.level == AgentLevel.SPECIALIST
    assert ag.department is None
    assert ag.status == AgentStatus.IDLE
    assert ag.consecutive_errors == 0
    assert ag.tasks_completed == 0
    assert ag.tasks_failed == 0
    assert ag.agent_id.startswith("agt-")
    assert len(ag.agent_id) == len("agt-") + 8
    assert ag.llm_enabled is False
    assert ag._llm_client is None


def test_agent_level_and_status_accept_strings():
    ag = Agent(name="Bob", role="Lead", level="executive", status="busy", department="Exec")
    assert ag.level == AgentLevel.EXECUTIVE
    assert ag.status == AgentStatus.BUSY
    assert ag.department == "Exec"


def test_agent_unique_ids():
    a1 = Agent(name="A", role="R", level=AgentLevel.SPECIALIST)
    a2 = Agent(name="B", role="R", level=AgentLevel.SPECIALIST)
    assert a1.agent_id != a2.agent_id


# --------------------------------------------------------------------------- #
# Serialization round trip
# --------------------------------------------------------------------------- #
def test_to_dict_roundtrip():
    ag = Agent(
        name="Ada",
        role="Developer",
        level=AgentLevel.SPECIALIST,
        department="Engineering",
        capabilities=["python", "testing"],
    )
    d = ag.to_dict()
    # LLM client is excluded from serialization
    assert "_llm_client" not in d
    assert d["level"] == "specialist"
    assert d["status"] == "idle"
    assert d["capabilities"] == ["python", "testing"]

    ag2 = Agent.from_dict(d)
    assert ag2.name == ag.name
    assert ag2.role == ag.role
    assert ag2.level == ag.level
    assert ag2.status == ag.status
    assert ag2.department == ag.department


# --------------------------------------------------------------------------- #
# Heartbeat
# --------------------------------------------------------------------------- #
def test_heartbeat_marks_healthy():
    ag = Agent(name="Ada", role="Developer", level=AgentLevel.SPECIALIST)
    ag.status = AgentStatus.FAILED
    ag.heartbeat()
    assert ag.status == AgentStatus.HEALTHY


# --------------------------------------------------------------------------- #
# record_success / record_failure
# --------------------------------------------------------------------------- #
def test_record_success():
    ag = Agent(name="Ada", role="Developer", level=AgentLevel.SPECIALIST)
    ag.consecutive_errors = 5
    ag.status = AgentStatus.UNHEALTHY
    ag.record_success()
    assert ag.tasks_completed == 1
    assert ag.consecutive_errors == 0
    assert ag.status == AgentStatus.HEALTHY


def test_record_failure():
    ag = Agent(name="Ada", role="Developer", level=AgentLevel.SPECIALIST)
    ag.record_failure()
    assert ag.tasks_failed == 1
    assert ag.consecutive_errors == 1
    assert ag.status == AgentStatus.UNHEALTHY


# --------------------------------------------------------------------------- #
# mark_busy / mark_idle
# --------------------------------------------------------------------------- #
def test_mark_busy_idle():
    ag = Agent(name="Ada", role="Developer", level=AgentLevel.SPECIALIST)
    before = ag.last_heartbeat
    ag.mark_busy()
    # mark_busy() sets BUSY then calls heartbeat(), which resets status to HEALTHY
    assert ag.status == AgentStatus.HEALTHY
    assert ag.last_heartbeat >= before
    ag.mark_idle()
    # mark_idle() sets IDLE then calls heartbeat(), which resets status to HEALTHY
    assert ag.status == AgentStatus.HEALTHY


# --------------------------------------------------------------------------- #
# is_healthy
# --------------------------------------------------------------------------- #
def test_is_healthy_defaults_true():
    ag = Agent(name="Ada", role="Developer", level=AgentLevel.SPECIALIST)
    assert ag.is_healthy() is True


def test_is_healthy_failed_or_retired():
    ag = Agent(name="Ada", role="Developer", level=AgentLevel.SPECIALIST)
    for bad in (AgentStatus.FAILED, AgentStatus.RETIRED):
        ag.status = bad
        assert ag.is_healthy() is False


def test_is_healthy_stale_heartbeat():
    ag = Agent(name="Ada", role="Developer", level=AgentLevel.SPECIALIST)
    ag.last_heartbeat = 0  # long ago
    assert ag.is_healthy(timeout_seconds=300) is False


def test_is_healthy_max_errors():
    ag = Agent(name="Ada", role="Developer", level=AgentLevel.SPECIALIST)
    ag.consecutive_errors = 10
    assert ag.is_healthy(max_errors=5) is False


# --------------------------------------------------------------------------- #
# think() fallback (no LLM / simulated mode)
# --------------------------------------------------------------------------- #
def test_think_returns_empty_without_llm_client():
    ag = Agent(name="Ada", role="Developer", level=AgentLevel.SPECIALIST)
    out = ag.think(system_prompt="sys", user_prompt="user")
    assert out == ""
    assert ag.llm_call_count == 0


def test_think_returns_empty_when_client_is_none():
    ag = Agent(name="Ada", role="Developer", level=AgentLevel.SPECIALIST)
    ag.set_llm_client(None)
    assert ag.llm_enabled is False
    out = ag.think(system_prompt="sys", user_prompt="user")
    assert out == ""


def test_think_uses_attached_client():
    ag = Agent(name="Ada", role="Developer", level=AgentLevel.SPECIALIST)
    ag.set_llm_client(_FakeLLMClient())
    assert ag.llm_enabled is True
    out = ag.think(system_prompt="sys", user_prompt="user", temperature=0.7, json_mode=True)
    assert out == "fake-llm-response"
    assert ag.llm_call_count == 1
