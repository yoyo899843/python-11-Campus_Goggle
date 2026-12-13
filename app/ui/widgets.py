"""共用元件：帶捲軸的唯讀文字區，以及右側的事項詳情面板。"""
import tkinter as tk
from tkinter import ttk

from app import i18n
from app.models import ServiceEntry
from app.ui import theme


class ReadonlyText(ttk.Frame):
    """唯讀 Text 加捲軸，放在圓角卡片裡。

    不用 ScrolledText：它內建的 tk 捲軸不吃主題色，深色模式會是一條亮白。
    """

    def __init__(self, parent: tk.Misc, **text_options):
        # padding 讓方形的 Text 不蓋到卡片圓角
        super().__init__(parent, style="Card.TFrame", padding=theme.px(parent, 6))
        pad = theme.px(parent, 8)
        # width/height=1：實際大小交給版面分配，避免 Text 預設的 80x24 撐開視窗
        self.text = tk.Text(self, wrap="char", state="disabled", width=1, height=1, borderwidth=0,
                            highlightthickness=0, padx=pad, pady=pad, cursor="arrow", **text_options)
        scroll = ttk.Scrollbar(self, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)

    def apply_palette(self, p: dict[str, str]) -> None:
        self.text.configure(bg=p["surface"], fg=p["fg"], insertbackground=p["fg"],
                            selectbackground=p["select"], selectforeground=p["fg"])


class DetailPanel(ttk.Frame):
    """目前事項：名稱、系統、事前準備、步驟、注意事項、聯絡單位與官方連結按鈕。"""

    def __init__(self, parent: tk.Misc, on_open):
        super().__init__(parent)
        self.box = ReadonlyText(self)
        self.lang = i18n.DEFAULT_LANG
        self.open_btn = ttk.Button(self, text=i18n.t(self.lang, "open_link"), style="Accent.TButton",
                                   command=on_open, state="disabled")
        self.open_btn.pack(side="bottom", fill="x", pady=(theme.px(self, 8), 0))
        self.box.pack(side="top", fill="both", expand=True)
        self.entry: ServiceEntry | None = None

    def apply_palette(self, p: dict[str, str], family: str, size: int) -> None:
        self.box.apply_palette(p)
        t = self.box.text
        gap, indent = theme.px(self, 4), theme.px(self, 18)
        t.configure(font=(family, size), spacing2=gap)
        t.tag_configure("title", font=(family, size + 4, "bold"), spacing3=gap)
        t.tag_configure("muted", foreground=p["muted"])
        t.tag_configure("warn", foreground=p["warn"], spacing1=gap * 2)
        t.tag_configure("heading", font=(family, size, "bold"), spacing1=gap * 4, spacing3=gap)
        t.tag_configure("item", lmargin2=indent, spacing3=gap)

    def set_language(self, lang: str) -> None:
        self.lang = lang
        self.open_btn.configure(text=i18n.t(lang, "open_link"))
        self.box.text.configure(wrap="char" if lang == "zh" else "word")
        self.show(self.entry)

    def show(self, entry: ServiceEntry | None) -> None:
        """entry 一律傳中文原始條目，這裡依目前語言顯示。"""
        self.entry = entry
        t = self.box.text
        t.configure(state="normal")
        t.delete("1.0", "end")
        if entry is None:
            t.insert("end", i18n.t(self.lang, "detail_title") + "\n", "title")
            t.insert("end", i18n.t(self.lang, "detail_empty"), "muted")
        else:
            self._render(t, i18n.localize(entry, self.lang), self.lang)
        t.configure(state="disabled")
        t.yview_moveto(0)
        self.open_btn.configure(state="normal" if entry else "disabled")

    @staticmethod
    def _render(t: tk.Text, e: ServiceEntry, lang: str) -> None:
        t.insert("end", f"{e.name}\n", "title")
        t.insert("end", f"{e.system}\n", "muted")
        if not e.verified:
            t.insert("end", i18n.t(lang, "unverified") + "\n", "warn")
        if lang != i18n.DEFAULT_LANG:
            t.insert("end", i18n.t(lang, "translated") + "\n", "muted")

        def section(title: str, lines: list[str], numbered: bool = False) -> None:
            if not lines:
                return
            t.insert("end", f"{title}\n", "heading")
            for i, line in enumerate(lines, 1):
                t.insert("end", f"{f'{i}.' if numbered else '•'} {line}\n", "item")

        section(i18n.t(lang, "prerequisites"), e.prerequisites)
        section(i18n.t(lang, "steps"), e.steps, numbered=True)
        section(i18n.t(lang, "notes"), e.notes)
        c = e.contact
        if c:
            section(i18n.t(lang, "contact"), [x for x in (c.unit, c.phone, c.email) if x])
