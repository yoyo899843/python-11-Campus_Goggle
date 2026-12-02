"""淺色／深色配色。預設跟隨 macOS 系統外觀，可手動切換並記住選擇。"""
import json
import subprocess
import sys
import tkinter as tk
from tkinter import ttk

from app.config import DATA_DIR

SETTINGS_PATH = DATA_DIR / "ui_settings.json"

PALETTES = {
    "light": {
        "bg": "#f5f5f7", "surface": "#ffffff", "fg": "#1d1d1f", "muted": "#6e6e73",
        "accent": "#0a58ca", "border": "#c7c7cc", "button": "#e5e5ea", "select": "#cfe2ff",
    },
    "dark": {
        "bg": "#1e1e1e", "surface": "#2b2b2b", "fg": "#f2f2f2", "muted": "#a0a0a0",
        "accent": "#6ea8fe", "border": "#4a4a4a", "button": "#3a3a3a", "select": "#31507a",
    },
}


def detect_system_theme() -> str:
    if sys.platform == "darwin":
        try:
            out = subprocess.run(
                ["defaults", "read", "-g", "AppleInterfaceStyle"],
                capture_output=True, text=True, timeout=2,
            )
            return "dark" if out.stdout.strip() == "Dark" else "light"
        except (OSError, subprocess.SubprocessError):
            pass
    return "light"


def load_saved_theme() -> str | None:
    try:
        name = json.loads(SETTINGS_PATH.read_text(encoding="utf-8")).get("theme")
        return name if name in PALETTES else None
    except (OSError, ValueError, AttributeError):
        return None


def save_theme(name: str) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SETTINGS_PATH.write_text(json.dumps({"theme": name}), encoding="utf-8")


def initial_theme() -> str:
    return load_saved_theme() or detect_system_theme()


def apply_theme(root: tk.Misc, name: str) -> dict[str, str]:
    """套用配色並回傳色票；tk 原生元件（Text 等）需呼叫端用色票自行設定。"""
    p = PALETTES[name]
    style = ttk.Style(root)
    style.theme_use("clam")  # 預設的 aqua 主題不吃自訂顏色
    style.configure(".", background=p["bg"], foreground=p["fg"], fieldbackground=p["surface"],
                    bordercolor=p["border"], lightcolor=p["bg"], darkcolor=p["bg"],
                    troughcolor=p["surface"], insertcolor=p["fg"])
    style.configure("TFrame", background=p["bg"])
    style.configure("TLabel", background=p["bg"], foreground=p["fg"])
    style.configure("TButton", background=p["button"], foreground=p["fg"], bordercolor=p["border"])
    style.map("TButton", background=[("active", p["select"]), ("disabled", p["bg"])],
              foreground=[("disabled", p["muted"])])
    style.configure("TEntry", fieldbackground=p["surface"], foreground=p["fg"], insertcolor=p["fg"])
    style.configure("TCombobox", fieldbackground=p["surface"], foreground=p["fg"],
                    background=p["button"], arrowcolor=p["fg"])
    style.map("TCombobox", fieldbackground=[("readonly", p["surface"])],
              foreground=[("readonly", p["fg"])], selectbackground=[("readonly", p["surface"])],
              selectforeground=[("readonly", p["fg"])])
    style.configure("Treeview", background=p["surface"], fieldbackground=p["surface"], foreground=p["fg"])
    style.map("Treeview", background=[("selected", p["select"])], foreground=[("selected", p["fg"])])
    style.configure("Treeview.Heading", background=p["button"], foreground=p["fg"])
    style.configure("TPanedwindow", background=p["bg"])
    style.configure("Vertical.TScrollbar", background=p["button"], troughcolor=p["surface"],
                    bordercolor=p["border"], arrowcolor=p["fg"])
    style.map("Vertical.TScrollbar", background=[("active", p["select"]), ("disabled", p["button"])])
    # 下拉清單（Combobox 的 popdown listbox 是 tk 原生元件）
    root.option_add("*TCombobox*Listbox.background", p["surface"])
    root.option_add("*TCombobox*Listbox.foreground", p["fg"])
    root.option_add("*TCombobox*Listbox.selectBackground", p["select"])
    root.option_add("*TCombobox*Listbox.selectForeground", p["fg"])
    if isinstance(root, (tk.Tk, tk.Toplevel)):
        root.configure(bg=p["bg"])
    return p
