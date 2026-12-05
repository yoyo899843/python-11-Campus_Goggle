"""AI 服務層：意圖辨識，帶備援鏈（Azure → Ollama → 純字詞比對）。"""
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from app.ai.llm import LLMClient, LLMOutputError, create_llm_client
from app.ai.prompting import build_understand_messages
from app.ai.retrieval import search
from app.ai.schemas import IntentResult
from app.catalog import filter_for_profile
from app.config import ConfigError, load_provider_order
from app.models import ServiceEntry, UserProfile

MIN_CONFIDENCE = 0.5  # 低於此值視為不確定 → 追問（F5）
COOLDOWN_S = 60.0  # 供應商失敗後暫停使用的秒數，避免每次提問都等逾時
KEYWORD = "keyword"


class InvalidIntentError(LLMOutputError):
    """模型回傳了不在候選清單內的事項代碼。"""


@dataclass
class ProviderSlot:
    name: str
    factory: Callable[[], LLMClient]
    client: LLMClient | None = None
    down_until: float = 0.0

    def get_client(self) -> LLMClient:
        if self.client is None:
            self.client = self.factory()
        return self.client


@dataclass
class Understanding:
    entry: ServiceEntry | None  # None = 無法判斷，應追問或轉介
    confidence: float
    source: str  # "azure" | "ollama" | "keyword"
    # entry 有值時是「你也可能想問」；entry 為 None 時是字詞相近、讓使用者自己挑的候選
    alternatives: list[ServiceEntry] = field(default_factory=list)
    clarifying_question: str | None = None
    missing_fields: list[str] = field(default_factory=list)
    attempts: list[str] = field(default_factory=list)  # 各供應商的失敗紀錄（供紀錄與除錯）

    @property
    def degraded(self) -> bool:
        """AI 全部無法使用，退回純字詞比對。"""
        return self.source == KEYWORD


class AIService:
    def __init__(self, slots: list[ProviderSlot], cooldown: float = COOLDOWN_S, clock=time.monotonic):
        self.slots = slots
        self.cooldown = cooldown
        self.clock = clock

    def understand(self, text: str, profile: UserProfile, entries: list[ServiceEntry]) -> Understanding:
        candidates = filter_for_profile(entries, profile)
        by_id = {e.id: e for e in candidates}
        attempts: list[str] = []

        for slot in self.slots:
            if self.clock() < slot.down_until:
                attempts.append(f"{slot.name}: 暫時停用")
                continue
            try:
                result = slot.get_client().chat_structured(
                    build_understand_messages(text, profile, candidates), IntentResult, role="intent"
                )
                if result.intent != "none" and result.intent not in by_id:
                    raise InvalidIntentError(f"未知的事項代碼：{result.intent!r}")
            except LLMOutputError as e:
                # 模型品質問題，不是連線問題：換下一家，但不暫停這家
                attempts.append(f"{slot.name}: 輸出無效（{e.__class__.__name__}）")
                continue
            except Exception as e:  # noqa: BLE001 — 備援鏈需接住所有連線／驗證／設定錯誤
                slot.down_until = self.clock() + self.cooldown
                attempts.append(f"{slot.name}: {e.__class__.__name__}")
                continue
            return self._from_model(result, text, candidates, slot.name, attempts)

        return self._keyword_fallback(text, candidates, attempts)

    @staticmethod
    def _from_model(r: IntentResult, text: str, candidates: list[ServiceEntry], source: str,
                    attempts: list[str]) -> Understanding:
        by_id = {e.id: e for e in candidates}
        if r.intent == "none" or r.confidence < MIN_CONFIDENCE:
            # 模型沒把握時不替使用者決定，只列出字詞相近的事項讓人自己點
            return Understanding(
                None, r.confidence, source,
                alternatives=[h.entry for h in search(text, candidates)],
                clarifying_question=r.clarifying_question,
                missing_fields=r.missing_fields, attempts=attempts,
            )
        return Understanding(by_id[r.intent], r.confidence, source, missing_fields=r.missing_fields, attempts=attempts)

    @staticmethod
    def _keyword_fallback(text: str, candidates: list[ServiceEntry], attempts: list[str]) -> Understanding:
        hits = search(text, candidates)
        if not hits:
            return Understanding(None, 0.0, KEYWORD, attempts=attempts)
        return Understanding(hits[0].entry, hits[0].score, KEYWORD,
                             alternatives=[h.entry for h in hits[1:]], attempts=attempts)


def default_service() -> AIService:
    """依 LLM_PROVIDERS 建立備援鏈；供應商的設定缺漏會在第一次使用時失敗並被跳過。"""
    try:
        order = load_provider_order()
    except ConfigError:
        order = []
    return AIService([ProviderSlot(n, lambda n=n: create_llm_client(n)) for n in order])
