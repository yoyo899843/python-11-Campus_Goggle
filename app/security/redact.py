"""個資與密碼遮蔽：文字送進模型或寫入紀錄前先經過這裡。

只處理格式固定的資料（Email、身分證／居留證號、卡號、電話、學號等長數字），
以及接在「密碼」「password」「mật khẩu」「kata sandi」後面的字串。
姓名、地址這類沒有固定格式的內容無法用規則辨認，不在遮蔽範圍內。
"""
import re
import unicodedata

# 全形英數與常見符號轉半形，否則「０９１２…」會漏掉
_HALF = {c: c - 0xFEE0 for c in range(0xFF01, 0xFF5F) if chr(c - 0xFEE0).isalnum() or chr(c - 0xFEE0) in "@._-+#"}

# 中文字在 regex 裡也算 \w，\b 擋不住「學號113…」，改用英數的前後查找
_START = r"(?<![A-Za-z0-9])"
_END = r"(?![A-Za-z0-9])"

# 保留「密碼是」等前綴，只換掉後面的值。「密碼忘了」「密碼是什麼」不受影響
_KEY = (r"(?:密碼|密码|password|passwd|pwd|mật khẩu|mat khau|kata sandi|sandi)"
        r"(?:\s+(?:của (?:tôi|em|mình)|saya))?")
_PASSWORDS = [
    # 有「是／：／=」時，後面的英數符號一律視為密碼
    re.compile(rf"({_KEY}\s*(?:是|為|[:=：]|là(?![^\W\d_])|adalah(?![A-Za-z]))\s*)[!-~]+", re.IGNORECASE),
    # 沒有連接詞或只有 is 時，要含數字才算，避免誤遮 "password is wrong"
    re.compile(rf"({_KEY}\s*(?:(?:is|là|adalah)\s+)?)(?=[!-~]*\d)[!-~]{{4,}}", re.IGNORECASE),
]

# 順序有意義：先處理較具體的格式，避免被後面的長數字規則吃掉一部分
_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("[Email]", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")),
    # 學號帳號「s + 9 碼」和身分證格式相同；小寫 s 開頭視為帳號
    ("[學號]", re.compile(_START + r"s1\d{8}" + _END)),
    # 身分證與新式居留證：1 英文 + 9 數字；舊式居留證：2 英文 + 8 數字
    ("[身分證號]", re.compile(_START + r"(?:[A-Za-z][1289]\d{8}|[A-Za-z]{2}\d{8})" + _END)),
    ("[卡號]", re.compile(_START + r"\d{4}(?:[ -]?\d{4}){2}[ -]?\d{1,7}" + _END)),
    ("[電話]", re.compile(r"(?<![A-Za-z0-9+])(?:\+886[ -]?9|09)\d{2}[ -]?\d{3}[ -]?\d{3}" + _END)),
    # 市話：區碼 02–08，可帶括號
    ("[電話]", re.compile(_START + r"(?:\(0[2-8]\d?\)|0[2-8]\d?[ -])[ ]?\d{3,4}[ -]?\d{3,4}" + _END)),
    ("[電話]", re.compile(_START + r"0[2-8]\d{7,8}" + _END)),
    # 學號（8–9 碼，帳號常加 s 前綴）；更長的數字也一併遮掉
    ("[學號]", re.compile(_START + r"[sS]?\d{8,9}" + _END)),
    ("[號碼]", re.compile(_START + r"\d{10,}" + _END)),
]


def redact(text: str) -> str:
    text = unicodedata.normalize("NFC", text).translate(_HALF)  # 越南文可能是分解形式
    for pattern in _PASSWORDS:  # 密碼先處理，內含的數字才不會被其他規則拆開
        text = pattern.sub(r"\1[密碼]", text)
    for label, pattern in _RULES:
        text = pattern.sub(label, text)
    return text
