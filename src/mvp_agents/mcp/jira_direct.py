"""Direct Jira client bypassing MCP protocol."""
import httpx
from typing import Any, Optional

from ..config import MCP_JIRA_URL, MCP_TIMEOUT


class JiraDirectClient:
    """Direct HTTP client for our Jira FastAPI server."""

    def __init__(self, server_url: str = MCP_JIRA_URL):
        self.server_url = server_url.rstrip("/")
        self.client = httpx.Client(timeout=MCP_TIMEOUT)

    def check_health(self) -> bool:
        """Check if Jira server is reachable."""
        try:
            response = self.client.get(f"{self.server_url}/health")
            return response.status_code == 200
        except Exception:
            return False

    def get_projects(self) -> list[dict]:
        """Get all projects."""
        try:
            response = self.client.get(f"{self.server_url}/projects")
            response.raise_for_status()
            return response.json().get("projects", [])
        except Exception:
            return []

    def create_issue(
        self,
        project_key: str,
        summary: str,
        description: str,
        issue_type: str = "Task",
        priority: Optional[str] = "Medium",
    ) -> dict[str, Any]:
        """Create a Jira issue."""
        try:
            payload = {
                "project_key": project_key,
                "summary": summary,
                "description": description,
                "issue_type": issue_type,
                "priority": priority,
            }
            response = self.client.post(
                f"{self.server_url}/issue/create",
                json=payload
            )
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            return {"error": f"HTTP {e.response.status_code}: {e.response.text}"}
        except Exception as e:
            return {"error": str(e)}

    def get_issue(self, issue_key: str) -> dict[str, Any]:
        """Get issue details."""
        try:
            response = self.client.get(f"{self.server_url}/issue/{issue_key}")
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            return {"error": f"HTTP {e.response.status_code}: {e.response.text}"}
        except Exception as e:
            return {"error": str(e)}
