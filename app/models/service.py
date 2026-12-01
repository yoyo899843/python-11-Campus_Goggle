"""服務目錄條目（規格 6.3）。"""
from datetime import date

from pydantic import BaseModel, Field, HttpUrl, field_validator

from app.models.profile import Grade, UserProfile


class Audience(BaseModel):
    """適用對象；空清單表示全體適用。"""

    departments: list[str] = Field(default_factory=list)
    grades: list[Grade] = Field(default_factory=list)

    def matches(self, profile: UserProfile) -> bool:
        dept_ok = not self.departments or profile.department in self.departments
        grade_ok = not self.grades or profile.grade in self.grades
        return dept_ok and grade_ok


class Contact(BaseModel):
    unit: str
    email: str | None = None
    phone: str | None = None
    url: HttpUrl | None = None


class Source(BaseModel):
    url: HttpUrl
    updated: date | None = None  # None = 尚未標註更新日期


class ServiceEntry(BaseModel):
    id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")  # 事項代碼，供意圖辨識對應
    name: str
    name_en: str
    synonyms: list[str] = Field(default_factory=list)  # 中英文各種問法
    system: str  # 對應系統名稱
    entry_url: HttpUrl  # 官方入口連結
    audience: Audience = Field(default_factory=Audience)
    prerequisites: list[str] = Field(default_factory=list)
    steps: list[str] = Field(min_length=1)
    notes: list[str] = Field(default_factory=list)
    sources: list[Source] = Field(min_length=1)
    contact: Contact | None = None
    verified: bool = False  # 是否經人工驗證；False 時回答須提示「尚未驗證」

    @field_validator("synonyms", "steps")
    @classmethod
    def _no_blank(cls, v: list[str]) -> list[str]:
        if any(not s.strip() for s in v):
            raise ValueError("不可包含空字串")
        return v
