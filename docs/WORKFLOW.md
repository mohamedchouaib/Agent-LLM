# MVP Agents Workflow Guide

## Quick Start with Docker (Recommended)

### Option 1: GPU-enabled (NVIDIA)
```bash
docker-compose up -d
```

### Option 2: CPU-only
```bash
docker-compose -f docker-compose.cpu.yml up -d
```

This starts:
- Ollama (LLM) at http://localhost:11434
- Orchestrator UI at http://localhost:8501
- Demo Backend at http://localhost:5000
- Demo Frontend at http://localhost:8502

### Stop all services
```bash
docker-compose down
```

---

## Manual Setup (Without Docker)

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Start Ollama
```bash
ollama serve
ollama pull llama3.2
```

### 3. Start the Orchestrator UI
```bash
streamlit run app/streamlit_app.py
```

### 2. Configure Settings
In the sidebar, set:
- **Jira Project Key**: Your Jira project (e.g., "DEMO")
- **GitHub Owner**: Your GitHub username/org
- **GitHub Repo**: Repository name

### 3. Enter Your PRD
In the Chat tab, expand "Product Requirements" and enter your product spec.
A sample PRD is provided for a Notes application.

## Agent Workflow

### Step 1: PM Agent
Click **📋 PM Agent** to:
- Analyze your PRD
- Generate Jira epic and stories
- Create tickets via Jira MCP (if available)

### Step 2: Architect Agent
Click **🏗️ Architect** to:
- Design the API contract
- Generate `docs/CONTRACT.yaml` (OpenAPI 3.0)
- This is a **gate** - dev agents require the contract

### Step 3: Backend Dev Agent
Click **⚙️ Backend Dev** to:
- Implement Flask API matching the contract
- Create/modify files in `demo_app/backend/`
- Run tests if available
- Commit changes locally

### Step 4: Frontend Dev Agent
Click **🎨 Frontend Dev** to:
- Implement Streamlit UI consuming the API
- Create/modify files in `demo_app/frontend/`
- Commit changes locally

### Step 5: Create PR
After dev agents complete:
- Push your branch: `git push origin <branch-name>`
- Create PR via GitHub or CLI

### Step 6: Reviewer Agent
Click **🔍 Reviewer** to:
- Fetch PR diff via GitHub MCP
- Generate structured code review
- Post review comments to PR

## Running the Demo App

### Start Backend
```bash
cd demo_app/backend
pip install flask
python app.py
```
Backend runs at http://localhost:5000

### Start Frontend
```bash
cd demo_app/frontend
pip install streamlit httpx
streamlit run streamlit_frontend.py
```
Frontend runs at http://localhost:8501

## MCP Configuration

### Environment Variables
```bash
export OLLAMA_URL=http://localhost:11434
export OLLAMA_MODEL=llama3.2
export MCP_GITHUB_URL=http://localhost:8001
export MCP_JIRA_URL=http://localhost:8002
```

### Tool Mapping
If MCP tool names differ from defaults:
1. Go to **Tools** tab
2. Discover available tools
3. Edit the mapping JSON
4. Save changes

## Troubleshooting

### Ollama Not Connected
- Ensure Ollama is running: `ollama serve`
- Check URL in settings
- Verify model is pulled: `ollama pull llama3.2`

### MCP Servers Offline
- Agents will work without MCP (no Jira/GitHub integration)
- Manual instructions provided for PR creation

### JSON Parse Errors
- The system retries up to 2 times
- If persistent, try a larger model
- Check Ollama logs for issues

## File Structure

```
├── app/                    # Streamlit orchestrator UI
│   ├── streamlit_app.py
│   ├── components.py
│   └── styles.css
├── src/mvp_agents/         # Core package
│   ├── config.py
│   ├── ollama_client.py
│   ├── orchestrator.py
│   ├── schemas.py
│   ├── state_store.py
│   ├── patch_apply.py
│   ├── prompts/
│   └── mcp/
├── docs/                   # Documentation
│   ├── PRD.md
│   ├── CONTRACT.yaml
│   ├── DECISIONS.md
│   └── WORKFLOW.md
├── state/                  # Persistent state
│   └── project.json
└── demo_app/               # Generated application
    ├── backend/
    └── frontend/
```
