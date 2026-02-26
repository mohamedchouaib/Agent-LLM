"""Configuration management."""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Paths
ROOT_DIR = Path(__file__).resolve().parents[2]
DOCS_DIR = ROOT_DIR / "docs"
STATE_DIR = ROOT_DIR / "state"
DEMO_APP_DIR = ROOT_DIR / "demo_app"
PROMPTS_DIR = Path(__file__).parent / "prompts"

# Ensure directories exist
DOCS_DIR.mkdir(exist_ok=True)
STATE_DIR.mkdir(exist_ok=True)

# Ollama
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")

# MCP Servers
MCP_GITHUB_URL = os.getenv("MCP_GITHUB_URL", "http://localhost:8001")
MCP_JIRA_URL = os.getenv("MCP_JIRA_URL", "http://localhost:8002")

# Timeouts
OLLAMA_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "120"))
MCP_TIMEOUT = int(os.getenv("MCP_TIMEOUT", "30"))

# Retry settings
MAX_JSON_RETRIES = 2

# ===========================================
# GitHub Configuration
# ===========================================
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
GITHUB_OWNER = os.getenv("GITHUB_OWNER", "")
GITHUB_REPO = os.getenv("GITHUB_REPO", "")

# ===========================================
# Jira Configuration
# ===========================================
JIRA_URL = os.getenv("JIRA_URL", "")
JIRA_EMAIL = os.getenv("JIRA_EMAIL", "")
JIRA_API_TOKEN = os.getenv("JIRA_API_TOKEN", "")
JIRA_PROJECT_KEY = os.getenv("JIRA_PROJECT_KEY", "DEMO")
