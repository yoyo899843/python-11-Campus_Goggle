"""初版關鍵字檢索：比對使用者輸入與服務目錄的名稱／同義說法。"""
from dataclasses import dataclass

from app.models import ServiceEntry

MIN_SCORE = 0.5  # 低於此分數視為「找不到」，改為追問或轉介（F5、F6）


@dataclass(frozen=True)
class Hit:
    entry: ServiceEntry
    score: float


def _bigrams(s: str) -> set[str]:
    return {s[i : i + 2] for i in range(len(s) - 1)}


def _term_score(term: str, query: str) -> float:
    term, query = term.lower().strip(), query.lower()
    if not term:
        return 0.0
    if term in query:
        return 1.0
    tb = _bigrams(term)
    return len(tb & _bigrams(query)) / len(tb) if tb else 0.0


def search(query: str, entries: list[ServiceEntry], limit: int = 3) -> list[Hit]:
    scored = []
    for e in entries:
        terms = [e.name, e.name_en, *e.synonyms]
        # 同分時，比對到的詞越長代表越具體（「微積分 python 作業」勝過「微積分」）
        score, length = max((_term_score(t, query), len(t)) for t in terms)
        if score >= MIN_SCORE:
            scored.append((score, length, e))
    scored.sort(key=lambda x: (-x[0], -x[1], x[2].id))
    return [Hit(e, score) for score, _, e in scored[:limit]]
