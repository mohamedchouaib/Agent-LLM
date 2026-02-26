"""Agent orchestrator with guardrails and tool allowlists."""
import subprocess
from pathlib import Path
from typing import Any, Optional
from datetime import datetime
import yaml

from .config import DOCS_DIR, PROMPTS_DIR, ROOT_DIR, DEMO_APP_DIR
from .schemas import (
    PMOutput, ContractOutput, CodeChangeSet, ReviewOutput,
    AGENT_TOOL_ALLOWLIST
)
from .ollama_client import OllamaClient
from .state_store import StateStore
from .patch_apply import apply_changeset, validate_changeset, get_file_tree
from .mcp import GitHubMcp, JiraMcp


def load_prompt(name: str) -> str:
    """Load a prompt template."""
    prompt_file = PROMPTS_DIR / f"{name}.txt"
    if prompt_file.exists():
        return prompt_file.read_text()
    return ""


class AgentOrchestrator:
    """Orchestrates agent execution with guardrails."""

    def __init__(
        self,
        ollama: Optional[OllamaClient] = None,
        state: Optional[StateStore] = None,
        github: Optional[GitHubMcp] = None,
        jira: Optional[JiraMcp] = None,
        project_key: str = "DEMO",
        repo_owner: str = "",
        repo_name: str = "",
    ):
        self.ollama = ollama or OllamaClient()
        self.state = state or StateStore()
        self.github = github or GitHubMcp()
        self.jira = jira or JiraMcp()
        self.project_key = project_key
        self.repo_owner = repo_owner
        self.repo_name = repo_name
        self.messages: list[dict[str, str]] = []

    def _log(self, role: str, content: str) -> None:
        """Add message to log."""
        self.messages.append({
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat()
        })

    def _check_tool_allowed(self, agent: str, tool: str) -> bool:
        """Check if tool is in agent's allowlist."""
        allowlist = AGENT_TOOL_ALLOWLIST.get(agent, [])
        return tool in allowlist or not allowlist

    def _normalize_and_validate_openapi_yaml(self, raw_yaml: str) -> str:
        """Sanitize model output and validate basic OpenAPI structure."""
        content = (raw_yaml or "").strip()
        if not content:
            raise ValueError("Architect output missing openapi_yaml content.")

        # Models sometimes wrap YAML in markdown fences.
        if content.startswith("```"):
            lines = content.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            content = "\n".join(lines).strip()

        try:
            parsed = yaml.safe_load(content)
        except yaml.YAMLError as e:
            raise ValueError(f"Generated CONTRACT.yaml is not valid YAML: {e}") from e

        if not isinstance(parsed, dict):
            raise ValueError("Generated CONTRACT.yaml must parse to a YAML object.")

        missing_keys = [k for k in ("openapi", "info", "paths") if k not in parsed]
        if missing_keys:
            raise ValueError(
                f"Generated CONTRACT.yaml missing required OpenAPI keys: {', '.join(missing_keys)}"
            )

        return content

    def run_pm_agent(self, prd_content: str, user_notes: str = "") -> PMOutput:
        """Run PM agent to generate Jira tickets."""
        self._log("system", "Starting PM Agent...")
        
        system_prompt = load_prompt("pm_system")
        user_prompt = f"""Product Requirements:
{prd_content}

Additional Notes:
{user_notes if user_notes else 'None'}

Generate Jira epic and stories for this product."""

        try:
            output = self.ollama.generate_json(system_prompt, user_prompt, PMOutput)
            self._log("assistant", f"PM Agent generated epic: {output.epic.summary} with {len(output.stories)} stories")
            
            # Create Jira tickets if MCP is available
            if self.jira.check_health():
                self._log("system", "Creating Jira tickets...")
                if not self._check_tool_allowed("pm", "jira.issue.create"):
                    self._log("error", "Tool not allowed for PM agent: jira.issue.create")
                    self.state.record_agent_run("pm", False, error="Tool not allowed: jira.issue.create")
                    return output
                
                # Create epic
                effective_project_key = self.project_key
                epic_result = self.jira.create_epic(
                    project_key=effective_project_key,
                    summary=output.epic.summary,
                    description=output.epic.description
                )
                if "key" not in epic_result:
                    error_msg = str(epic_result.get("error", "Unknown Jira error"))
                    projects_hint = ""
                    if "valid project is required" in error_msg.lower():
                        projects = self.jira.get_projects()
                        keys = [p.get("key") for p in projects if p.get("key")]
                        if len(keys) == 1 and keys[0] != effective_project_key:
                            fallback_key = keys[0]
                            self._log(
                                "system",
                                f"Configured Jira project '{effective_project_key}' is invalid. "
                                f"Retrying with detected project '{fallback_key}'."
                            )
                            effective_project_key = fallback_key
                            self.project_key = fallback_key
                            epic_result = self.jira.create_epic(
                                project_key=effective_project_key,
                                summary=output.epic.summary,
                                description=output.epic.description
                            )
                            if "key" in epic_result:
                                self._log("system", f"Using Jira project key '{effective_project_key}' for this PM run.")
                            else:
                                error_msg = str(epic_result.get("error", "Unknown Jira error"))
                        if keys:
                            projects_hint = f" Available project keys: {', '.join(keys)}."
                    if "key" not in epic_result:
                        raise ValueError(
                            f"Failed to create Jira epic in project '{self.project_key}': {error_msg}.{projects_hint}"
                        )

                epic_key = epic_result["key"]
                self.state.set_jira_epic(epic_key)
                self._log("assistant", f"Created epic: {epic_key}")

                # Create stories
                story_errors: list[str] = []
                for story in output.stories:
                    desc = f"{story.description}\n\nAcceptance Criteria:\n"
                    desc += "\n".join(f"- {ac}" for ac in story.acceptance_criteria)

                    story_result = self.jira.create_story(
                        project_key=effective_project_key,
                        summary=story.summary,
                        description=desc,
                        epic_key=epic_key,
                        labels=story.labels,
                        story_points=story.estimate_points
                    )
                    if "key" in story_result:
                        self.state.add_jira_story(story_result["key"])
                        self._log("assistant", f"Created story: {story_result['key']}")
                    else:
                        story_errors.append(
                            f"{story.summary}: {story_result.get('error', 'Unknown Jira error')}"
                        )

                if story_errors:
                    preview = "; ".join(story_errors[:3])
                    raise ValueError(
                        f"Epic {epic_key} created, but {len(story_errors)} story creations failed. "
                        f"First errors: {preview}"
                    )
            else:
                self._log("system", "Jira MCP not available - tickets not created")
            
            self.state.record_agent_run("pm", True, f"Generated {len(output.stories)} stories")
            return output
            
        except Exception as e:
            self._log("error", f"PM Agent failed: {e}")
            self.state.record_agent_run("pm", False, error=str(e))
            raise

    def run_architect_agent(self, prd_content: str, stories_summary: str = "") -> ContractOutput:
        """Run Architect agent to generate API contract."""
        self._log("system", "Starting Architect Agent...")
        
        system_prompt = load_prompt("architect_system")
        user_prompt = f"""Product Requirements:
{prd_content}

Stories to implement:
{stories_summary if stories_summary else 'See PRD above'}

Design an OpenAPI contract for this product."""

        try:
            output = self.ollama.generate_json(system_prompt, user_prompt, ContractOutput)
            normalized_yaml = self._normalize_and_validate_openapi_yaml(output.openapi_yaml)
            output.openapi_yaml = normalized_yaml
            
            # Write CONTRACT.yaml
            contract_path = DOCS_DIR / "CONTRACT.yaml"
            contract_path.write_text(normalized_yaml)
            self.state.set_contract(str(contract_path))
            
            self._log("assistant", f"Generated API contract: {contract_path}")
            self.state.record_agent_run("architect", True, "Generated CONTRACT.yaml")
            self.state.add_decision("API contract defined in docs/CONTRACT.yaml")
            
            return output
            
        except Exception as e:
            self._log("error", f"Architect Agent failed: {e}")
            self.state.record_agent_run("architect", False, error=str(e))
            raise

    def run_backend_dev_agent(self, task_description: str = "") -> CodeChangeSet:
        """Run Backend Dev agent to implement Flask API."""
        self._log("system", "Starting Backend Dev Agent...")
        
        # Gate: require CONTRACT.yaml
        if not self.state.has_contract():
            raise ValueError("CONTRACT.yaml required. Run Architect agent first.")
        
        contract_path = Path(self.state.state.contract_path)  # type: ignore
        contract_content = contract_path.read_text()
        
        # Get existing backend files for context
        backend_dir = DEMO_APP_DIR / "backend"
        existing_files = ""
        if backend_dir.exists():
            for f in backend_dir.glob("*.py"):
                existing_files += f"\n--- {f.name} ---\n{f.read_text()}\n"
        
        system_prompt = load_prompt("dev_be_system")
        user_prompt = f"""API Contract (OpenAPI):
{contract_content}

Task:
{task_description if task_description else 'Implement the full API according to the contract'}

Existing backend files:
{existing_files if existing_files else 'None - create from scratch'}

File tree:
{get_file_tree(DEMO_APP_DIR, max_depth=2)}

Implement the Flask backend."""

        try:
            output = self.ollama.generate_json(system_prompt, user_prompt, CodeChangeSet)
            
            # Validate changeset
            errors = validate_changeset(output, ROOT_DIR)
            if errors:
                self._log("error", f"Changeset validation errors: {errors}")
            
            # Apply changes
            results = apply_changeset(output, ROOT_DIR)
            for r in results:
                self._log("assistant", r)
            
            # Run tests if specified
            if output.tests_to_run:
                self._log("system", "Running tests...")
                for test_cmd in output.tests_to_run:
                    try:
                        result = subprocess.run(
                            test_cmd.split(),
                            capture_output=True,
                            text=True,
                            timeout=60,
                            cwd=ROOT_DIR
                        )
                        if result.returncode == 0:
                            self._log("assistant", f"Tests passed: {test_cmd}")
                        else:
                            self._log("error", f"Tests failed: {result.stderr[:500]}")
                    except Exception as e:
                        self._log("error", f"Test error: {e}")
            
            # Git commit locally
            self._git_commit(output.branch_name, output.summary)

            # Attempt GitHub PR creation via MCP
            self._auto_create_pr_for_changeset(
                agent_name="dev_backend",
                branch=output.branch_name,
                summary=output.summary
            )
            
            self.state.record_agent_run("dev_backend", True, output.summary)
            return output
            
        except Exception as e:
            self._log("error", f"Backend Dev Agent failed: {e}")
            self.state.record_agent_run("dev_backend", False, error=str(e))
            raise

    def run_frontend_dev_agent(self, task_description: str = "") -> CodeChangeSet:
        """Run Frontend Dev agent to implement Streamlit UI."""
        self._log("system", "Starting Frontend Dev Agent...")
        
        # Gate: require CONTRACT.yaml
        if not self.state.has_contract():
            raise ValueError("CONTRACT.yaml required. Run Architect agent first.")
        
        contract_path = Path(self.state.state.contract_path)  # type: ignore
        contract_content = contract_path.read_text()
        
        # Get existing frontend files for context
        frontend_dir = DEMO_APP_DIR / "frontend"
        existing_files = ""
        if frontend_dir.exists():
            for f in frontend_dir.glob("*.py"):
                existing_files += f"\n--- {f.name} ---\n{f.read_text()}\n"
        
        system_prompt = load_prompt("dev_fe_system")
        user_prompt = f"""API Contract (OpenAPI):
{contract_content}

Task:
{task_description if task_description else 'Implement the Streamlit frontend according to the contract'}

Existing frontend files:
{existing_files if existing_files else 'None - create from scratch'}

File tree:
{get_file_tree(DEMO_APP_DIR, max_depth=2)}

Implement the Streamlit frontend."""

        try:
            output = self.ollama.generate_json(system_prompt, user_prompt, CodeChangeSet)
            
            # Validate and apply
            errors = validate_changeset(output, ROOT_DIR)
            if errors:
                self._log("error", f"Changeset validation errors: {errors}")
            
            results = apply_changeset(output, ROOT_DIR)
            for r in results:
                self._log("assistant", r)
            
            # Git commit locally
            self._git_commit(output.branch_name, output.summary)

            # Attempt GitHub PR creation via MCP
            self._auto_create_pr_for_changeset(
                agent_name="dev_frontend",
                branch=output.branch_name,
                summary=output.summary
            )
            
            self.state.record_agent_run("dev_frontend", True, output.summary)
            return output
            
        except Exception as e:
            self._log("error", f"Frontend Dev Agent failed: {e}")
            self.state.record_agent_run("dev_frontend", False, error=str(e))
            raise

    def run_reviewer_agent(self, pr_number: Optional[int] = None) -> ReviewOutput:
        """Run Reviewer agent to review PR."""
        self._log("system", "Starting Reviewer Agent...")
        
        pr_num = pr_number or self.state.state.pr_number
        if not pr_num:
            self._log("system", "No PR number found - reviewing local git diff only")
            pr_num = 0  # Sentinel: local-only review
        
        # Get PR info from GitHub MCP
        pr_info = ""
        diff_content = ""
        files_changed = ""
        
        if self.github.check_health() and self.repo_owner and self.repo_name:
            if self._check_tool_allowed("reviewer", "github.pr.get"):
                pr_data = self.github.get_pr(self.repo_owner, self.repo_name, pr_num)
            else:
                pr_data = {"error": "Tool not allowed: github.pr.get"}
            if "error" not in pr_data:
                pr_info = f"Title: {pr_data.get('title', 'N/A')}\nBody: {pr_data.get('body', 'N/A')}"
            
            if self._check_tool_allowed("reviewer", "github.pr.diff"):
                diff_data = self.github.get_pr_diff(self.repo_owner, self.repo_name, pr_num)
            else:
                diff_data = {"error": "Tool not allowed: github.pr.diff"}
            if "error" not in diff_data:
                diff_content = str(diff_data)[:5000]  # Limit diff size
            
            if self._check_tool_allowed("reviewer", "github.pr.files"):
                files_data = self.github.get_pr_files(self.repo_owner, self.repo_name, pr_num)
            else:
                files_data = {"error": "Tool not allowed: github.pr.files"}
            if "error" not in files_data:
                files_changed = str(files_data)[:2000]
        else:
            self._log("system", "GitHub MCP not available - using local diff")
            # Fallback: use local git diff
            try:
                result = subprocess.run(
                    ["git", "diff", "main", "--"],
                    capture_output=True,
                    text=True,
                    cwd=ROOT_DIR
                )
                diff_content = result.stdout[:5000]
            except Exception:
                diff_content = "Unable to get diff"
        
        # Get contract for reference
        contract_content = ""
        if self.state.has_contract():
            contract_path = Path(self.state.state.contract_path)  # type: ignore
            contract_content = contract_path.read_text()
        
        system_prompt = load_prompt("reviewer_system")
        pr_label = f"PR #{pr_num}" if pr_num else "Local changes (no PR)"
        user_prompt = f"""{pr_label}
{pr_info}

Files Changed:
{files_changed}

Diff:
{diff_content}

API Contract (for reference):
{contract_content[:2000] if contract_content else 'Not available'}

Review this PR."""

        try:
            output = self.ollama.generate_json(system_prompt, user_prompt, ReviewOutput)
            
            self._log("assistant", f"Review verdict: {output.verdict}")
            self._log("assistant", f"Summary: {output.summary}")
            for item in output.items:
                self._log("assistant", f"[{item.severity}] {item.file or 'General'}: {item.message}")
            
            # Post review comment to GitHub
            if self.github.check_health() and self.repo_owner and self.repo_name:
                if not self._check_tool_allowed("reviewer", "github.pr.comment"):
                    self._log("error", "Tool not allowed for Reviewer agent: github.pr.comment")
                    self.state.set_review_verdict(output.verdict)
                    self.state.record_agent_run("reviewer", False, error="Tool not allowed: github.pr.comment")
                    return output
                comment_body = f"## Code Review\n\n**Verdict: {output.verdict}**\n\n{output.summary}\n\n"
                if output.items:
                    comment_body += "### Items\n\n"
                    for item in output.items:
                        loc = f"{item.file}:{item.line}" if item.file else "General"
                        comment_body += f"- **[{item.severity}]** {loc}: {item.message}\n"
                
                self.github.create_pr_comment(
                    self.repo_owner, self.repo_name, pr_num, comment_body
                )
                self._log("assistant", "Posted review comment to PR")
            
            self.state.set_review_verdict(output.verdict)
            self.state.record_agent_run("reviewer", True, output.verdict)
            return output
            
        except Exception as e:
            self._log("error", f"Reviewer Agent failed: {e}")
            self.state.record_agent_run("reviewer", False, error=str(e))
            raise

    def create_pr(
        self,
        title: str,
        body: str,
        branch: str,
        agent_name: Optional[str] = None,
    ) -> Optional[dict[str, Any]]:
        """Create a PR via GitHub MCP or provide instructions."""
        if agent_name and not self._check_tool_allowed(agent_name, "github.pr.create"):
            self._log("error", f"Tool not allowed for {agent_name} agent: github.pr.create")
            return None

        if self.github.check_health() and self.repo_owner and self.repo_name:
            result = self.github.create_pr(
                self.repo_owner, self.repo_name,
                title=title,
                body=body,
                head=branch,
                base="main"
            )
            if "number" in result:
                self.state.set_pr(result["number"], result.get("html_url"))
                self._log("assistant", f"Created PR #{result['number']}: {result.get('html_url', '')}")
                return result
            else:
                self._log("error", f"Failed to create PR: {result}")
        else:
            self._log("system", "GitHub MCP not available. Create PR manually:")
            self._log("system", f"  git push origin {branch}")
            self._log("system", f"  gh pr create --title '{title}' --body '{body}'")
        return None

    def _auto_create_pr_for_changeset(self, agent_name: str, branch: str, summary: str) -> None:
        """Create a PR via GitHub MCP for a dev agent changeset."""
        if not self.github.check_health():
            self._log("system", "GitHub MCP not available - skipping automatic PR creation")
            return
        if not self.repo_owner or not self.repo_name:
            self._log("system", "GitHub owner/repo not configured - skipping automatic PR creation")
            return

        title = summary.strip() if summary.strip() else f"{agent_name} automated changes"
        body = (
            f"Automated PR from `{agent_name}` agent.\n\n"
            f"Summary:\n{summary.strip() if summary.strip() else 'No summary provided.'}\n"
        )
        result = self.create_pr(title=title, body=body, branch=branch, agent_name=agent_name)
        if result and "number" in result:
            self._log("assistant", f"Automatic PR created: #{result['number']}")
        else:
            self._log(
                "system",
                f"Automatic PR creation failed for branch `{branch}`. Ensure the branch exists on remote."
            )

    def _git_commit(self, branch: str, message: str) -> None:
        """Create a local git commit."""
        try:
            # Check if we're in a git repo
            subprocess.run(["git", "status"], capture_output=True, check=True, cwd=ROOT_DIR)
            
            # Create/checkout branch
            subprocess.run(["git", "checkout", "-B", branch], capture_output=True, check=True, cwd=ROOT_DIR)
            
            # Add and commit
            subprocess.run(["git", "add", "-A"], capture_output=True, check=True, cwd=ROOT_DIR)
            commit_result = subprocess.run(
                ["git", "commit", "-m", message],
                capture_output=True,
                text=True,
                cwd=ROOT_DIR
            )
            if commit_result.returncode == 0:
                self._log("assistant", f"Committed to branch: {branch}")
            else:
                reason = (commit_result.stderr or commit_result.stdout or "").strip()
                self._log("system", f"No commit created on `{branch}`: {reason[:200]}")
        except subprocess.CalledProcessError:
            self._log("system", "Not a git repository or git error - skipping commit")
        except Exception as e:
            self._log("error", f"Git error: {e}")

    def get_messages(self) -> list[dict[str, str]]:
        """Get all logged messages."""
        return self.messages.copy()

    def clear_messages(self) -> None:
        """Clear message log."""
        self.messages.clear()
