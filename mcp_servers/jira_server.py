"""Jira MCP Server - HTTP endpoint for Jira operations."""
import os
from typing import Optional, List
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from jira import JIRA, JIRAError
import uvicorn

app = FastAPI(title="Jira MCP Server")

# Jira client initialization
JIRA_URL = os.getenv("JIRA_URL", "")
JIRA_EMAIL = os.getenv("JIRA_USERNAME", os.getenv("JIRA_EMAIL", ""))
JIRA_API_TOKEN = os.getenv("JIRA_API_TOKEN", "")

jira_client = None
if JIRA_URL and JIRA_EMAIL and JIRA_API_TOKEN:
    try:
        jira_client = JIRA(
            server=JIRA_URL,
            basic_auth=(JIRA_EMAIL, JIRA_API_TOKEN)
        )
    except Exception as e:
        print(f"Failed to initialize Jira client: {e}")


class CreateIssueRequest(BaseModel):
    project_key: str
    summary: str
    description: str
    issue_type: str = "Task"
    priority: Optional[str] = "Medium"


class UpdateIssueRequest(BaseModel):
    issue_key: str
    summary: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None


class CommentRequest(BaseModel):
    issue_key: str
    comment: str


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "jira-mcp",
        "configured": jira_client is not None
    }


@app.get("/projects")
async def get_projects():
    """Get all accessible projects."""
    if not jira_client:
        raise HTTPException(status_code=401, detail="Jira not configured")
    
    try:
        projects = jira_client.projects()
        return {
            "projects": [
                {
                    "key": p.key,
                    "name": p.name,
                    "id": p.id,
                }
                for p in projects
            ]
        }
    except JIRAError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))


@app.get("/issue/{issue_key}")
async def get_issue(issue_key: str):
    """Get issue details."""
    if not jira_client:
        raise HTTPException(status_code=401, detail="Jira not configured")
    
    try:
        issue = jira_client.issue(issue_key)
        return {
            "key": issue.key,
            "summary": issue.fields.summary,
            "description": issue.fields.description,
            "status": issue.fields.status.name,
            "priority": issue.fields.priority.name if issue.fields.priority else None,
            "assignee": issue.fields.assignee.displayName if issue.fields.assignee else None,
            "reporter": issue.fields.reporter.displayName if issue.fields.reporter else None,
            "created": issue.fields.created,
            "updated": issue.fields.updated,
            "issue_type": issue.fields.issuetype.name,
        }
    except JIRAError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))


@app.post("/issue/create")
async def create_issue(request: CreateIssueRequest):
    """Create a new Jira issue."""
    if not jira_client:
        raise HTTPException(status_code=401, detail="Jira not configured")
    
    try:
        issue_dict = {
            'project': {'key': request.project_key},
            'summary': request.summary,
            'description': request.description,
            'issuetype': {'name': request.issue_type},
        }
        
        if request.priority:
            issue_dict['priority'] = {'name': request.priority}
        
        new_issue = jira_client.create_issue(fields=issue_dict)
        return {
            "status": "created",
            "key": new_issue.key,
            "id": new_issue.id,
            "url": f"{JIRA_URL}/browse/{new_issue.key}"
        }
    except JIRAError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))


@app.post("/issue/update")
async def update_issue(request: UpdateIssueRequest):
    """Update an existing Jira issue."""
    if not jira_client:
        raise HTTPException(status_code=401, detail="Jira not configured")
    
    try:
        issue = jira_client.issue(request.issue_key)
        
        update_fields = {}
        if request.summary:
            update_fields['summary'] = request.summary
        if request.description:
            update_fields['description'] = request.description
        
        if update_fields:
            issue.update(fields=update_fields)
        
        if request.status:
            transitions = jira_client.transitions(issue)
            for t in transitions:
                if t['name'].lower() == request.status.lower():
                    jira_client.transition_issue(issue, t['id'])
                    break
        
        return {"status": "updated", "key": request.issue_key}
    except JIRAError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))


@app.post("/issue/comment")
async def add_comment(request: CommentRequest):
    """Add a comment to an issue."""
    if not jira_client:
        raise HTTPException(status_code=401, detail="Jira not configured")
    
    try:
        comment = jira_client.add_comment(request.issue_key, request.comment)
        return {
            "status": "commented",
            "comment_id": comment.id,
            "issue_key": request.issue_key
        }
    except JIRAError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))


@app.get("/issue/{issue_key}/comments")
async def get_comments(issue_key: str):
    """Get all comments for an issue."""
    if not jira_client:
        raise HTTPException(status_code=401, detail="Jira not configured")
    
    try:
        issue = jira_client.issue(issue_key)
        comments = issue.fields.comment.comments
        
        return {
            "comments": [
                {
                    "id": c.id,
                    "author": c.author.displayName,
                    "body": c.body,
                    "created": c.created,
                    "updated": c.updated,
                }
                for c in comments
            ]
        }
    except JIRAError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port)
