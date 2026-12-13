""".env 的讀取與儲存。

啟動時讀進環境變數；設定視窗修改後寫回同一個檔案，只換掉有改的那幾行，
註解與其他變數保留。檔案含 API 金鑰，不進版本控制，寫入時限定只有本人可讀。
"""
import os
import re
import tempfile
from pathlib import Path

from dotenv import dotenv_values


def load_env(path: Path) -> None:
    """以 .env 為準；但 .env 裡留空的項目不蓋掉系統已經設好的環境變數。"""
    # 不做 ${...} 展開：金鑰裡的字元要原樣讀回來
    for key, value in dotenv_values(path, encoding="utf-8-sig", interpolate=False).items():
        if value is not None and (value or key not in os.environ):
            os.environ[key] = value


def _quote(value: str) -> str:
    # 一般的網址、模型名稱、金鑰不加引號；含空白、#、$ 等才用單引號，避免被解讀
    if re.fullmatch(r"[A-Za-z0-9_\-./:,=+<>@%?&]*", value):
        return value
    escaped = value.replace("\\", "\\\\").replace("'", "\\'")
    return f"'{escaped}'"


def save_env(path: Path, updates: dict[str, str], template: Path | None = None) -> None:
    """寫入 updates 並同步到目前的環境變數。path 不存在時以 template 為底。"""
    # 換行會變成另一個變數，一律去掉
    updates = {k: v.replace("\r", "").replace("\n", "").strip() for k, v in updates.items()}
    source = path if path.exists() else template
    lines = source.read_text(encoding="utf-8-sig").splitlines() if source and source.exists() else []

    written: set[str] = set()
    for i, line in enumerate(lines):
        match = re.match(r"\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=", line)
        if match and match[1] in updates:
            lines[i] = f"{match[1]}={_quote(updates[match[1]])}"
            written.add(match[1])
    lines += [f"{k}={_quote(v)}" for k, v in updates.items() if k not in written]

    # 先寫暫存檔再取代，寫到一半中斷也不會弄壞原本的設定
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".env-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:  # mkstemp 建立的檔案權限是 600
            f.write("\n".join(lines) + "\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    os.environ.update(updates)
