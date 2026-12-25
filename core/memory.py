"""Shared Conscious Memory — the company's long-term memory.

Keeps project artifacts, agent knowledge base, consensus decisions,
and cross-cycle handoffs so replicas can restore context.
"""

from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from pathlib import Path


@dataclass
class MemoryEntry:
    entry_id: str
    kind: str  # project, agent_knowledge, consensus, decision, artifact
    content: Dict[str, Any]
    created_at: float
    updated_at: float
    tags: List[str] = field(default_factory=list)


class MemoryKeeper:
    """File-backed shared memory. All agents read/write through this."""

    def __init__(self, memory_dir: str = "memory"):
        self.dir = Path(memory_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.projects_file = self.dir / "projects.json"
        self.knowledge_file = self.dir / "agent_knowledge.json"
        self.consensus_file = self.dir / "consensus.json"
        self.decisions_file = self.dir / "decisions.json"
        self._ensure_file(self.projects_file, {})
        self._ensure_file(self.knowledge_file, {})
        self._ensure_file(self.consensus_file, {})
        self._ensure_file(self.decisions_file, {})

    def _ensure_file(self, path: Path, default: Any) -> None:
        if not path.exists():
            path.write_text(json.dumps(default, indent=2), encoding="utf-8")

    def _read(self, path: Path) -> Any:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return {} if path.suffix == ".json" else []

    def _write(self, path: Path, data: Any) -> None:
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    # ----- Projects -----
    def list_projects(self) -> Dict[str, Any]:
        return self._read(self.projects_file)

    def save_project(self, project_id: str, data: Dict[str, Any]) -> None:
        projects = self.list_projects()
        data["updated_at"] = time.time()
        if "created_at" not in data:
            data["created_at"] = time.time()
        projects[project_id] = data
        self._write(self.projects_file, projects)

    def get_project(self, project_id: str) -> Optional[Dict[str, Any]]:
        return self.list_projects().get(project_id)

    # ----- Agent Knowledge (for replica context restore) -----
    def save_agent_knowledge(self, agent_id: str, knowledge: Dict[str, Any]) -> None:
        kb = self._read(self.knowledge_file)
        kb[agent_id] = {
            "updated_at": time.time(),
            **knowledge,
        }
        self._write(self.knowledge_file, kb)

    def get_agent_knowledge(self, agent_id: str) -> Dict[str, Any]:
        return self._read(self.knowledge_file).get(agent_id, {})

    # ----- Consensus (shared handoff across cycles) -----
    def save_consensus(self, key: str, value: Any) -> None:
        cons = self._read(self.consensus_file)
        cons[key] = {"value": value, "updated_at": time.time()}
        self._write(self.consensus_file, cons)

    def get_consensus(self, key: str, default: Any = None) -> Any:
        return self._read(self.consensus_file).get(key, {}).get("value", default)

    # ----- Decisions (Go/No-Go, approvals) -----
    def save_decision(self, decision_id: str, data: Dict[str, Any]) -> None:
        dec = self._read(self.decisions_file)
        data["updated_at"] = time.time()
        dec[decision_id] = data
        self._write(self.decisions_file, dec)

    def get_decision(self, decision_id: str) -> Optional[Dict[str, Any]]:
        return self._read(self.decisions_file).get(decision_id)

    def list_decisions(self) -> Dict[str, Any]:
        return self._read(self.decisions_file)

    # ----- Artifacts -----
    def save_artifact(self, project_id: str, artifact_name: str, content: Any) -> None:
        proj_dir = self.dir / "artifacts" / project_id
        proj_dir.mkdir(parents=True, exist_ok=True)
        (proj_dir / f"{artifact_name}.json").write_text(
            json.dumps(content, indent=2), encoding="utf-8"
        )

    def get_artifact(self, project_id: str, artifact_name: str) -> Optional[Any]:
        p = self.dir / "artifacts" / project_id / f"{artifact_name}.json"
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
        return None
