"""Replication Agent — Level 5 scaler.

Spawns replica agents when load is high or an agent fails, restores context
from shared memory (Memory Keeper), and enforces replica caps.
"""

from __future__ import annotations

from typing import Optional

from .agent import Agent, AgentLevel, AgentStatus


class Replicator:
    """Handles agent replication and role-based failover."""

    def __init__(self, company, max_replicas_per_role: int = 2):
        self.company = company
        self.max_replicas_per_role = max_replicas_per_role

    def handle_failure(self, failed_agent) -> None:
        """When an agent fails: try role-based failover, else spawn a replica."""
        role = failed_agent.role
        max_errors = self.company.get_config("self_healing", "max_consecutive_errors", default=3)
        # Count existing healthy agents with this role (excluding the failed one).
        # A substitute must be healthy AND not error-prone.
        healthy_same_role = [
            a for a in self.company.agents_by_role(role)
            if a.agent_id != failed_agent.agent_id
            and a.is_healthy(max_errors=max_errors)
        ]

        if healthy_same_role:
            # Role-based failover: a healthy peer takes over
            substitute = healthy_same_role[0]
            substitute.context["failed_over_from"] = failed_agent.agent_id
            substitute.context["failed_over_role"] = role
            self.company.memory.save_consensus(
                f"healing.failover.{failed_agent.agent_id}",
                {
                    "from": failed_agent.agent_id,
                    "to": substitute.agent_id,
                    "role": role,
                    "at": __import__("time").time(),
                },
            )
            failed_agent.status = AgentStatus.RETIRED
            return

        # No healthy peer: spawn a replica
        self.spawn_replica(failed_agent)

    def spawn_replica(self, template_agent) -> Optional[object]:
        """Clone an agent (same role/tools/capabilities) and restore context."""
        role = template_agent.role
        existing = self.company.agents_by_role(role)
        replica_count = sum(
            1 for a in existing if a.replica_of == template_agent.agent_id
        )
        if replica_count >= self.max_replicas_per_role:
            self.company.memory.save_consensus(
                f"replication.cap.reached.{role}",
                {"role": role, "max": self.max_replicas_per_role, "at": __import__("time").time()},
            )
            return None

        knowledge = self.company.memory.get_agent_knowledge(template_agent.agent_id)
        replica = Agent(
            name=f"{template_agent.name} (replica)",
            role=role,
            level=template_agent.level.value,
            department=template_agent.department,
            capabilities=list(template_agent.capabilities),
            tools=list(template_agent.tools),
            agent_id=f"agt-{__import__('uuid').uuid4().hex[:8]}",
            replica_of=template_agent.agent_id,
            context=dict(knowledge) if knowledge else {},
        )
        replica.status = AgentStatus.HEALTHY
        replica.heartbeat()

        # Register the replica directly (add_agent would rebuild a fresh agent
        # and drop replica_of / context), preserving the replica object.
        self.company.agents[replica.agent_id] = replica
        self.company.by_role.setdefault(role, []).append(replica.agent_id)
        self.company.by_level.setdefault(replica.level.value, []).append(replica.agent_id)
        if replica.department:
            self.company.departments.setdefault(replica.department, []).append(replica.agent_id)

        self.company.memory.save_consensus(
            f"replication.spawned.{replica.agent_id}",
            {
                "replica": replica.agent_id,
                "template": template_agent.agent_id,
                "role": role,
                "at": __import__("time").time(),
            },
        )
        return replica

    def retire_replica(self, replica_id: str) -> None:
        ag = self.company.get_agent(replica_id)
        if not ag or not ag.replica_of:
            return
        # Merge knowledge back to template before retiring
        template = self.company.get_agent(ag.replica_of)
        if template:
            self.company.memory.save_agent_knowledge(
                template.agent_id, dict(ag.context)
            )
        ag.status = AgentStatus.RETIRED
        self.company.memory.save_consensus(
            f"replication.retired.{replica_id}",
            {"replica": replica_id, "at": __import__("time").time()},
        )
