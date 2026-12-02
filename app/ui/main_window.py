"""主視窗：對話區、步驟清單、輸入框。初版不含 AI，使用關鍵字檢索。"""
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

POLL_MS = 100


class MainWindow:
    def __init__(self, root: tk.Tk, ai: AIService | None = None, profile: UserProfile | None = None):
        self.root = root
        root.title("校園服務 AI 總機")
        root.geometry("820x600")

        self.ai = ai or default_service()
        self.entries = load_catalog()
        self.departments = load_departments()
        # 傳入 profile（示範模式）時不讀本機設定，也就不會彈出首次設定視窗
        self.profile: UserProfile | None = profile or profile_store.load_profile()
        self.current_entry: ServiceEntry | None = None
        # 背景執行緒 → 主執行緒的結果佇列（tkinter 元件只能在主執行緒操作）
        self.results: queue.Queue = queue.Queue()

        self.theme_name = theme.initial_theme()
        self._build()
        self._apply_theme()
        self.root.after(POLL_MS, self._poll)
        # 等主視窗實際顯示完成再彈出設定視窗，否則焦點與前景順序會錯亂
        self.root.after(200, self._first_run)

    # ---- 版面 ----
    def _build(self) -> None:
        top = ttk.Frame(self.root, padding=(8, 8, 8, 0))
        top.pack(fill="x")
        self.profile_label = ttk.Label(top)
        self.profile_label.pack(side="left")
        ttk.Button(top, text="設定", command=self._open_setup).pack(side="right")
        self.theme_btn = ttk.Button(top, command=self._toggle_theme)
        self.theme_btn.pack(side="right", padx=(0, 8))

        body = ttk.PanedWindow(self.root, orient="vertical")
        body.pack(fill="both", expand=True, padx=8, pady=8)

        # 不用 ScrolledText：它內建的 tk 捲軸不吃主題色，深色模式會是一條亮白
        chat_box = ttk.Frame(body)
        self.chat = tk.Text(chat_box, wrap="word", state="disabled", height=14)
        scroll = ttk.Scrollbar(chat_box, orient="vertical", command=self.chat.yview)
        self.chat.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.chat.pack(side="left", fill="both", expand=True)
        body.add(chat_box, weight=3)

        steps = ttk.Frame(body)
        self.tree = ttk.Treeview(steps, columns=("step",), show="headings", height=6)
        self.tree.heading("step", text="步驟")
        self.tree.column("step", anchor="w")
        self.tree.pack(side="top", fill="both", expand=True)
        self.open_btn = ttk.Button(steps, text="開啟官方連結", command=self._open_link, state="disabled")
        self.open_btn.pack(side="bottom", anchor="e", pady=(4, 0))
        body.add(steps, weight=1)

        bottom = ttk.Frame(self.root, padding=(8, 0, 8, 8))
        bottom.pack(fill="x")
        self.input = ttk.Entry(bottom)
        self.input.pack(side="left", fill="x", expand=True)
        self.input.bind("<Return>", lambda _e: self._send())
        ttk.Button(bottom, text="送出", command=self._send).pack(side="left", padx=(8, 0))

        self._refresh_profile_label()

    # ---- 主題 ----
    def _apply_theme(self) -> None:
        p = theme.apply_theme(self.root, self.theme_name)
        self.palette = p
        self.chat.config(bg=p["surface"], fg=p["fg"], insertbackground=p["fg"],
                         selectbackground=p["select"], selectforeground=p["fg"],
                         highlightbackground=p["border"], highlightcolor=p["border"])
        self.chat.tag_configure("user", foreground=p["accent"])
        self.chat.tag_configure("bot", foreground=p["fg"])
        self.chat.tag_configure("hint", foreground=p["muted"])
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
        dlg = SetupDialog(self.root, self.departments, self.profile)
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
    def _say(self, text: str, tag: str) -> None:
        self.chat.config(state="normal")
        self.chat.insert("end", text + "\n\n", tag)
        self.chat.config(state="disabled")
        self.chat.see("end")

    def _send(self) -> None:
        text = self.input.get().strip()
        if not text:
            return
        self.input.delete(0, "end")
        self._say(f"你：{text}", "user")
        profile = self.profile or UserProfile()
        # 之後接 Azure OpenAI 時沿用同一模式：工作放背景執行緒，結果丟回佇列
        threading.Thread(target=self._work, args=(text, profile), daemon=True).start()

    def _work(self, text: str, profile: UserProfile) -> None:
        # AI 呼叫（含備援）可能耗時數秒，必須在背景執行緒；結果丟回佇列給主執行緒
        self.results.put(self.ai.understand(text, profile, self.entries))

    def _poll(self) -> None:
        try:
            while True:
                self._show(self.results.get_nowait())
        except queue.Empty:
            pass
        self.root.after(POLL_MS, self._poll)

    SOURCE_LABEL = {"azure": "Azure OpenAI", "ollama": "Ollama", "keyword": "關鍵字比對"}

    def _show(self, u: Understanding) -> None:
        note = f"（判斷來源：{self.SOURCE_LABEL.get(u.source, u.source)}）"
        if u.degraded:
            note = "（AI 目前無法使用，已改用關鍵字比對）"
        if u.entry is None:
            self._set_entry(None)
            msg = u.clarifying_question or "未找到明確對應的服務。可以換個說法描述，或再多說明一點需求。"
            self._say(f"{msg}\n{note}", "bot")
            return
        best = u.entry
        self._set_entry(best)
        lines = [f"建議使用：{best.name}（{best.system}）"]
        if not best.verified:
            lines.append("※ 此條目尚未經人工驗證，請以官方頁面為準。")
        if u.alternatives:
            lines.append("你也可能想問：" + "、".join(e.name for e in u.alternatives))
        lines.append(note)
        self._say("\n".join(lines), "bot")

    # ---- 步驟與連結 ----
    def _set_entry(self, entry: ServiceEntry | None) -> None:
        self.current_entry = entry
        self.tree.delete(*self.tree.get_children())
        if entry:
            for i, s in enumerate(entry.steps, 1):
                self.tree.insert("", "end", values=(f"{i}. {s}",))
        self.open_btn.config(state="normal" if entry else "disabled")

    def _open_link(self) -> None:
        if self.current_entry:
            webbrowser.open(str(self.current_entry.entry_url))
