"""提示詞組合：system 與使用者輸入分開，動態內容填入前先清理。"""
import unicodedata

from app.config import PROMPTS_DIR
from app.i18n import LANGUAGES
from app.models import ServiceEntry, UserProfile
from app.security.redact import redact

MAX_USER_CHARS = 500


def sanitize(text: str, limit: int = 200) -> str:
    """移除控制字元，並把可偽造區塊標題的全形括號換掉（規格 6.4 管理方式）。"""
    text = "".join(c for c in text if c in "\n\t" or unicodedata.category(c) != "Cc")
    text = text.replace("【", "[").replace("】", "]").replace("```", "'''")
    return text.strip()[:limit]


def _catalog_lines(entries: list[ServiceEntry]) -> str:
    lines = []
    for e in entries:
        syn = "、".join(sanitize(s, 40) for s in e.synonyms)
        lines.append(f"- {e.id} | {sanitize(e.name, 40)} / {sanitize(e.name_en, 60)} | 常見說法：{syn}")
    return "\n".join(lines)


def build_understand_messages(text: str, profile: UserProfile, candidates: list[ServiceEntry]) -> list[dict[str, str]]:
    template = (PROMPTS_DIR / "understand.md").read_text(encoding="utf-8")
    system = (
        template.replace("{department}", sanitize(profile.department, 40))
        .replace("{grade}", profile.grade.value)
        .replace("{language}", LANGUAGES.get(profile.language, LANGUAGES["zh"]))
        .replace("{catalog}", _catalog_lines(candidates))
    )
    # 使用者輸入只放在 user 訊息，不拼進 system；先遮蔽再截斷，避免截一半的號碼漏過規則
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": sanitize(redact(text), MAX_USER_CHARS)},
    ]
