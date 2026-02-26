"""State management for project data."""
import json
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Any, Optional
from pydantic import BaseModel, Field

from .config import STATE_DIR, DOCS_DIR


class AgentRun(BaseModel):
    """Record of an agent run."""
    agent: str
    timestamp: str
    success: bool
    output_summary: Optional[str] = None
    error: Optional[str] = None


class ProjectState(BaseModel):
    """Persistent project state."""
    project_name: str = "default"
    jira_epic_key: Optional[str] = None
    jira_story_keys: list[str] = Field(default_factory=list)
    contract_path: Optional[str] = None
    contract_hash: Optional[str] = None
    pr_number: Optional[int] = None
    pr_url: Optional[str] = None
    last_review_verdict: Optional[str] = None
    agent_runs: list[AgentRun] = Field(default_factory=list)
    decisions: list[str] = Field(default_factory=list)


class StateStore:
    """Manages project state persistence."""

    def __init__(self, project_name: str = "default"):
        self.project_name = project_name
        self.state_file = STATE_DIR / "project.json"
        self._state: Optional[ProjectState] = None

    def load(self) -> ProjectState:
        """Load state from disk."""
        if self.state_file.exists():
            try:
                data = json.loads(self.state_file.read_text())
                self._state = ProjectState.model_validate(data)
            except Exception:
                self._state = ProjectState(project_name=self.project_name)
        else:
            self._state = ProjectState(project_name=self.project_name)
        return self._state

    def save(self) -> None:
        """Save state to disk."""
        if self._state:
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            self.state_file.write_text(self._state.model_dump_json(indent=2))

    @property
    def state(self) -> ProjectState:
        """Get current state, loading if needed."""
        if self._state is None:
            self.load()
        return self._state  # type: ignore

    def record_agent_run(
        self,
        agent: str,
        success: bool,
        output_summary: Optional[str] = None,
        error: Optional[str] = None,
    ) -> None:
        """Record an agent run."""
        run = AgentRun(
            agent=agent,
            timestamp=datetime.now().isoformat(),
            success=success,
            output_summary=output_summary,
            error=error,
        )
        self.state.agent_runs.append(run)
        self.save()

    def set_jira_epic(self, key: str) -> None:
        """Set the Jira epic key."""
        self.state.jira_epic_key = key
        self.save()

    def add_jira_story(self, key: str) -> None:
        """Add a Jira story key."""
        if key not in self.state.jira_story_keys:
            self.state.jira_story_keys.append(key)
            self.save()

    def set_contract(self, path: str) -> None:
        """Set contract path and compute hash."""
        self.state.contract_path = path
        contract_file = Path(path)
        if contract_file.exists():
            content = contract_file.read_text()
            self.state.contract_hash = hashlib.sha256(content.encode()).hexdigest()[:16]
        self.save()

    def set_pr(self, number: int, url: Optional[str] = None) -> None:
        """Set PR info."""
        self.state.pr_number = number
        self.state.pr_url = url
        self.save()

    def set_review_verdict(self, verdict: str) -> None:
        """Set last review verdict."""
        self.state.last_review_verdict = verdict
        self.save()

    def add_decision(self, decision: str) -> None:
        """Add a decision to the log."""
        timestamp = datetime.now().isoformat()
        entry = f"[{timestamp}] {decision}"
        self.state.decisions.append(entry)
        self.save()
        # Also append to DECISIONS.md
        decisions_file = DOCS_DIR / "DECISIONS.md"
        if not decisions_file.exists():
            decisions_file.write_text("# Architecture Decision Records\n\n")
        with open(decisions_file, "a") as f:
            f.write(f"\n## {timestamp}\n\n{decision}\n")

    def has_contract(self) -> bool:
        """Check if contract exists and is valid."""
        if not self.state.contract_path:
            return False
        contract_file = Path(self.state.contract_path)
        return contract_file.exists()

    def reset(self) -> None:
        """Reset state for new project."""
        self._state = ProjectState(project_name=self.project_name)
        self.save()

    def to_dict(self) -> dict[str, Any]:
        """Export state as dict."""
        return self.state.model_dump()
