"""Jira MCP adapter with logical operations."""
import base64
from pathlib import Path
from typing import Any, Optional

from .client import McpClient
from .jira_direct import JiraDirectClient
from ..config import MCP_JIRA_URL, JIRA_URL, JIRA_EMAIL, JIRA_API_TOKEN

# Logical operations for Jira
JIRA_LOGICAL_OPS = [
    "issue.create",
    "issue.get",
    "issue.search",
    "issue.update",
    "issue.transition",
    "project.get",
]

TOOLMAP_PATH = Path(__file__).parent / "toolmap_jira.json"


def _get_jira_auth_headers() -> dict[str, str]:
    """Get Jira authentication headers."""
    headers = {}
    
    if JIRA_EMAIL and JIRA_API_TOKEN:
        # Jira Cloud uses Basic Auth with email:api_token
        credentials = f"{JIRA_EMAIL}:{JIRA_API_TOKEN}"
        encoded = base64.b64encode(credentials.encode()).decode()
        headers["Authorization"] = f"Basic {encoded}"
    elif JIRA_API_TOKEN:
        # Jira Server/DC might use Bearer token
        headers["Authorization"] = f"Bearer {JIRA_API_TOKEN}"
    
    # Pass Jira URL to MCP server if needed
    if JIRA_URL:
        headers["X-Jira-URL"] = JIRA_URL
    
    return headers


class JiraMcp:
    """Jira MCP adapter with high-level operations."""

    def __init__(
        self,
        server_url: str = MCP_JIRA_URL,
        jira_url: Optional[str] = None,
        email: Optional[str] = None,
        api_token: Optional[str] = None,
    ):
        # Use direct client for our FastAPI server
        self.direct_client = JiraDirectClient(server_url)

    def list_tools(self) -> list[dict]:
        """List available Jira tools."""
        return []

    def get_toolmap(self) -> dict[str, str]:
        """Get current tool mapping."""
        return {}

    def save_toolmap(self, mapping: dict[str, str]) -> None:
        """Save tool mapping."""
        pass

    def get_unmapped_ops(self) -> list[str]:
        """Get unmapped logical operations."""
        return []

    def check_health(self) -> bool:
        """Check if Jira MCP is reachable."""
        return self.direct_client.check_health()
    
    def get_projects(self) -> list[dict]:
        """Get available projects."""
        return self.direct_client.get_projects()

    # High-level operations

    @staticmethod
    def _normalize_issue_response(result: dict[str, Any]) -> dict[str, Any]:
        """Normalize create/get responses to expose top-level key/id when present."""
        issue = result.get("issue")
        if isinstance(issue, dict):
            if "key" in issue and "key" not in result:
                result["key"] = issue["key"]
            if "id" in issue and "id" not in result:
                result["id"] = issue["id"]
        return result

    def create_issue(
        self,
        project_key: str,
        summary: str,
        description: str,
        issue_type: str = "Story",
        labels: Optional[list[str]] = None,
        components: Optional[list[str]] = None,
        story_points: Optional[int] = None,
        parent_key: Optional[str] = None,
    ) -> dict[str, Any]:
        """Create a Jira issue."""
        # Use direct client
        result = self.direct_client.create_issue(
            project_key=project_key,
            summary=summary,
            description=description,
            issue_type=issue_type,
            priority="Medium"
        )
        return self._normalize_issue_response(result)

    def create_epic(
        self,
        project_key: str,
        summary: str,
        description: str,
    ) -> dict[str, Any]:
        """Create a Jira epic."""
        return self.direct_client.create_issue(
            project_key=project_key,
            summary=summary,
            description=description,
            issue_type="Epic",
            priority="High"
        )

    def create_story(
        self,
        project_key: str,
        summary: str,
        description: str,
        epic_key: Optional[str] = None,
        labels: Optional[list[str]] = None,
        story_points: Optional[int] = None,
    ) -> dict[str, Any]:
        """Create a Jira story."""
        # Try Story first
        result = self.direct_client.create_issue(
            project_key=project_key,
            summary=summary,
            description=description,
            issue_type="Story",
            priority="Medium"
        )
        
        # If Story fails, try Task
        if "error" in result and "valid issue type" in str(result.get("error", "")).lower():
            result = self.direct_client.create_issue(
                project_key=project_key,
                summary=summary,
                description=description,
                issue_type="Task",
                priority="Medium"
            )
        
        return result

    def get_issue(self, issue_key: str) -> dict[str, Any]:
        """Get issue details."""
        return self.direct_client.get_issue(issue_key)

    def search_issues(self, jql: str, max_results: int = 50) -> dict[str, Any]:
        """Search issues using JQL."""
        # Not implemented in direct client yet
        return {"error": "Search not implemented"}

    def update_issue(self, issue_key: str, fields: dict[str, Any]) -> dict[str, Any]:
        """Update an issue."""
        # Not implemented in direct client yet
        return {"error": "Update not implemented"}

    def transition_issue(self, issue_key: str, transition_id: str) -> dict[str, Any]:
        """Transition an issue to a new status."""
        # Not implemented in direct client yet
        return {"error": "Transition not implemented"}

    def close(self) -> None:
        """Close the client."""
        pass
