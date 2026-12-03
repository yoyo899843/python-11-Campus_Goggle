"""模型供應商層：Azure OpenAI 與 Ollama 共用同一介面。

兩者都走 `openai` 套件（Ollama 提供相容 OpenAI 的 /v1 端點），
差別只在「如何建立客戶端」與「模型／部署名稱」。上層只依賴 LLMClient。
"""
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal, TypeVar

from openai import AzureOpenAI, OpenAI, Timeout
from pydantic import BaseModel, ValidationError

from app.config import (
    ConfigError,
    load_azure_settings,
    load_ollama_settings,
)

Role = Literal["chat", "intent"]  # intent = 較小較快的模型（規格 6.4 成本與效能）
Messages = list[dict[str, str]]
T = TypeVar("T", bound=BaseModel)

MAX_RETRIES = 1  # 網路層重試；有備援鏈時要快速失敗，交給下一個供應商
# 回應可以等久一點（本機模型冷啟動較慢），但「連不上」要很快放棄，才能儘早退到下一個備援
CONNECT_TIMEOUT_S = 3.0
TIMEOUT_S = {
    "azure": Timeout(10.0, connect=CONNECT_TIMEOUT_S),
    "ollama": Timeout(30.0, connect=CONNECT_TIMEOUT_S),
}
STRUCTURED_ATTEMPTS = 2  # 結構化輸出驗證失敗時的重試次數


class LLMOutputError(Exception):
    """模型輸出無法通過 Pydantic 驗證（呼叫端應改為追問或轉介）。"""


@dataclass(frozen=True)
class ModelNames:
    chat: str
    intent: str
    embedding: str


class LLMClient:
    def __init__(self, client: OpenAI, models: ModelNames, provider: str, extra_body: dict | None = None):
        self._client = client
        self._models = models
        self.provider = provider
        # 供應商專屬參數（例如 Ollama 關閉思考模式），原樣附在每次請求上
        self._extra = {"extra_body": extra_body} if extra_body else {}

    def _model(self, role: Role) -> str:
        return self._models.intent if role == "intent" else self._models.chat

    def chat(self, messages: Messages, *, role: Role = "chat", temperature: float = 0.2) -> str:
        resp = self._client.chat.completions.create(
            model=self._model(role), messages=messages, temperature=temperature, **self._extra
        )
        return resp.choices[0].message.content or ""

    def stream(self, messages: Messages, *, role: Role = "chat", temperature: float = 0.2) -> Iterator[str]:
        """逐段回傳文字，供介面串流顯示。"""
        resp = self._client.chat.completions.create(
            model=self._model(role), messages=messages, temperature=temperature, stream=True, **self._extra
        )
        for chunk in resp:
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content

    def chat_structured(self, messages: Messages, schema: type[T], *, role: Role = "chat") -> T:
        """要求模型輸出符合 schema 的 JSON，以 Pydantic 驗證；不合格式則帶錯誤訊息重試。"""
        response_format = {
            "type": "json_schema",
            "json_schema": {"name": schema.__name__, "schema": schema.model_json_schema()},
        }
        msgs = list(messages)
        last_err: Exception | None = None
        for _ in range(STRUCTURED_ATTEMPTS):
            resp = self._client.chat.completions.create(
                model=self._model(role), messages=msgs, temperature=0, response_format=response_format,
                **self._extra,
            )
            raw = resp.choices[0].message.content or ""
            try:
                return schema.model_validate_json(raw)
            except ValidationError as e:
                last_err = e
                msgs = msgs + [
                    {"role": "assistant", "content": raw},
                    {"role": "user", "content": f"輸出不符合指定格式，請只輸出符合 JSON schema 的 JSON。錯誤：{e.error_count()} 項欄位不合法。"},
                ]
        raise LLMOutputError(f"{schema.__name__} 驗證失敗：{last_err}")

    def embed(self, texts: list[str]) -> list[list[float]]:
        resp = self._client.embeddings.create(model=self._models.embedding, input=texts)
        return [d.embedding for d in resp.data]


def create_llm_client(provider: str) -> LLMClient:
    """建立指定供應商的客戶端；設定缺漏時丟 ConfigError。"""
    if provider == "azure":
        s = load_azure_settings()
        missing = [
            n for n, v in [
                ("AZURE_OPENAI_ENDPOINT", s.endpoint),
                ("AZURE_OPENAI_API_KEY", s.api_key),
                ("AZURE_OPENAI_CHAT_DEPLOYMENT", s.chat_deployment),
            ] if not v
        ]
        if missing:
            raise ConfigError("Azure OpenAI 設定缺漏：" + "、".join(missing))
        client = AzureOpenAI(
            azure_endpoint=s.endpoint, api_key=s.api_key,
            api_version=s.api_version, max_retries=MAX_RETRIES, timeout=TIMEOUT_S["azure"],
        )
        models = ModelNames(
            chat=s.chat_deployment,
            intent=s.intent_deployment or s.chat_deployment,
            embedding=s.embedding_deployment,
        )
        return LLMClient(client, models, "azure")
    if provider == "ollama":
        o = load_ollama_settings()
        # Ollama 不驗證金鑰，但 SDK 要求非空字串
        client = OpenAI(base_url=o.base_url, api_key="ollama", max_retries=MAX_RETRIES, timeout=TIMEOUT_S["ollama"])
        models = ModelNames(chat=o.chat_model, intent=o.intent_model, embedding=o.embedding_model)
        # qwen3 等模型預設會先「思考」：慢，且結構化輸出時常讓內容變空。關掉思考。
        return LLMClient(client, models, "ollama", extra_body={"reasoning_effort": "none"})
    raise ConfigError(f"未知的 provider：{provider!r}")
