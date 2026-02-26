# MVP Multi-Agent Project System

A Streamlit-based multi-agent system for automating software development workflows using local LLMs via Ollama and LangChain.

## Features

- **PM Agent**: Generates Jira tickets from product specs
- **Architect Agent**: Creates OpenAPI contracts
- **Backend Dev Agent**: Implements Flask APIs
- **Frontend Dev Agent**: Builds Streamlit UIs
- **Reviewer Agent**: Reviews PRs and posts comments

## Quick Start with Docker

### Prerequisites
- Docker & Docker Compose
- (Optional) NVIDIA GPU with drivers for faster inference

### Start All Services

**With GPU:**
```bash
docker-compose up -d
```

**CPU-only:**
```bash
docker-compose -f docker-compose.cpu.yml up -d
```

### Access the UIs

| Service | URL |
|---------|-----|
| Orchestrator UI | http://localhost:8501 |
| Demo Frontend | http://localhost:8502 |
| Demo Backend API | http://localhost:5000 |
| Ollama API | http://localhost:11434 |

### Stop Services
```bash
docker-compose down
```

## Manual Setup

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Start Ollama
```bash
ollama serve
ollama pull llama3.2
```

### 3. Run the Orchestrator
```bash
streamlit run app/streamlit_app.py
```

### 4. Run Demo App (Optional)
```bash
# Backend
cd demo_app/backend && python app.py

# Frontend (new terminal)
cd demo_app/frontend && streamlit run streamlit_frontend.py --server.port 8502
```

## Configuration

### 1. Create Environment File
```bash
cp .env.example .env
```

### 2. Configure Credentials

Edit `.env` with your credentials:

#### GitHub Token
1. Go to https://github.com/settings/tokens
2. Generate new token (classic) with `repo` scope
3. Add to `.env`:
```bash
GITHUB_TOKEN=ghp_xxxxxxxxxxxxxxxxxxxx
GITHUB_OWNER=your-username
GITHUB_REPO=your-repo
```

#### Jira API Token
1. Go to https://id.atlassian.com/manage-profile/security/api-tokens
2. Create API token
3. Add to `.env`:
```bash
JIRA_URL=https://your-domain.atlassian.net
JIRA_EMAIL=your-email@example.com
JIRA_API_TOKEN=your-api-token
JIRA_PROJECT_KEY=DEMO
```

### 3. Other Settings
```bash
# Ollama (defaults work for Docker setup)
OLLAMA_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2

# MCP Server URLs (if using external MCP servers)
MCP_GITHUB_URL=http://localhost:8001
MCP_JIRA_URL=http://localhost:8002
```

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                   Streamlit Orchestrator                │
│                    (localhost:8501)                     │
├─────────────────────────────────────────────────────────┤
│  PM Agent │ Architect │ Backend Dev │ Frontend │ Review │
├───────────┴───────────┴─────────────┴──────────┴────────┤
│                    LangChain + Ollama                   │
│                    (localhost:11434)                    │
├─────────────────────────────────────────────────────────┤
│           MCP Clients (GitHub, Jira)                    │
└─────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│                      Demo App                           │
│  ┌─────────────────┐    ┌─────────────────────────┐    │
│  │  Flask Backend  │◄───│  Streamlit Frontend     │    │
│  │  (port 5000)    │    │  (port 8502)            │    │
│  └─────────────────┘    └─────────────────────────┘    │
└─────────────────────────────────────────────────────────┘
```

## Project Structure

```
├── app/                    # Orchestrator UI
│   ├── streamlit_app.py
│   └── components.py
├── src/mvp_agents/         # Core package
│   ├── ollama_client.py    # LangChain Ollama client
│   ├── orchestrator.py     # Agent orchestration
│   ├── schemas.py          # Pydantic models
│   ├── prompts/            # Agent prompts
│   └── mcp/                # MCP clients
├── demo_app/               # Generated demo app
│   ├── backend/            # Flask API
│   └── frontend/           # Streamlit UI
├── docs/                   # Documentation
│   ├── PRD.md
│   ├── CONTRACT.yaml
│   └── WORKFLOW.md
├── docker-compose.yml      # GPU-enabled setup
├── docker-compose.cpu.yml  # CPU-only setup
└── state/                  # Persistent state
```

## License

MIT
