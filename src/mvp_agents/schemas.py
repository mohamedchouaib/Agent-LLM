"""Pydantic schemas for strict agent outputs."""
from typing import Literal, Optional
from pydantic import BaseModel, Field


class JiraStory(BaseModel):
    """A single Jira story."""
    summary: str = Field(..., description="Story title")
    description: str = Field(..., description="Story description")
    acceptance_criteria: list[str] = Field(default_factory=list)
    labels: list[str] = Field(default_factory=list)
    component: Optional[str] = None
    estimate_points: Optional[int] = None


class JiraEpic(BaseModel):
    """Jira epic definition."""
    summary: str = Field(..., description="Epic title")
    description: str = Field(..., description="Epic description")


class PMOutput(BaseModel):
    """PM Agent output schema."""
    epic: JiraEpic
    stories: list[JiraStory] = Field(..., min_length=1)


class ContractOutput(BaseModel):
    """Architect Agent output schema."""
    openapi_yaml: str = Field(..., description="Full OpenAPI 3.0 YAML text")


class FileOperation(BaseModel):
    """A single file operation."""
    op: Literal["write_file", "patch_unified_diff", "delete_file"]
    path: str
    content: Optional[str] = None  # For write_file
    diff: Optional[str] = None  # For patch_unified_diff


class CodeChangeSet(BaseModel):
    """Dev Agent output schema - deterministic file operations."""
    branch_name: str
    operations: list[FileOperation]
    tests_to_run: list[str] = Field(default_factory=list)
    summary: str


class ReviewItem(BaseModel):
    """A single review item."""
    severity: Literal["BLOCKING", "NON_BLOCKING"]
    file: Optional[str] = None
    line: Optional[int] = None
    message: str


class ReviewOutput(BaseModel):
    """Reviewer Agent output schema."""
    summary: str
    verdict: Literal["APPROVE", "REQUEST_CHANGES", "COMMENT"]
    items: list[ReviewItem] = Field(default_factory=list)


# Tool allowlists per agent
AGENT_TOOL_ALLOWLIST = {
    "pm": ["jira.issue.create", "jira.issue.get", "jira.issue.search"],
    "architect": [],  # No external tools, just generates CONTRACT
    "dev_backend": ["github.pr.create", "github.repo.create_branch", "github.repo.create_or_update_file"],
    "dev_frontend": ["github.pr.create", "github.repo.create_branch", "github.repo.create_or_update_file"],
    "reviewer": ["github.pr.get", "github.pr.diff", "github.pr.files", "github.pr.comment", "github.checks.get"],
}
