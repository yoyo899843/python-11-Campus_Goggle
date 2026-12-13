"""首次設定（F0）：系所與年級。"""
import tkinter as tk
from tkinter import ttk

from app import i18n
from app.models import OTHER_DEPARTMENT, Grade, UserProfile
from app.ui import theme
from app.ui.ai_settings_dialog import AISettingsDialog


class SetupDialog(tk.Toplevel):
    """modal 對話框；關閉後以 .result 取得 UserProfile，略過則為 None。"""

    def __init__(self, parent: tk.Misc, departments: list[str], current: UserProfile | None = None,
                 theme_name: str = "light", language: str = i18n.DEFAULT_LANG):
        super().__init__(parent)
        self.resizable(False, False)
        self.result: UserProfile | None = None
        self.language = language  # 即使按略過，主視窗也會讀這個值
        self.theme_name = theme_name
        self.ai_saved = False  # AI 設定另外儲存，按略過也有效
        self.departments = departments
        self.grades = list(Grade)
        self.configure(bg=ttk.Style(parent).lookup("TFrame", "background"))

        def px(n: int) -> int:
            return theme.px(parent, n)

        current = current or UserProfile()
        frm = ttk.Frame(self, padding=px(20))
        frm.grid()

        self.intro = ttk.Label(frm, wraplength=px(440))
        self.intro.grid(row=0, column=0, columnspan=2, pady=(0, px(12)), sticky="w")

        def row(index: int, **options) -> tuple[ttk.Label, ttk.Combobox]:
            label = ttk.Label(frm)
            label.grid(row=index, column=0, sticky="w", pady=px(4))
            box = ttk.Combobox(frm, state="readonly", width=42, **options)
            box.grid(row=index, column=1, sticky="ew", pady=px(4), padx=(px(12), 0))
            return label, box

        # 語言放最上面，看不懂中文的人也能先切換
        self.lang_label, self.lang_box = row(1, values=list(i18n.LANGUAGES.values()))
        self.dept_label, self.dept = row(2, height=16)
        self.grade_label, self.grade = row(3)
        self.lang_box.set(i18n.LANGUAGES[language])
        self.lang_box.bind("<<ComboboxSelected>>", lambda _e: self._pick_language())

        btns = ttk.Frame(frm)
        btns.grid(row=4, column=1, pady=(px(16), 0), sticky="e")
        self.skip_btn = ttk.Button(btns, command=self.destroy)
        self.skip_btn.pack(side="right", padx=(px(8), 0))
        self.ok_btn = ttk.Button(btns, style="Accent.TButton", command=self._ok)
        self.ok_btn.pack(side="right")
        self.ai_btn = ttk.Button(frm, command=self._open_ai_settings)
        self.ai_btn.grid(row=4, column=0, pady=(px(16), 0), sticky="w")

        dept = current.department if current.department in departments else OTHER_DEPARTMENT
        self._relabel(departments.index(dept), self.grades.index(current.grade))

        self.bind("<Return>", lambda _e: self._ok())
        self.bind("<Escape>", lambda _e: self.destroy())
        self.transient(parent)
        self._center_on(parent)
        theme.set_title_bar(self, theme_name)
        self.grab_set()
        self.wait_visibility()
        self.dept.focus_set()

    def _relabel(self, dept_index: int, grade_index: int) -> None:
        """依目前語言重設文字，並保留已選的系所與年級。"""
        lang = self.language

        def t(key: str) -> str:
            return i18n.t(lang, key)

        self.title(t("setup_title"))
        self.intro.config(text=t("setup_intro"))
        # 語言欄位固定附上英文，選錯語言時找得回來
        self.lang_label.config(text=t("language") if lang == "en" else f"{t('language')} / Language")
        self.dept_label.config(text=t("department"))
        self.grade_label.config(text=t("grade"))
        self.skip_btn.config(text=t("skip"))
        self.ok_btn.config(text=t("ok"))
        self.ai_btn.config(text=t("ai_settings"))
        self.dept.config(values=[i18n.tr(d, lang) for d in self.departments])
        self.dept.current(dept_index)
        self.grade.config(values=[i18n.tr(g.value, lang) for g in self.grades])
        self.grade.current(grade_index)

    def _open_ai_settings(self) -> None:
        dlg = AISettingsDialog(self, self.language, self.theme_name)
        self.wait_window(dlg)
        self.ai_saved = self.ai_saved or dlg.saved
        if self.winfo_exists():  # 子視窗開著時，這個視窗也可能已被關掉
            self.grab_set()  # 把焦點限制還給自己

    def _pick_language(self) -> None:
        self.language = next(k for k, v in i18n.LANGUAGES.items() if v == self.lang_box.get())
        self._relabel(self.dept.current(), self.grade.current())

    def _center_on(self, parent: tk.Misc) -> None:
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_reqwidth()) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_reqheight()) // 3
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    def _ok(self) -> None:
        self.result = UserProfile(department=self.departments[self.dept.current()],
                                  grade=self.grades[self.grade.current()], language=self.language)
        self.destroy()
