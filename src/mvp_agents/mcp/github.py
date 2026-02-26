"""GitHub MCP adapter with logical operations."""
from pathlib import Path
from typing import Any, Optional

from .client import McpClient
from ..config import MCP_GITHUB_URL, GITHUB_TOKEN

# Logical operations for GitHub
GITHUB_LOGICAL_OPS = [
    "pr.get",
    "pr.diff",
    "pr.files",
    "pr.comment",
    "pr.create",
    "pr.review",
    "checks.get",
    "repo.get_default_branch",
    "repo.create_branch",
    "repo.create_or_update_file",
    "repo.get_content",
]

TOOLMAP_PATH = Path(__file__).parent / "toolmap_github.json"


def _get_github_auth_headers() -> dict[str, str]:
    """Get GitHub authentication headers."""
    headers = {}
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
        headers["X-GitHub-Token"] = GITHUB_TOKEN  # Some MCP servers use this
    return headers


class GitHubMcp:
    """GitHub MCP adapter with high-level operations."""

    def __init__(self, server_url: str = MCP_GITHUB_URL, token: Optional[str] = None):
        auth_headers = _get_github_auth_headers()
        if token:
            auth_headers["Authorization"] = f"Bearer {token}"
            auth_headers["X-GitHub-Token"] = token
        
        self.client = McpClient(
            "github",
            server_url,
            TOOLMAP_PATH,
            auth_headers=auth_headers,
        )

    def list_tools(self) -> list[dict]:
        """List available GitHub tools."""
        return self.client.list_tools()

    def get_toolmap(self) -> dict[str, str]:
        """Get current tool mapping."""
        return self.client.get_toolmap()

    def save_toolmap(self, mapping: dict[str, str]) -> None:
        """Save tool mapping."""
        self.client.save_toolmap(mapping)

    def get_unmapped_ops(self) -> list[str]:
        """Get unmapped logical operations."""
        return self.client.get_unmapped_ops(GITHUB_LOGICAL_OPS)

    def check_health(self) -> bool:
        """Check if GitHub MCP is reachable."""
        return self.client.check_health()

    # High-level operations

    def get_pr(self, owner: str, repo: str, pr_number: int) -> dict[str, Any]:
        """Get PR details."""
        return self.client.call_logical("pr.get", {
            "method": "get",
            "owner": owner,
            "repo": repo,
            "pullNumber": pr_number
        })

    def get_pr_diff(self, owner: str, repo: str, pr_number: int) -> dict[str, Any]:
        """Get PR diff."""
        return self.client.call_logical("pr.diff", {
            "method": "get_diff",
            "owner": owner,
            "repo": repo,
            "pullNumber": pr_number
        })

    def get_pr_files(self, owner: str, repo: str, pr_number: int) -> dict[str, Any]:
        """Get PR changed files."""
        return self.client.call_logical("pr.files", {
            "method": "get_files",
            "owner": owner,
            "repo": repo,
            "pullNumber": pr_number
        })

    def create_pr_comment(
        self,
        owner: str,
        repo: str,
        pr_number: int,
        body: str
    ) -> dict[str, Any]:
        """Create a comment on a PR."""
        return self.client.call_logical("pr.comment", {
            "owner": owner,
            "repo": repo,
            "issue_number": pr_number,
            "body": body
        })

    def create_pr(
        self,
        owner: str,
        repo: str,
        title: str,
        body: str,
        head: str,
        base: str = "main"
    ) -> dict[str, Any]:
        """Create a new PR."""
        return self.client.call_logical("pr.create", {
            "owner": owner,
            "repo": repo,
            "title": title,
            "body": body,
            "head": head,
            "base": base
        })

    def create_pr_review(
        self,
        owner: str,
        repo: str,
        pr_number: int,
        body: str,
        event: str = "COMMENT"  # APPROVE, REQUEST_CHANGES, COMMENT
    ) -> dict[str, Any]:
        """Create a PR review."""
        return self.client.call_logical("pr.review", {
            "method": "create",
            "owner": owner,
            "repo": repo,
            "pullNumber": pr_number,
            "body": body,
            "event": event
        })

    def get_checks(self, owner: str, repo: str, ref: str) -> dict[str, Any]:
        """Get check runs for a ref."""
        return self.client.call_logical("checks.get", {
            "owner": owner,
            "repo": repo,
            "ref": ref
        })

    def get_default_branch(self, owner: str, repo: str) -> dict[str, Any]:
        """Get repository default branch."""
        result = self.client.call_logical("repo.get_default_branch", {
            "owner": owner,
            "repo": repo
        })
        if isinstance(result, list):
            branches = result
        elif isinstance(result, dict) and isinstance(result.get("branches"), list):
            branches = result["branches"]
        else:
            branches = []
        names = []
        for b in branches:
            if isinstance(b, dict) and "name" in b:
                names.append(str(b["name"]))
            elif isinstance(b, str):
                names.append(b)
        if "main" in names:
            return {"name": "main"}
        if "master" in names:
            return {"name": "master"}
        if names:
            return {"name": names[0]}
        return result if isinstance(result, dict) else {"error": "No branches found", "success": False}

    def create_branch(
        self,
        owner: str,
        repo: str,
        branch: str,
        sha: Optional[str] = None,
        from_branch: Optional[str] = None,
    ) -> dict[str, Any]:
        """Create a new branch."""
        args: dict[str, Any] = {
            "owner": owner,
            "repo": repo,
            "branch": branch,
        }
        if from_branch:
            args["from_branch"] = from_branch
        elif sha:
            # Keep backward compatibility: old callers can pass sha,
            # while this MCP tool expects source branch name.
            args["from_branch"] = "main"
        return self.client.call_logical("repo.create_branch", args)

    def create_or_update_file(
        self,
        owner: str,
        repo: str,
        path: str,
        content: str,
        message: str,
        branch: str,
        sha: Optional[str] = None
    ) -> dict[str, Any]:
        """Create or update a file in the repo."""
        args = {
            "owner": owner,
            "repo": repo,
            "path": path,
            "content": content,
            "message": message,
            "branch": branch
        }
        if sha:
            args["sha"] = sha
        return self.client.call_logical("repo.create_or_update_file", args)

    def close(self) -> None:
        """Close the client."""
        self.client.close()
