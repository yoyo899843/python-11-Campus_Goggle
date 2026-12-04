"""示範模式：自動逐字輸入並送出示範句，方便截圖或錄影。python main.py --demo"""
from app.models import Grade, UserProfile

DEMO_PROFILE = UserProfile(department="資訊工程學系", grade=Grade.FRESHMAN)
# 皆為實測過的句子：正常說法、間接說法、英文、非校園服務
DEMO_SENTENCES = ["我要請假", "我肚子痛不想去上課", "I want to join a club", "今天天氣如何"]


def run_demo(win, sentences=DEMO_SENTENCES, start_ms=1500, type_ms=120, pause_ms=6000) -> None:
    """依序在輸入框逐字打出句子並送出；每句之間停 pause_ms 讓畫面可截圖。"""
    after = win.root.after

    def next_sentence(i: int) -> None:
        if i < len(sentences):
            type_char(i, 0)

    def type_char(i: int, n: int) -> None:
        text = sentences[i]
        win.input.delete(0, "end")
        win.input.insert(0, text[:n])
        if n < len(text):
            after(type_ms, type_char, i, n + 1)
        else:
            after(500, submit, i)

    def submit(i: int) -> None:
        win._send()
        wait_reply(i)

    def wait_reply(i: int) -> None:
        # 回覆出來後才開始計停留時間，否則慢的模型會讓下一句被忽略
        if win.busy:
            after(200, wait_reply, i)
        else:
            after(pause_ms, next_sentence, i + 1)

    after(start_ms, next_sentence, 0)
