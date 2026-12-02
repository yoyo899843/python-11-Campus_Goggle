"""設定與機密：從環境變數／.env 讀取，不寫入程式碼。"""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

CATALOG_DIR = ROOT / "catalog_data"
PROMPTS_DIR = ROOT / "app" / "ai" / "prompts"
DATA_DIR = ROOT / "data"  # 本機設定檔與 SQLite（不進版本控制）


@dataclass(frozen=True)
class AzureOpenAISettings:
    endpoint: str
    api_key: str
    api_version: str
    chat_deployment: str
    intent_deployment: str
    embedding_deployment: str


def load_azure_settings() -> AzureOpenAISettings:
    return AzureOpenAISettings(
        endpoint=os.getenv("AZURE_OPENAI_ENDPOINT", ""),
        api_key=os.getenv("AZURE_OPENAI_API_KEY", ""),
        api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21"),
        chat_deployment=os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT", ""),
        intent_deployment=os.getenv("AZURE_OPENAI_INTENT_DEPLOYMENT", ""),
        embedding_deployment=os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", ""),
    )


class ConfigError(Exception):
    """設定缺漏或不合法。"""


@dataclass(frozen=True)
class OllamaSettings:
    base_url: str
    chat_model: str
    intent_model: str
    embedding_model: str


def load_ollama_settings() -> OllamaSettings:
    chat = os.getenv("OLLAMA_CHAT_MODEL", "qwen2.5:7b")
    return OllamaSettings(
        base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1"),
        chat_model=chat,
        intent_model=os.getenv("OLLAMA_INTENT_MODEL", "") or chat,
        embedding_model=os.getenv("OLLAMA_EMBEDDING_MODEL", "bge-m3"),
    )


def load_provider_name() -> str:
    """LLM_PROVIDER：azure（預設）或 ollama。"""
    name = os.getenv("LLM_PROVIDER", "azure").strip().lower()
    if name not in ("azure", "ollama"):
        raise ConfigError(f"LLM_PROVIDER 只能是 azure 或 ollama，收到：{name!r}")
    return name
