"""淺色／深色配色與字型。預設跟隨系統外觀（macOS、Windows），可手動切換並記住選擇。"""
import json
import subprocess
import sys
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from app.config import DATA_DIR
from app.ui import rounded

SETTINGS_PATH = DATA_DIR / "ui_settings.json"

PALETTES = {
    "light": {
        "bg": "#f3f4f6", "surface": "#ffffff", "fg": "#1f2328", "muted": "#656d76",
        "accent": "#0a58ca", "accent_active": "#084298", "on_accent": "#ffffff",
        "border": "#d8dce1", "button": "#e7e9ed", "select": "#cfe2ff",
        "bubble": "#e3eefd", "warn": "#8a5300",
    },
    "dark": {
        "bg": "#1b1c1e", "surface": "#26282b", "fg": "#e9eaec", "muted": "#9aa0a8",
        "accent": "#6ea8fe", "accent_active": "#9ec5fe", "on_accent": "#0b1a33",
        "border": "#3a3d42", "button": "#34373c", "select": "#31507a",
        "bubble": "#25395a", "warn": "#f0b757",
    },
}


def enable_high_dpi() -> None:
    """Windows 高解析度螢幕：宣告 DPI aware，否則整個視窗會被系統放大而模糊。須在建立 Tk 前呼叫。"""
    if sys.platform == "win32":
        import ctypes

        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass


def px(widget: tk.Misc, value: int) -> int:
    """以 96 DPI 為基準的像素值換算成目前螢幕的像素值（只有 Windows 需要）。"""
    if sys.platform != "win32":
        return value
    return round(value * widget.winfo_fpixels("1i") / 96)


def setup_fonts(root: tk.Misc) -> tuple[str, int]:
    """回傳 (字型家族, 基準字級)。Windows 的 Tk 預設字型顯示中文很擠，改用微軟正黑體。"""
    names = ("TkDefaultFont", "TkTextFont", "TkHeadingFont")
    if sys.platform == "win32" and "Microsoft JhengHei UI" in tkfont.families(root):
        for name in names:
            tkfont.nametofont(name, root=root).configure(family="Microsoft JhengHei UI", size=10)
    actual = tkfont.nametofont("TkDefaultFont", root=root).actual()
    return actual["family"], abs(actual["size"])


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
    elif sys.platform == "win32":
        import winreg

        try:
            key = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
                return "light" if winreg.QueryValueEx(k, "AppsUseLightTheme")[0] else "dark"
        except OSError:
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


def set_title_bar(window: tk.Tk | tk.Toplevel, name: str) -> None:
    """Windows 的標題列不吃 ttk 配色，深色模式需另外通知系統。"""
    if sys.platform != "win32":
        return
    import ctypes

    window.update_idletasks()
    try:
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        value = ctypes.c_int(name == "dark")
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(value), ctypes.sizeof(value))
    except (AttributeError, OSError):
        pass


def apply_theme(root: tk.Misc, name: str) -> dict[str, str]:
    """套用配色並回傳色票；tk 原生元件（Text 等）需呼叫端用色票自行設定。"""
    p = PALETTES[name]
    style = ttk.Style(root)
    style.theme_use("clam")  # 預設的 aqua／vista 主題不吃自訂顏色
    family, size = setup_fonts(root)
    pad = (px(root, 12), px(root, 5))
    style.configure(".", background=p["bg"], foreground=p["fg"], fieldbackground=p["surface"],
                    bordercolor=p["border"], lightcolor=p["bg"], darkcolor=p["bg"],
                    troughcolor=p["surface"], insertcolor=p["fg"])
    style.configure("TFrame", background=p["bg"])
    style.configure("TLabel", background=p["bg"], foreground=p["fg"])
    style.configure("Title.TLabel", font=(family, size + 5, "bold"))
    style.configure("Muted.TLabel", foreground=p["muted"])

    def button(style_name: str, bg: str, fg: str, active: str, padding=pad) -> None:
        style.configure(style_name, background=bg, foreground=fg, bordercolor=bg, lightcolor=bg,
                        darkcolor=bg, padding=padding, focuscolor=fg)
        style.map(style_name,
                  background=[("disabled", p["button"]), ("pressed", active), ("active", active)],
                  bordercolor=[("disabled", p["button"]), ("active", active)],
                  lightcolor=[("disabled", p["button"]), ("active", active)],
                  darkcolor=[("disabled", p["button"]), ("active", active)],
                  foreground=[("disabled", p["muted"])])

    button("TButton", p["button"], p["fg"], p["select"])
    button("Accent.TButton", p["accent"], p["on_accent"], p["accent_active"])
    button("Chip.TButton", p["button"], p["fg"], p["select"], padding=(px(root, 8), px(root, 2)))

    style.configure("TCheckbutton", background=p["bg"], foreground=p["fg"],
                    indicatorbackground=p["surface"], indicatorforeground=p["fg"])
    style.map("TCheckbutton", background=[("active", p["bg"])],
              indicatorbackground=[("pressed", p["select"])])
    style.configure("TEntry", fieldbackground=p["surface"], foreground=p["fg"], insertcolor=p["fg"],
                    bordercolor=p["border"], lightcolor=p["surface"], padding=px(root, 6))
    style.map("TEntry", bordercolor=[("focus", p["accent"])])
    style.configure("TCombobox", fieldbackground=p["surface"], foreground=p["fg"],
                    background=p["button"], arrowcolor=p["fg"], padding=px(root, 3),
                    arrowsize=px(root, 12))
    style.map("TCombobox", fieldbackground=[("readonly", p["surface"])],
              foreground=[("readonly", p["fg"])], selectbackground=[("readonly", p["surface"])],
              selectforeground=[("readonly", p["fg"])])
    style.configure("Vertical.TScrollbar", background=p["button"], troughcolor=p["surface"],
                    bordercolor=p["surface"], lightcolor=p["button"], darkcolor=p["button"],
                    arrowcolor=p["muted"], arrowsize=px(root, 12))
    style.map("Vertical.TScrollbar", background=[("active", p["select"]), ("disabled", p["surface"])])
    # 下拉清單（Combobox 的 popdown listbox 是 tk 原生元件）
    root.option_add("*TCombobox*Listbox.background", p["surface"])
    root.option_add("*TCombobox*Listbox.foreground", p["fg"])
    root.option_add("*TCombobox*Listbox.selectBackground", p["select"])
    root.option_add("*TCombobox*Listbox.selectForeground", p["fg"])
    rounded.apply(root, p, lambda n: px(root, n))
    if isinstance(root, (tk.Tk, tk.Toplevel)):
        root.configure(bg=p["bg"])
        set_title_bar(root, name)
    return p
