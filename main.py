"""進入點：python main.py        一般執行
        python main.py --demo 示範模式（自動輸入示範句，方便截圖或錄影）"""
import argparse
import tkinter as tk

from app.ui.main_window import MainWindow
from app.ui.theme import enable_high_dpi


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true", help="示範模式：自動輸入示範句")
    args = parser.parse_args()

    enable_high_dpi()  # 必須在建立 Tk 之前
    root = tk.Tk()
    if args.demo:
        from app.ui.demo import DEMO_PROFILE, run_demo

        win = MainWindow(root, profile=DEMO_PROFILE)
        run_demo(win)
    else:
        MainWindow(root)
    root.mainloop()


if __name__ == "__main__":
    main()
