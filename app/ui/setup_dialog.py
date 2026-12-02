"""首次設定（F0）：系所與年級。"""
import tkinter as tk
from tkinter import ttk

from app.models import OTHER_DEPARTMENT, Grade, UserProfile


class SetupDialog(tk.Toplevel):
    """modal 對話框；關閉後以 .result 取得 UserProfile，略過則為 None。"""

    def __init__(self, parent: tk.Misc, departments: list[str], current: UserProfile | None = None):
        super().__init__(parent)
        self.title("使用者背景設定")
        self.resizable(False, False)
        self.result: UserProfile | None = None
        self.configure(bg=ttk.Style(parent).lookup("TFrame", "background"))

        current = current or UserProfile()
        frm = ttk.Frame(self, padding=16)
        frm.grid()

        ttk.Label(frm, text="請選擇系所與年級，之後的導引會依此調整。").grid(
            row=0, column=0, columnspan=2, pady=(0, 12), sticky="w"
        )
        ttk.Label(frm, text="系所").grid(row=1, column=0, sticky="w", pady=4)
        self.dept = ttk.Combobox(frm, values=departments, state="readonly", width=24)
        self.dept.set(current.department if current.department in departments else OTHER_DEPARTMENT)
        self.dept.grid(row=1, column=1, pady=4)

        ttk.Label(frm, text="年級").grid(row=2, column=0, sticky="w", pady=4)
        self.grade = ttk.Combobox(frm, values=[g.value for g in Grade], state="readonly", width=24)
        self.grade.set(current.grade.value)
        self.grade.grid(row=2, column=1, pady=4)

        btns = ttk.Frame(frm)
        btns.grid(row=3, column=0, columnspan=2, pady=(12, 0), sticky="e")
        ttk.Button(btns, text="略過", command=self.destroy).pack(side="right", padx=(8, 0))
        ttk.Button(btns, text="確定", command=self._ok).pack(side="right")

        self.bind("<Return>", lambda _e: self._ok())
        self.bind("<Escape>", lambda _e: self.destroy())
        self.transient(parent)
        self.grab_set()
        self.wait_visibility()
        self.dept.focus_set()

    def _ok(self) -> None:
        self.result = UserProfile(department=self.dept.get(), grade=Grade(self.grade.get()))
        self.destroy()
