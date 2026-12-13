"""使用者背景（F0）：系所、年級、語言。"""
from enum import Enum

from pydantic import BaseModel


class Grade(str, Enum):
    FRESHMAN = "大一"
    SOPHOMORE = "大二"
    JUNIOR = "大三"
    SENIOR = "大四"
    MASTER_1 = "碩一"
    MASTER_2 = "碩二"
    PHD = "博士班"
    OTHER = "其他／不確定"


OTHER_DEPARTMENT = "其他／不確定"


class UserProfile(BaseModel):
    department: str = OTHER_DEPARTMENT
    grade: Grade = Grade.OTHER
    language: str = "zh"  # "zh" | "en" | "vi" | "id"
