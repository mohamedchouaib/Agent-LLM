"""Main Streamlit application - ChatGPT-like multi-agent interface."""
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import streamlit as st
import json
from datetime import datetime

from mvp_agents.config import (
    DOCS_DIR, OLLAMA_MODEL, OLLAMA_URL,
    GITHUB_TOKEN, GITHUB_OWNER, GITHUB_REPO,
    JIRA_URL, JIRA_EMAIL, JIRA_API_TOKEN, JIRA_PROJECT_KEY,
)
from mvp_agents.ollama_client import OllamaClient
from mvp_agents.state_store import StateStore
from mvp_agents.orchestrator import AgentOrchestrator
from mvp_agents.mcp import GitHubMcp, JiraMcp

from components import (
    render_chat_message,
    render_sidebar_state,
    render_tool_mapping_editor,
    render_docs_viewer,
    render_state_viewer,
)

# Page config
st.set_page_config(
    page_title="MVP Agents",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Load custom CSS
css_path = Path(__file__).parent / "styles.css"
if css_path.exists():
    st.markdown(f"<style>{css_path.read_text()}</style>", unsafe_allow_html=True)


def init_session_state():
    """Initialize session state."""
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "state_store" not in st.session_state:
        st.session_state.state_store = StateStore()
        st.session_state.state_store.load()
    if "prd_content" not in st.session_state:
        # Load default PRD if exists
        prd_path = DOCS_DIR / "PRD.md"
        if prd_path.exists():
            st.session_state.prd_content = prd_path.read_text()
        else:
            st.session_state.prd_content = ""
    # Load from env vars or use defaults
    if "project_key" not in st.session_state:
        st.session_state.project_key = JIRA_PROJECT_KEY or "DEMO"
    if "repo_owner" not in st.session_state:
        st.session_state.repo_owner = GITHUB_OWNER or ""
    if "repo_name" not in st.session_state:
        st.session_state.repo_name = GITHUB_REPO or ""


def add_message(role: str, content: str):
    """Add a message to chat history."""
    st.session_state.messages.append({
        "role": role,
        "content": content,
        "timestamp": datetime.now().isoformat()
    })


def get_orchestrator() -> AgentOrchestrator:
    """Get configured orchestrator."""
    return AgentOrchestrator(
        ollama=OllamaClient(),
        state=st.session_state.state_store,
        project_key=st.session_state.project_key,
        repo_owner=st.session_state.repo_owner,
        repo_name=st.session_state.repo_name,
    )


def run_agent(agent_name: str, **kwargs):
    """Run an agent and update chat."""
    # Always reload state from disk before running (handles external edits)
    st.session_state.state_store.load()
    orchestrator = get_orchestrator()
    
    try:
        if agent_name == "pm":
            prev_epic = st.session_state.state_store.state.jira_epic_key
            prev_story_count = len(st.session_state.state_store.state.jira_story_keys)
            add_message("user", f"Run PM Agent with PRD:\n```\n{st.session_state.prd_content[:500]}...\n```")
            result = orchestrator.run_pm_agent(
                st.session_state.prd_content,
                kwargs.get("notes", "")
            )
            current_epic = st.session_state.state_store.state.jira_epic_key
            current_story_count = len(st.session_state.state_store.state.jira_story_keys)
            created_story_count = max(0, current_story_count - prev_story_count)

            ticket_status = "No Jira tickets were created."
            if current_epic and (current_epic != prev_epic or created_story_count > 0):
                ticket_status = (
                    f"Jira Epic: {current_epic}\n"
                    f"Jira Stories created: {created_story_count}"
                )
            add_message(
                "assistant",
                f"✅ PM Agent completed!\n\n"
                f"Generated Epic Draft: {result.epic.summary}\n\n"
                f"Generated Stories Draft: {len(result.stories)}\n\n"
                f"{ticket_status}"
            )
            # Reload state
            st.session_state.state_store.load()
            
        elif agent_name == "architect":
            add_message("user", "Run Architect Agent to generate API contract")
            stories = "\n".join(
                f"- {k}" for k in st.session_state.state_store.state.jira_story_keys
            ) or "See PRD"
            result = orchestrator.run_architect_agent(
                st.session_state.prd_content,
                stories
            )
            # Reload state to ensure contract_path is visible
            st.session_state.state_store.load()
            add_message("assistant", f"✅ Architect Agent completed!\n\nGenerated CONTRACT.yaml")
            
        elif agent_name == "dev_backend":
            add_message("user", "Run Backend Dev Agent")
            result = orchestrator.run_backend_dev_agent(kwargs.get("task", ""))
            pr_number = st.session_state.state_store.state.pr_number
            pr_url = st.session_state.state_store.state.pr_url
            pr_details = ""
            if pr_number:
                pr_details = f"\n\nPR: #{pr_number}"
                if pr_url:
                    pr_details += f"\n{pr_url}"
            add_message("assistant", f"✅ Backend Dev completed!\n\n{result.summary}\n\nFiles modified: {len(result.operations)}{pr_details}")
            
        elif agent_name == "dev_frontend":
            add_message("user", "Run Frontend Dev Agent")
            result = orchestrator.run_frontend_dev_agent(kwargs.get("task", ""))
            pr_number = st.session_state.state_store.state.pr_number
            pr_url = st.session_state.state_store.state.pr_url
            pr_details = ""
            if pr_number:
                pr_details = f"\n\nPR: #{pr_number}"
                if pr_url:
                    pr_details += f"\n{pr_url}"
            add_message("assistant", f"✅ Frontend Dev completed!\n\n{result.summary}\n\nFiles modified: {len(result.operations)}{pr_details}")
            
        elif agent_name == "reviewer":
            pr_num = kwargs.get("pr_number") or st.session_state.state_store.state.pr_number
            pr_label = f"PR #{pr_num}" if pr_num else "local changes"
            add_message("user", f"Run Reviewer Agent on {pr_label}")
            result = orchestrator.run_reviewer_agent(pr_num if pr_num else None)
            add_message("assistant", f"✅ Review completed!\n\nVerdict: {result.verdict}\n\n{result.summary}")
        
        # Add orchestrator messages to chat
        for msg in orchestrator.get_messages():
            if msg["role"] == "error":
                add_message("assistant", f"⚠️ {msg['content']}")
            elif msg["role"] == "system":
                add_message("assistant", f"ℹ️ {msg['content']}")
                
    except Exception as e:
        add_message("assistant", f"❌ Error: {str(e)}")


# Initialize
init_session_state()

# Sidebar
with st.sidebar:
    st.title("🤖 MVP Agents")
    
    # Project settings
    with st.expander("⚙️ Settings", expanded=False):
        st.session_state.project_key = st.text_input(
            "Jira Project Key",
            value=st.session_state.project_key
        )
        st.session_state.repo_owner = st.text_input(
            "GitHub Owner",
            value=st.session_state.repo_owner
        )
        st.session_state.repo_name = st.text_input(
            "GitHub Repo",
            value=st.session_state.repo_name
        )
        
        st.divider()
        st.caption(f"Ollama: {OLLAMA_URL}")
        st.caption(f"Model: {OLLAMA_MODEL}")
        
        # Credential status
        st.divider()
        st.caption("**Credentials Status:**")
        if GITHUB_TOKEN:
            st.caption(f"✅ GitHub Token: configured")
        else:
            st.caption(f"⚠️ GitHub Token: not set")
        
        if JIRA_API_TOKEN:
            st.caption(f"✅ Jira Token: configured")
            if JIRA_URL:
                st.caption(f"   Jira URL: {JIRA_URL}")
        else:
            st.caption(f"⚠️ Jira Token: not set")
        
        # Health checks
        st.divider()
        ollama = OllamaClient()
        github = GitHubMcp()
        jira = JiraMcp()
        
        col1, col2, col3 = st.columns(3)
        with col1:
            if ollama.check_health():
                st.success("Ollama ✓")
            else:
                st.error("Ollama ✗")
        with col2:
            if github.check_health():
                st.success("GitHub ✓")
            else:
                st.warning("GitHub ✗")
        with col3:
            if jira.check_health():
                st.success("Jira ✓")
            else:
                st.warning("Jira ✗")
    
    st.divider()
    
    # Agent buttons
    st.subheader("🚀 Run Agents")
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("📋 PM Agent", use_container_width=True):
            run_agent("pm")
            st.rerun()
    with col2:
        if st.button("🏗️ Architect", use_container_width=True):
            run_agent("architect")
            st.rerun()
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("⚙️ Backend Dev", use_container_width=True):
            run_agent("dev_backend")
            st.rerun()
    with col2:
        if st.button("🎨 Frontend Dev", use_container_width=True):
            run_agent("dev_frontend")
            st.rerun()
    
    pr_input = st.number_input(
        "PR number (0 = local review)",
        min_value=0,
        value=st.session_state.state_store.state.pr_number or 0,
        step=1,
    )
    if st.button("🔍 Reviewer", use_container_width=True):
        run_agent("reviewer", pr_number=int(pr_input) if pr_input else None)
        st.rerun()
    
    st.divider()
    
    # State display
    render_sidebar_state(st.session_state.state_store)
    
    # Reset button
    if st.button("🗑️ Reset Project", use_container_width=True):
        st.session_state.state_store.reset()
        st.session_state.messages = []
        st.rerun()


# Main area with tabs
tab_chat, tab_docs, tab_state, tab_tools = st.tabs(["💬 Chat", "📄 Docs", "📊 State", "🔧 Tools"])

with tab_chat:
    # PRD input
    with st.expander("📝 Product Requirements (PRD)", expanded=not st.session_state.prd_content):
        prd_input = st.text_area(
            "Enter your product spec/idea:",
            value=st.session_state.prd_content,
            height=200,
            placeholder="Describe your product idea here..."
        )
        if prd_input != st.session_state.prd_content:
            st.session_state.prd_content = prd_input
            # Save to file
            prd_path = DOCS_DIR / "PRD.md"
            prd_path.parent.mkdir(parents=True, exist_ok=True)
            prd_path.write_text(prd_input)
    
    # Chat messages
    st.subheader("Agent Chat")
    
    chat_container = st.container()
    with chat_container:
        if not st.session_state.messages:
            st.info("👋 Welcome! Enter your PRD above and click an agent button to start.")
        else:
            for msg in st.session_state.messages:
                render_chat_message(msg)
    
    # Manual input
    with st.form("chat_input", clear_on_submit=True):
        user_input = st.text_input("Additional instructions (optional):", placeholder="e.g., Focus on the API endpoints first...")
        submitted = st.form_submit_button("Send")
        if submitted and user_input:
            add_message("user", user_input)
            st.rerun()

with tab_docs:
    render_docs_viewer()

with tab_state:
    render_state_viewer(st.session_state.state_store)

with tab_tools:
    render_tool_mapping_editor()
