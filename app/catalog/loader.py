"""服務目錄載入與驗證：catalog_data/services/*.yaml → ServiceEntry。"""
from pathlib import Path

import yaml
from pydantic import ValidationError

from app.config import CATALOG_DIR
from app.models import OTHER_DEPARTMENT, ServiceEntry, UserProfile


class CatalogError(Exception):
    pass


def load_catalog(directory: Path | None = None) -> list[ServiceEntry]:
    directory = directory or CATALOG_DIR / "services"
    entries: list[ServiceEntry] = []
    seen: dict[str, Path] = {}
    for path in sorted(directory.glob("*.y*ml")):
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
            entry = ServiceEntry.model_validate(data)
        except (yaml.YAMLError, ValidationError) as e:
            raise CatalogError(f"{path.name}: {e}") from e
        if entry.id in seen:
            raise CatalogError(f"事項代碼重複 {entry.id}：{seen[entry.id].name} 與 {path.name}")
        seen[entry.id] = path
        entries.append(entry)
    return entries


def filter_for_profile(entries: list[ServiceEntry], profile: UserProfile) -> list[ServiceEntry]:
    return [e for e in entries if e.audience.matches(profile)]


def load_departments(path: Path | None = None) -> list[str]:
    path = path or CATALOG_DIR / "departments.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    depts = data.get("departments") if isinstance(data, dict) else None
    if not depts or not all(isinstance(d, str) and d.strip() for d in depts):
        raise CatalogError(f"{path.name}: departments 必須是非空字串清單")
    if len(set(depts)) != len(depts):
        dup = sorted({d for d in depts if depts.count(d) > 1})
        raise CatalogError(f"{path.name}: 系所名稱重複：{dup}")
    if depts[-1] != OTHER_DEPARTMENT:
        raise CatalogError(f"{path.name}: 最後一項必須是「{OTHER_DEPARTMENT}」")
    return depts
