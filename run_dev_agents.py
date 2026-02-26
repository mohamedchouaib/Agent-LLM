#!/usr/bin/env python3
"""Script to run Backend and Frontend Dev agents automatically."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from mvp_agents.config import (
    GITHUB_OWNER, GITHUB_REPO, JIRA_PROJECT_KEY
)
from mvp_agents.ollama_client import OllamaClient
from mvp_agents.state_store import StateStore
from mvp_agents.orchestrator import AgentOrchestrator
from mvp_agents.mcp import GitHubMcp, JiraMcp

def main():
    """Run dev agents to generate code."""
    print("🚀 Initializing orchestrator...")
    
    state = StateStore()
    state.load()
    
    orchestrator = AgentOrchestrator(
        ollama=OllamaClient(),
        state=state,
        github=GitHubMcp(),
        jira=JiraMcp(),
        project_key=JIRA_PROJECT_KEY or "DEMO",
        repo_owner=GITHUB_OWNER or "",
        repo_name=GITHUB_REPO or "",
    )
    
    print(f"\n📋 Project state:")
    print(f"   Epic: {state.state.jira_epic_key}")
    print(f"   Stories: {len(state.state.jira_story_keys)}")
    print(f"   Contract: {state.state.contract_path}")
    
    # Run Backend Dev agent
    print("\n⚙️  Running Backend Dev Agent...")
    try:
        backend_result = orchestrator.run_backend_dev_agent(
            "Implement the Calculator API according to the OpenAPI contract"
        )
        print(f"✅ Backend Dev completed!")
        print(f"   Summary: {backend_result.summary}")
        print(f"   Files modified: {len(backend_result.operations)}")
        
        # Display messages
        for msg in orchestrator.get_messages():
            if msg["role"] == "assistant":
                print(f"   → {msg['content'][:100]}")
        
        orchestrator.clear_messages()
        
    except Exception as e:
        print(f"❌ Backend Dev failed: {e}")
        return 1
    
    # Run Frontend Dev agent
    print("\n🎨 Running Frontend Dev Agent...")
    try:
        frontend_result = orchestrator.run_frontend_dev_agent(
            "Implement the Streamlit UI to interact with the Calculator API"
        )
        print(f"✅ Frontend Dev completed!")
        print(f"   Summary: {frontend_result.summary}")
        print(f"   Files modified: {len(frontend_result.operations)}")
        
        # Display messages
        for msg in orchestrator.get_messages():
            if msg["role"] == "assistant":
                print(f"   → {msg['content'][:100]}")
        
    except Exception as e:
        print(f"❌ Frontend Dev failed: {e}")
        return 1
    
    print("\n✅ All dev agents completed successfully!")
    print("\n📂 Generated code is in:")
    print(f"   Backend:  demo_app/backend/")
    print(f"   Frontend: demo_app/frontend/")
    
    if state.state.pr_number:
        print(f"\n🔗 PR created: #{state.state.pr_number}")
        if state.state.pr_url:
            print(f"   {state.state.pr_url}")
    else:
        print("\n💡 To create a PR manually:")
        print(f"   Check branches: git branch -a")
        print(f"   Push branch: git push origin <branch-name>")
        print(f"   Then create PR on GitHub")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
