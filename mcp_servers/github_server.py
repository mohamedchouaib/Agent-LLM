"""GitHub MCP Server - HTTP endpoint for GitHub operations."""
import os
from typing import Optional
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from github import Github, GithubException
import uvicorn

app = FastAPI(title="GitHub MCP Server")

# GitHub client initialization
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
github_client = Github(GITHUB_TOKEN) if GITHUB_TOKEN else None


class FileContent(BaseModel):
    owner: str
    repo: str
    path: str
    branch: Optional[str] = "main"


class CreateFileRequest(BaseModel):
    owner: str
    repo: str
    path: str
    content: str
    message: str
    branch: Optional[str] = "main"


class PRRequest(BaseModel):
    owner: str
    repo: str
    pr_number: int


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy", "service": "github-mcp"}


@app.get("/repo/{owner}/{repo}")
async def get_repo(owner: str, repo: str):
    """Get repository information."""
    if not github_client:
        raise HTTPException(status_code=401, detail="GitHub token not configured")
    
    try:
        repository = github_client.get_repo(f"{owner}/{repo}")
        return {
            "name": repository.name,
            "full_name": repository.full_name,
            "description": repository.description,
            "default_branch": repository.default_branch,
            "private": repository.private,
            "stars": repository.stargazers_count,
            "forks": repository.forks_count,
        }
    except GithubException as e:
        raise HTTPException(status_code=e.status, detail=str(e))


@app.post("/repo/content")
async def get_file_content(request: FileContent):
    """Get file content from repository."""
    if not github_client:
        raise HTTPException(status_code=401, detail="GitHub token not configured")
    
    try:
        repository = github_client.get_repo(f"{request.owner}/{request.repo}")
        content = repository.get_contents(request.path, ref=request.branch)
        
        if isinstance(content, list):
            return {"type": "directory", "files": [f.path for f in content]}
        
        return {
            "type": "file",
            "path": content.path,
            "content": content.decoded_content.decode("utf-8"),
            "sha": content.sha,
        }
    except GithubException as e:
        raise HTTPException(status_code=e.status, detail=str(e))


@app.post("/repo/create-file")
async def create_or_update_file(request: CreateFileRequest):
    """Create or update a file in repository."""
    if not github_client:
        raise HTTPException(status_code=401, detail="GitHub token not configured")
    
    try:
        repository = github_client.get_repo(f"{request.owner}/{request.repo}")
        
        # Check if file exists
        try:
            existing = repository.get_contents(request.path, ref=request.branch)
            # Update existing file
            result = repository.update_file(
                request.path,
                request.message,
                request.content,
                existing.sha,
                branch=request.branch
            )
            return {"status": "updated", "commit": result["commit"].sha}
        except GithubException:
            # Create new file
            result = repository.create_file(
                request.path,
                request.message,
                request.content,
                branch=request.branch
            )
            return {"status": "created", "commit": result["commit"].sha}
    except GithubException as e:
        raise HTTPException(status_code=e.status, detail=str(e))


@app.post("/pr/info")
async def get_pr_info(request: PRRequest):
    """Get pull request information."""
    if not github_client:
        raise HTTPException(status_code=401, detail="GitHub token not configured")
    
    try:
        repository = github_client.get_repo(f"{request.owner}/{request.repo}")
        pr = repository.get_pull(request.pr_number)
        
        return {
            "number": pr.number,
            "title": pr.title,
            "body": pr.body,
            "state": pr.state,
            "user": pr.user.login,
            "created_at": pr.created_at.isoformat(),
            "updated_at": pr.updated_at.isoformat(),
            "head": pr.head.ref,
            "base": pr.base.ref,
            "mergeable": pr.mergeable,
        }
    except GithubException as e:
        raise HTTPException(status_code=e.status, detail=str(e))


@app.post("/pr/files")
async def get_pr_files(request: PRRequest):
    """Get files changed in a pull request."""
    if not github_client:
        raise HTTPException(status_code=401, detail="GitHub token not configured")
    
    try:
        repository = github_client.get_repo(f"{request.owner}/{request.repo}")
        pr = repository.get_pull(request.pr_number)
        files = pr.get_files()
        
        return {
            "files": [
                {
                    "filename": f.filename,
                    "status": f.status,
                    "additions": f.additions,
                    "deletions": f.deletions,
                    "changes": f.changes,
                    "patch": f.patch if hasattr(f, 'patch') else None,
                }
                for f in files
            ]
        }
    except GithubException as e:
        raise HTTPException(status_code=e.status, detail=str(e))


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port)
