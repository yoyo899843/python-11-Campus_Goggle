"""AI 模型設定：內容來自 .env，儲存時寫回 .env。"""
import os
import tkinter as tk
from tkinter import ttk

from app import config, i18n
from app.env_file import save_env
from app.ui import theme

# 選單顯示文字的鍵 → LLM_PROVIDERS 的值；空字串 = 不用 AI
PROVIDER_CHOICES = [
    ("order_azure_first", "azure,ollama"),
    ("order_ollama_first", "ollama,azure"),
    ("order_ollama", "ollama"),
    ("order_azure", "azure"),
    ("order_none", ""),
]
# (環境變數, 標籤鍵)
AZURE_FIELDS = [
    ("AZURE_OPENAI_ENDPOINT", "field_endpoint"),
    ("AZURE_OPENAI_API_KEY", "field_api_key"),
    ("AZURE_OPENAI_CHAT_DEPLOYMENT", "field_deployment"),
    ("AZURE_OPENAI_INTENT_DEPLOYMENT", "field_intent_deployment"),
    ("AZURE_OPENAI_API_VERSION", "field_api_version"),
]
OLLAMA_FIELDS = [
    ("OLLAMA_BASE_URL", "field_url"),
    ("OLLAMA_CHAT_MODEL", "field_model"),
    ("OLLAMA_INTENT_MODEL", "field_intent_model"),
]
SECRET = "AZURE_OPENAI_API_KEY"


def _current(name: str) -> str:
    value = os.getenv(name, "")
    return "" if "<your-resource>" in value else value  # 範例檔的佔位文字視為未填


class AISettingsDialog(tk.Toplevel):
    """modal 對話框；有儲存時 .saved 為 True。"""

    def __init__(self, parent: tk.Misc, lang: str = i18n.DEFAULT_LANG, theme_name: str = "light"):
        super().__init__(parent)
        self.lang = lang
        self.saved = False
        self.resizable(False, False)
        self.title(self._t("ai_title"))
        self.configure(bg=ttk.Style(parent).lookup("TFrame", "background"))

        def px(n: int) -> int:
            return theme.px(parent, n)

        frm = ttk.Frame(self, padding=px(20))
        frm.grid()
        row = 0

        def add(widget: tk.Widget, label: str | None = None, pady: int = 3) -> None:
            nonlocal row
            if label is None:
                widget.grid(row=row, column=0, columnspan=2, sticky="w", pady=px(pady))
            else:
                ttk.Label(frm, text=label).grid(row=row, column=0, sticky="w", pady=px(pady))
                widget.grid(row=row, column=1, sticky="ew", pady=px(pady), padx=(px(12), 0))
            row += 1

        try:
            order = ",".join(config.load_provider_order())
        except config.ConfigError:
            order = "azure,ollama"
        self.values = [value for _, value in PROVIDER_CHOICES]
        self.provider = ttk.Combobox(frm, state="readonly", width=42,
                                     values=[self._t(key) for key, _ in PROVIDER_CHOICES])
        self.provider.current(self.values.index(order) if order in self.values else 0)
        add(self.provider, self._t("field_provider"))

        self.entries: dict[str, ttk.Entry] = {}
        for title, fields in (("Azure OpenAI", AZURE_FIELDS), ("Ollama", OLLAMA_FIELDS)):
            add(ttk.Label(frm, text=title, style="Title.TLabel"), pady=6)
            for name, key in fields:
                entry = ttk.Entry(frm, width=44, font="TkTextFont", show="•" if name == SECRET else "")
                entry.insert(0, _current(name))
                self.entries[name] = entry
                add(entry, self._t(key))
                if name == SECRET:
                    self.show_key = tk.BooleanVar(self, False)
                    toggle = ttk.Checkbutton(frm, text=self._t("show_key"), variable=self.show_key,
                                             command=self._toggle_key)
                    toggle.grid(row=row, column=1, sticky="w", padx=(px(12), 0))
                    row += 1

        add(ttk.Label(frm, text=self._t("env_hint"), style="Muted.TLabel", wraplength=px(480)), pady=8)
        self.error = ttk.Label(frm, style="Muted.TLabel", wraplength=px(480))
        add(self.error, pady=0)

        btns = ttk.Frame(frm)
        btns.grid(row=row, column=0, columnspan=2, pady=(px(12), 0), sticky="e")
        ttk.Button(btns, text=self._t("cancel"), command=self.destroy).pack(side="right", padx=(px(8), 0))
        ttk.Button(btns, text=self._t("save"), style="Accent.TButton", command=self._save).pack(side="right")

        self.bind("<Return>", lambda _e: self._save())
        self.bind("<Escape>", lambda _e: self.destroy())
        self.transient(parent)
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_reqwidth()) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_reqheight()) // 3
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        theme.set_title_bar(self, theme_name)
        self.wait_visibility()
        self.grab_set()

    def _t(self, key: str) -> str:
        return i18n.t(self.lang, key)

    def _toggle_key(self) -> None:
        self.entries[SECRET].config(show="" if self.show_key.get() else "•")

    def _save(self) -> None:
        updates = {name: entry.get().strip() for name, entry in self.entries.items()}
        updates["LLM_PROVIDERS"] = self.values[self.provider.current()]
        endpoint, url = updates["AZURE_OPENAI_ENDPOINT"], updates["OLLAMA_BASE_URL"]
        # Azure 的請求帶金鑰，不允許明文連線
        if endpoint and not endpoint.startswith("https://"):
            self.error.config(text=self._t("bad_endpoint"))
            return
        if url and not url.startswith(("http://", "https://")):
            self.error.config(text=self._t("bad_url"))
            return
        try:
            save_env(config.ENV_PATH, updates, template=config.ROOT / ".env.example")
        except OSError as e:
            self.error.config(text=i18n.t(self.lang, "save_failed", error=e.__class__.__name__))
            return
        self.saved = True
        self.destroy()
