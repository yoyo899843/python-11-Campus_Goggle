"""設定與機密：從環境變數／.env 讀取，不寫入程式碼。"""
import os
from dataclasses import dataclass
from pathlib import Path

from app.env_file import load_env

ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT / ".env"
load_env(ENV_PATH)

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


def _normalize_ollama_url(url: str) -> str:
    """openai 套件需要 OpenAI 相容端點；使用者常只填到 host:port，這裡補上 /v1。"""
    url = url.strip().rstrip("/")
    return url if url.endswith("/v1") else url + "/v1"


def load_ollama_settings() -> OllamaSettings:
    # 用 `or` 而不是 getenv 預設值：.env 裡留空的變數是 ""，也要套用預設
    chat = os.getenv("OLLAMA_CHAT_MODEL") or "qwen2.5:7b"
    return OllamaSettings(
        base_url=_normalize_ollama_url(os.getenv("OLLAMA_BASE_URL") or "http://localhost:11434"),
        chat_model=chat,
        intent_model=os.getenv("OLLAMA_INTENT_MODEL") or chat,
        embedding_model=os.getenv("OLLAMA_EMBEDDING_MODEL") or "bge-m3",
    )


def load_provider_order() -> list[str]:
    """LLM_PROVIDERS：依優先順序排列，預設 azure,ollama。純字詞比對永遠是最後備援，不需列出。"""
    names = [n.strip().lower() for n in os.getenv("LLM_PROVIDERS", "azure,ollama").split(",") if n.strip()]
    bad = [n for n in names if n not in ("azure", "ollama")]
    if bad:
        raise ConfigError(f"LLM_PROVIDERS 含未知的供應商：{bad}（可用：azure、ollama）")
    return list(dict.fromkeys(names))  # 去重並保留順序
