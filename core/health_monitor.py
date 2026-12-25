"""Health Monitor — Level 5 watchdog. Pings agents, detects failures, triggers healing."""

from __future__ import annotations

import threading
import time
from typing import Optional

from .agent import AgentStatus


class HealthMonitor:
    """Always-on watchdog that keeps the company healthy."""

    def __init__(self, company, interval_seconds: int = 30, timeout_seconds: int = 300):
        self.company = company
        self.interval = interval_seconds
        self.timeout = timeout_seconds
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="health-monitor")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)

    def _loop(self) -> None:
        while not self._stop.is_set():
            self._check_all()
            self._stop.wait(self.interval)

    def _check_all(self) -> None:
        max_errors = self.company.get_config("self_healing", "max_consecutive_errors", default=3)
        for ag in list(self.company.agents.values()):
            unhealthy = (
                not ag.is_healthy(timeout_seconds=self.timeout)
                or ag.consecutive_errors >= max_errors
            )
            if unhealthy:
                self._handle_unhealthy(ag)

    def _handle_unhealthy(self, ag) -> None:
        ag.record_failure()
        # Trigger self-healing via the company's healing agent
        healing = self.company.agents_by_role("Self-Healing Agent")
        if healing:
            healer = healing[0]
            healer.mark_busy()
            # Restart / failover
            self.company.replicator.handle_failure(ag)
            healer.mark_idle()
        else:
            # No healer: just log via memory
            self.company.memory.save_consensus(
                f"alert.unhealthy.{ag.agent_id}",
                {"agent": ag.role, "error_count": ag.consecutive_errors, "at": time.time()},
            )

    def ping_agent(self, agent_id: str) -> bool:
        ag = self.company.get_agent(agent_id)
        if not ag:
            return False
        ag.heartbeat()
        return True

    def report_health(self) -> dict:
        total = len(self.company.agents)
        healthy = sum(1 for a in self.company.agents.values() if a.is_healthy())
        unhealthy = [
            {"id": a.agent_id, "role": a.role, "errors": a.consecutive_errors}
            for a in self.company.agents.values()
            if not a.is_healthy()
        ]
        return {
            "total": total,
            "healthy": healthy,
            "unhealthy": unhealthy,
            "at": time.time(),
        }
