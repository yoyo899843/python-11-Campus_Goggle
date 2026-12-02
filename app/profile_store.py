"""使用者背景（F0）的本機儲存：data/profile.json。"""
import json

from app.config import DATA_DIR
from app.models import UserProfile

PROFILE_PATH = DATA_DIR / "profile.json"


def load_profile() -> UserProfile | None:
    """回傳已儲存的背景；從未設定或檔案損毀時回傳 None（視為首次使用）。"""
    try:
        return UserProfile.model_validate(json.loads(PROFILE_PATH.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return None


def save_profile(profile: UserProfile) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    PROFILE_PATH.write_text(profile.model_dump_json(indent=2), encoding="utf-8")


def clear_profile() -> None:
    PROFILE_PATH.unlink(missing_ok=True)
