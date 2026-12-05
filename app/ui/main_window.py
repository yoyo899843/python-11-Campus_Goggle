"""主視窗：左側對話、右側事項詳情、下方輸入列。"""
import queue
import threading
import tkinter as tk
import webbrowser
from tkinter import ttk

from app import profile_store
from app.ai import AIService, Understanding, default_service
from app.catalog import load_catalog, load_departments
from app.models import OTHER_DEPARTMENT, ServiceEntry, UserProfile
from app.ui import theme
from app.ui.setup_dialog import SetupDialog
from app.ui.widgets import DetailPanel, ReadonlyText

POLL_MS = 100
BUSY_MS = 400
EXAMPLES = ["我要請假", "我想加入社團", "宿舍網路被鎖了"]


class MainWindow:
    SOURCE_LABEL = {"azure": "Azure OpenAI", "ollama": "Ollama", "keyword": "關鍵字比對"}

    def __init__(self, root: tk.Tk, ai: AIService | None = None, profile: UserProfile | None = None):
        self.root = root
        root.title("校園服務 AI 總機")
        width = min(theme.px(root, 960), root.winfo_screenwidth() - 40)
        height = min(theme.px(root, 640), root.winfo_screenheight() - 80)
        root.geometry(f"{width}x{height}")
        root.minsize(min(theme.px(root, 760), width), min(theme.px(root, 480), height))

        self.ai = ai or default_service()
        self.entries = load_catalog()
        self.departments = load_departments()
        # 傳入 profile（示範模式）時不讀本機設定，也就不會彈出首次設定視窗
        self.profile: UserProfile | None = profile or profile_store.load_profile()
        self.current_entry: ServiceEntry | None = None
        self.busy = False  # 一次只處理一個提問，避免結果交錯
        self._busy_ticks = 0
        self._links = 0
        self._bubbles: list[ttk.Label] = []
        # 背景執行緒 → 主執行緒的結果佇列（tkinter 元件只能在主執行緒操作）
        self.results: queue.Queue = queue.Queue()

        self.theme_name = theme.initial_theme()
        theme.setup_fonts(root)
        self._build()
        self._apply_theme()
        self._set_entry(None)
        self.root.after(POLL_MS, self._poll)
        # 等主視窗實際顯示完成再彈出設定視窗，否則焦點與前景順序會錯亂
        self.root.after(200, self._first_run)

    # ---- 版面 ----
    def _build(self) -> None:
        def px(n: int) -> int:
            return theme.px(self.root, n)

        top = ttk.Frame(self.root, padding=(px(16), px(12), px(16), 0))
        top.pack(fill="x")
        titles = ttk.Frame(top)
        titles.pack(side="left")
        ttk.Label(titles, text="校園服務 AI 總機", style="Title.TLabel").pack(anchor="w")
        self.profile_label = ttk.Label(titles, style="Muted.TLabel")
        self.profile_label.pack(anchor="w")
        ttk.Button(top, text="設定", command=self._open_setup).pack(side="right")
        self.theme_btn = ttk.Button(top, command=self._toggle_theme)
        self.theme_btn.pack(side="right", padx=(0, px(8)))

        # 輸入列要先 pack（side=bottom），視窗縮小時才不會被擠出畫面
        bottom = ttk.Frame(self.root, padding=(px(16), 0, px(16), px(14)))
        bottom.pack(side="bottom", fill="x")
        self.input = ttk.Entry(bottom, font="TkTextFont")
        self.input.pack(side="left", fill="x", expand=True)
        self.input.bind("<Return>", lambda _e: self._send())
        self.send_btn = ttk.Button(bottom, text="送出", style="Accent.TButton", command=self._send)
        self.send_btn.pack(side="left", fill="y", padx=(px(8), 0))

        assist = ttk.Frame(self.root, padding=(px(16), 0, px(16), px(8)))
        assist.pack(side="bottom", fill="x")
        self.examples = ttk.Frame(assist)
        self.examples.pack(side="left")
        ttk.Label(self.examples, text="試試看：", style="Muted.TLabel").pack(side="left")
        for text in EXAMPLES:
            ttk.Button(self.examples, text=text, style="Chip.TButton",
                       command=lambda t=text: self._ask(t)).pack(side="left", padx=(0, px(6)))
        self.status = ttk.Label(assist, style="Muted.TLabel")
        self.status.pack(side="right")

        body = ttk.Frame(self.root, padding=(px(16), px(12), px(16), px(8)))
        body.pack(fill="both", expand=True)
        body.rowconfigure(0, weight=1)
        body.columnconfigure(0, weight=3, uniform="col")
        body.columnconfigure(1, weight=2, uniform="col")
        self.chat_box = ReadonlyText(body)
        self.chat = self.chat_box.text
        self.chat_box.grid(row=0, column=0, sticky="nsew", padx=(0, px(12)))
        self.chat.bind("<Configure>", self._rewrap_bubbles)
        self.detail = DetailPanel(body, on_open=self._open_link)
        self.detail.grid(row=0, column=1, sticky="nsew")
        self.open_btn = self.detail.open_btn

        self._refresh_profile_label()

    # ---- 主題 ----
    def _apply_theme(self) -> None:
        p = theme.apply_theme(self.root, self.theme_name)
        self.palette = p
        family, size = theme.setup_fonts(self.root)
        self.chat_box.apply_palette(p)
        self.detail.apply_palette(p, family, size)

        def px(n: int) -> int:
            return theme.px(self.root, n)

        chat = self.chat
        chat.configure(font=(family, size + 1), spacing2=px(4))
        chat.tag_configure("user", justify="right", spacing3=px(12))
        ttk.Style(self.root).configure("Bubble.TLabel", font=(family, size + 1))
        chat.tag_configure("bot", foreground=p["fg"], rmargin=px(40))
        chat.tag_configure("hint", foreground=p["muted"])
        chat.tag_configure("meta", foreground=p["muted"], font=(family, size - 1))
        chat.tag_configure("link", foreground=p["accent"], underline=True)
        chat.tag_configure("gap", font=(family, size - 3))
        self.theme_btn.config(text="淺色模式" if self.theme_name == "dark" else "深色模式")

    def _toggle_theme(self) -> None:
        self.theme_name = "light" if self.theme_name == "dark" else "dark"
        theme.save_theme(self.theme_name)
        self._apply_theme()

    # ---- 使用者背景 ----
    def _focus_input(self) -> None:
        """把視窗帶到最前並讓輸入框取得鍵盤焦點（macOS 上 focus_set 不夠）。"""
        self.root.deiconify()
        self.root.lift()
        self.root.attributes("-topmost", True)  # 暫時置頂以搶回前景，隨即取消
        self.root.after(100, lambda: self.root.attributes("-topmost", False))
        self.root.focus_force()
        self.input.focus_force()

    def _first_run(self) -> None:
        self._focus_input()
        if self.profile is None:
            self._open_setup()
        self._say("您好，請描述您想辦的事，例如「我要請假」。", "bot")
        self._focus_input()

    def _open_setup(self) -> None:
        dlg = SetupDialog(self.root, self.departments, self.profile, self.theme_name)
        self.root.wait_window(dlg)
        if dlg.result is not None:
            self.profile = dlg.result
            profile_store.save_profile(self.profile)
            self._refresh_profile_label()
        elif self.profile is None:
            self._say("尚未設定系所與年級，將以通用規定回答；可隨時按「設定」補充。", "hint")
        self._focus_input()  # 對話框關閉後把焦點還給輸入框

    def _refresh_profile_label(self) -> None:
        p = self.profile
        if p is None or p.department == OTHER_DEPARTMENT and p.grade.value == "其他／不確定":
            self.profile_label.config(text="背景：未設定")
        else:
            self.profile_label.config(text=f"背景：{p.department}　{p.grade.value}")

    # ---- 對話 ----
    def _write(self, *chunks: tuple[str, str | tuple[str, ...]]) -> None:
        """把多段 (文字, 標籤) 接在對話末尾。"""
        self.chat.config(state="normal")
        for text, tags in chunks:
            self.chat.insert("end", text, tags)
        self.chat.config(state="disabled")
        self.chat.see("end")

    def _say(self, text: str, tag: str) -> None:
        self._write((text, tag), ("\n", tag), ("\n", "gap"))

    def _say_user(self, text: str) -> None:
        # Text 的標籤底色只能是方的，圓角泡泡要用嵌入的 Label
        bubble = ttk.Label(self.chat, text=text, style="Bubble.TLabel", wraplength=self._wrap_width())
        # 滑鼠停在泡泡上時，滾輪事件仍交給對話區
        bubble.bind("<MouseWheel>", lambda e: self.chat.event_generate("<MouseWheel>", delta=e.delta))
        self._bubbles.append(bubble)
        self.chat.config(state="normal")
        start = self.chat.index("end-1c")
        self.chat.window_create("end", window=bubble)
        self.chat.insert("end", "\n")
        self.chat.tag_add("user", start, "end-1c")
        self.chat.config(state="disabled")
        self.chat.update_idletasks()  # 泡泡量好尺寸後捲動位置才正確
        self.chat.see("end")

    def _wrap_width(self) -> int:
        return max(int(self.chat.winfo_width() * 0.7), theme.px(self.root, 200))

    def _rewrap_bubbles(self, _event=None) -> None:
        width = self._wrap_width()
        for bubble in self._bubbles:
            bubble.configure(wraplength=width)

    def _ask(self, text: str) -> None:
        if self.busy:
            return
        self.input.delete(0, "end")
        self.input.insert(0, text)
        self._send()

    def _send(self) -> None:
        text = self.input.get().strip()
        if not text or self.busy:
            return
        self.input.delete(0, "end")
        self.examples.pack_forget()
        self._say_user(text)
        self._set_busy(True)
        profile = self.profile or UserProfile()
        # 之後接 Azure OpenAI 時沿用同一模式：工作放背景執行緒，結果丟回佇列
        threading.Thread(target=self._work, args=(text, profile), daemon=True).start()

    def _set_busy(self, busy: bool) -> None:
        self.busy = busy
        self.send_btn.config(state="disabled" if busy else "normal")
        self._busy_ticks = 0
        if busy:
            self._animate_busy()
        else:
            self.status.config(text="")

    def _animate_busy(self) -> None:
        if not self.busy:
            return
        self.status.config(text="查詢中" + "．" * (self._busy_ticks % 3 + 1))
        tick = self._busy_ticks = self._busy_ticks + 1
        # 只有目前這一輪的計時器會續排；上一輪殘留的回呼在此結束
        self.root.after(BUSY_MS, lambda: tick == self._busy_ticks and self._animate_busy())

    def _work(self, text: str, profile: UserProfile) -> None:
        # AI 呼叫（含備援）可能耗時數秒，必須在背景執行緒；結果丟回佇列給主執行緒
        try:
            self.results.put(self.ai.understand(text, profile, self.entries))
        except Exception as e:  # noqa: BLE001 — 沒接住的話介面會永遠停在「查詢中」
            self.results.put(e)

    def _poll(self) -> None:
        try:
            while True:
                result = self.results.get_nowait()
                self._set_busy(False)
                if isinstance(result, Exception):
                    self._say(f"查詢時發生錯誤（{result.__class__.__name__}），請再試一次。", "hint")
                else:
                    self._show(result)
        except queue.Empty:
            pass
        self.root.after(POLL_MS, self._poll)

    def _show(self, u: Understanding) -> None:
        note = f"判斷來源：{self.SOURCE_LABEL.get(u.source, u.source)}"
        if u.degraded:
            note = "AI 目前無法使用，已改用關鍵字比對"
        self._set_entry(u.entry)
        if u.entry is None:
            msg = u.clarifying_question or "未找到明確對應的服務。可以換個說法描述，或再多說明一點需求。"
            self._write((f"{msg}\n", "bot"))
            self._write_links("你是不是要找：", u.alternatives)
        else:
            best = u.entry
            self._write((f"建議使用：{best.name}（{best.system}）\n", "bot"))
            if not best.verified:
                self._write(("※ 此條目尚未經人工驗證，請以官方頁面為準。\n", "hint"))
            self._write_links("你也可能想問：", u.alternatives)
        self._write((f"{note}\n", "meta"), ("\n", "gap"))

    def _write_links(self, label: str, entries: list[ServiceEntry]) -> None:
        """一行可點的事項名稱；沒有候選時不輸出。"""
        if not entries:
            return
        self._write((label, "bot"))
        for i, entry in enumerate(entries):
            if i:
                self._write(("、", "bot"))
            self._write((entry.name, ("link", self._link_tag(entry))))
        self._write(("\n", "bot"))

    def _link_tag(self, entry: ServiceEntry) -> str:
        """建立一個點了會在右側顯示該事項的標籤。"""
        self._links += 1
        tag = f"link{self._links}"
        self.chat.tag_bind(tag, "<Button-1>", lambda _e: self._set_entry(entry))
        self.chat.tag_bind(tag, "<Enter>", lambda _e: self.chat.config(cursor="hand2"))
        self.chat.tag_bind(tag, "<Leave>", lambda _e: self.chat.config(cursor="arrow"))
        return tag

    # ---- 事項詳情與連結 ----
    def _set_entry(self, entry: ServiceEntry | None) -> None:
        self.current_entry = entry
        self.detail.show(entry)

    def _open_link(self) -> None:
        if self.current_entry:
            webbrowser.open(str(self.current_entry.entry_url))
