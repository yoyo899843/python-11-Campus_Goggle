"""AI 結構化輸出的 Pydantic 模型。"""
from pydantic import BaseModel, Field


class IntentResult(BaseModel):
    """understand() 要求模型輸出的格式。"""

    intent: str = Field(description="服務清單中的事項代碼，或 'none'")
    confidence: float = Field(ge=0, le=1, description="0 到 1 的信心")
    missing_fields: list[str] = Field(default_factory=list, description="缺少、需要追問的資訊")
    clarifying_question: str | None = Field(default=None, description="需要追問時的一句話")
