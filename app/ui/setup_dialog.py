"""首次設定（F0）：系所與年級。"""
import tkinter as tk
from tkinter import ttk

from app.models import OTHER_DEPARTMENT, Grade, UserProfile
from app.ui import theme


class SetupDialog(tk.Toplevel):
    """modal 對話框；關閉後以 .result 取得 UserProfile，略過則為 None。"""

    def __init__(self, parent: tk.Misc, departments: list[str], current: UserProfile | None = None,
                 theme_name: str = "light"):
        super().__init__(parent)
        self.title("使用者背景設定")
        self.resizable(False, False)
        self.result: UserProfile | None = None
        self.configure(bg=ttk.Style(parent).lookup("TFrame", "background"))

        def px(n: int) -> int:
            return theme.px(parent, n)

        current = current or UserProfile()
        frm = ttk.Frame(self, padding=px(20))
        frm.grid()

        ttk.Label(frm, text="請選擇系所與年級，之後的導引會依此調整。").grid(
            row=0, column=0, columnspan=2, pady=(0, px(12)), sticky="w"
        )
        ttk.Label(frm, text="系所").grid(row=1, column=0, sticky="w", pady=px(4))
        self.dept = ttk.Combobox(frm, values=departments, state="readonly", width=28, height=16)
        self.dept.set(current.department if current.department in departments else OTHER_DEPARTMENT)
        self.dept.grid(row=1, column=1, sticky="ew", pady=px(4), padx=(px(12), 0))

        ttk.Label(frm, text="年級").grid(row=2, column=0, sticky="w", pady=px(4))
        self.grade = ttk.Combobox(frm, values=[g.value for g in Grade], state="readonly", width=28)
        self.grade.set(current.grade.value)
        self.grade.grid(row=2, column=1, sticky="ew", pady=px(4), padx=(px(12), 0))

        btns = ttk.Frame(frm)
        btns.grid(row=3, column=0, columnspan=2, pady=(px(16), 0), sticky="e")
        ttk.Button(btns, text="略過", command=self.destroy).pack(side="right", padx=(px(8), 0))
        ttk.Button(btns, text="確定", style="Accent.TButton", command=self._ok).pack(side="right")

        self.bind("<Return>", lambda _e: self._ok())
        self.bind("<Escape>", lambda _e: self.destroy())
        self.transient(parent)
        self._center_on(parent)
        theme.set_title_bar(self, theme_name)
        self.grab_set()
        self.wait_visibility()
        self.dept.focus_set()

    def _center_on(self, parent: tk.Misc) -> None:
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_reqwidth()) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_reqheight()) // 3
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    def _ok(self) -> None:
        self.result = UserProfile(department=self.dept.get(), grade=Grade(self.grade.get()))
        self.destroy()
