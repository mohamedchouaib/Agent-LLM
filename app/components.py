"""Streamlit UI components."""
import sys
from pathlib import Path
import json

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import streamlit as st
from mvp_agents.config import DOCS_DIR
from mvp_agents.state_store import StateStore
from mvp_agents.mcp import GitHubMcp, JiraMcp
from mvp_agents.mcp.github import GITHUB_LOGICAL_OPS
from mvp_agents.mcp.jira import JIRA_LOGICAL_OPS


def render_chat_message(msg: dict):
    """Render a single chat message."""
    role = msg.get("role", "user")
    content = msg.get("content", "")
    timestamp = msg.get("timestamp", "")
    
    if role == "user":
        with st.chat_message("user"):
            st.markdown(content)
            if timestamp:
                st.caption(timestamp)
    elif role == "assistant":
        with st.chat_message("assistant"):
            st.markdown(content)
            if timestamp:
                st.caption(timestamp)
    elif role == "system":
        st.info(content)
    elif role == "error":
        st.error(content)


def render_sidebar_state(state_store: StateStore):
    """Render project state in sidebar."""
    state = state_store.state
    
    st.subheader("📊 Project State")
    
    # Jira
    if state.jira_epic_key:
        st.success(f"Epic: {state.jira_epic_key}")
    else:
        st.warning("No epic created")
    
    if state.jira_story_keys:
        st.caption(f"Stories: {len(state.jira_story_keys)}")
        with st.expander("View stories"):
            for key in state.jira_story_keys:
                st.text(key)
    
    # Contract
    if state.contract_path and state_store.has_contract():
        st.success(f"Contract: ✓")
        st.caption(f"Hash: {state.contract_hash[:8]}...")
    else:
        st.warning("No contract")
    
    # PR
    if state.pr_number:
        st.info(f"PR: #{state.pr_number}")
        if state.pr_url:
            st.markdown(f"[View PR]({state.pr_url})")
    
    # Review
    if state.last_review_verdict:
        if state.last_review_verdict == "APPROVE":
            st.success(f"Review: {state.last_review_verdict}")
        elif state.last_review_verdict == "REQUEST_CHANGES":
            st.error(f"Review: {state.last_review_verdict}")
        else:
            st.info(f"Review: {state.last_review_verdict}")


def render_docs_viewer():
    """Render docs tab content."""
    st.subheader("📄 Documentation")
    
    doc_files = {
        "PRD.md": "Product Requirements",
        "CONTRACT.yaml": "API Contract",
        "DECISIONS.md": "Architecture Decisions",
        "WORKFLOW.md": "Workflow Guide"
    }
    
    cols = st.columns(len(doc_files))
    selected_doc = None
    
    for i, (filename, label) in enumerate(doc_files.items()):
        with cols[i]:
            doc_path = DOCS_DIR / filename
            exists = doc_path.exists()
            if st.button(
                f"{'✓' if exists else '○'} {label}",
                use_container_width=True,
                disabled=not exists
            ):
                selected_doc = filename
    
    # Show selected doc or default to first existing
    if not selected_doc:
        for filename in doc_files:
            if (DOCS_DIR / filename).exists():
                selected_doc = filename
                break
    
    if selected_doc:
        doc_path = DOCS_DIR / selected_doc
        if doc_path.exists():
            content = doc_path.read_text()
            
            # Edit mode
            edit_mode = st.checkbox("Edit mode", key=f"edit_{selected_doc}")
            
            if edit_mode:
                new_content = st.text_area(
                    f"Editing {selected_doc}",
                    value=content,
                    height=400
                )
                if st.button("Save"):
                    doc_path.write_text(new_content)
                    st.success("Saved!")
                    st.rerun()
            else:
                if selected_doc.endswith(".yaml"):
                    st.code(content, language="yaml")
                elif selected_doc.endswith(".md"):
                    st.markdown(content)
                else:
                    st.code(content)
    else:
        st.info("No documentation files found. Run agents to generate them.")


def render_state_viewer(state_store: StateStore):
    """Render state tab content."""
    st.subheader("📊 Project State")
    
    state_dict = state_store.to_dict()
    
    # Pretty JSON view
    st.json(state_dict)
    
    # Agent runs history
    if state_dict.get("agent_runs"):
        st.subheader("Agent Run History")
        for run in reversed(state_dict["agent_runs"][-10:]):
            status = "✅" if run["success"] else "❌"
            st.text(f"{status} {run['agent']} - {run['timestamp']}")
            if run.get("output_summary"):
                st.caption(run["output_summary"])
            if run.get("error"):
                st.error(run["error"])
    
    # Decisions
    if state_dict.get("decisions"):
        st.subheader("Decisions Log")
        for decision in state_dict["decisions"]:
            st.text(decision)


def render_tool_mapping_editor():
    """Render MCP tool mapping editor."""
    st.subheader("🔧 MCP Tool Mapping")
    
    tab_github, tab_jira = st.tabs(["GitHub", "Jira"])
    
    with tab_github:
        github = GitHubMcp()
        
        # Show available tools
        st.caption("Available tools from MCP server:")
        tools = github.list_tools()
        if tools:
            tool_names = [t.get("name", "unknown") for t in tools]
            st.code("\n".join(tool_names))
        else:
            st.warning("Could not fetch tools (server may be offline)")
        
        # Show unmapped ops
        unmapped = github.get_unmapped_ops()
        if unmapped:
            st.warning(f"Unmapped operations: {', '.join(unmapped)}")
        
        # Current mapping
        st.caption("Current mapping (logical op → actual tool):")
        current_map = github.get_toolmap()
        
        # Editor
        map_json = st.text_area(
            "Edit GitHub mapping:",
            value=json.dumps(current_map, indent=2),
            height=300,
            key="github_map"
        )
        
        if st.button("Save GitHub Mapping"):
            try:
                new_map = json.loads(map_json)
                github.save_toolmap(new_map)
                st.success("Saved!")
            except json.JSONDecodeError as e:
                st.error(f"Invalid JSON: {e}")
        
        # Required ops reference
        with st.expander("Required logical operations"):
            for op in GITHUB_LOGICAL_OPS:
                mapped = "✓" if op in current_map else "○"
                st.text(f"{mapped} {op}")
    
    with tab_jira:
        jira = JiraMcp()
        
        # Show available tools
        st.caption("Available tools from MCP server:")
        tools = jira.list_tools()
        if tools:
            tool_names = [t.get("name", "unknown") for t in tools]
            st.code("\n".join(tool_names))
        else:
            st.warning("Could not fetch tools (server may be offline)")
        
        # Show unmapped ops
        unmapped = jira.get_unmapped_ops()
        if unmapped:
            st.warning(f"Unmapped operations: {', '.join(unmapped)}")
        
        # Current mapping
        st.caption("Current mapping (logical op → actual tool):")
        current_map = jira.get_toolmap()
        
        # Editor
        map_json = st.text_area(
            "Edit Jira mapping:",
            value=json.dumps(current_map, indent=2),
            height=200,
            key="jira_map"
        )
        
        if st.button("Save Jira Mapping"):
            try:
                new_map = json.loads(map_json)
                jira.save_toolmap(new_map)
                st.success("Saved!")
            except json.JSONDecodeError as e:
                st.error(f"Invalid JSON: {e}")
        
        # Required ops reference
        with st.expander("Required logical operations"):
            for op in JIRA_LOGICAL_OPS:
                mapped = "✓" if op in current_map else "○"
                st.text(f"{mapped} {op}")
