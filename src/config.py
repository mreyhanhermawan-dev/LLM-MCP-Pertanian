"""Konfigurasi terpusat proyek — dibaca dari .env (lihat .env.example)."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


def _path(env_key: str, default: str) -> Path:
    p = Path(os.getenv(env_key, default))
    return p if p.is_absolute() else ROOT_DIR / p


# LLM (Ollama lokal)
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
AGENT_TEMPERATURE = float(os.getenv("AGENT_TEMPERATURE", "0"))
# Context dan output dibuat konservatif agar inference lokal CPU tidak terlalu lama.
OLLAMA_NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "2048"))
ROUTER_NUM_CTX = int(os.getenv("ROUTER_NUM_CTX", "1024"))
OLLAMA_NUM_PREDICT = int(os.getenv("OLLAMA_NUM_PREDICT", "256"))
OLLAMA_KEEP_ALIVE = os.getenv("OLLAMA_KEEP_ALIVE", "10m")

# Lokasi lahan (default: Jatinangor, Sumedang)
NASA_LAT = float(os.getenv("NASA_LAT", "-6.9380"))
NASA_LON = float(os.getenv("NASA_LON", "107.6290"))

# Path data
DB_PATH = _path("DB_PATH", "data/database.db")
KB_DIR = _path("KB_DIR", "data/knowledge_base")
NASA_CACHE_DIR = _path("NASA_CACHE_DIR", "data/nasa_power")

# Guard agent
MAX_TOOL_ITERATIONS = int(os.getenv("MAX_TOOL_ITERATIONS", "2"))
LLM_TIMEOUT_S = int(os.getenv("LLM_TIMEOUT_S", "180"))
RECURSION_LIMIT = int(os.getenv("RECURSION_LIMIT", "30"))
ROUTER_CONFIDENCE_THRESHOLD = float(os.getenv("ROUTER_CONFIDENCE_THRESHOLD", "0.6"))
NASA_HTTP_TIMEOUT_S = float(os.getenv("NASA_HTTP_TIMEOUT_S", "3"))

# API server
API_HOST = os.getenv("API_HOST", "127.0.0.1")
API_PORT = int(os.getenv("API_PORT", "8000"))

MCP_SERVER_PATH = ROOT_DIR / "src" / "mcp_server" / "server.py"
