"""ttk 圓角元件：用程式畫圓角底圖，當作九宮格（四角固定、中段延展）的 ttk image element。

ttk 的 element 建立後無法重新定義，所以每個介面實例只建一次；
切換深淺色時改為重畫同一批 PhotoImage，已套用的元件會自動更新。
"""
import math
import tkinter as tk
from tkinter import ttk


def _rgb(color: str) -> tuple[int, int, int]:
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def _paint(img: tk.PhotoImage, radius: int, fill: str, border: str, outside: str) -> None:
    """畫一個 1px 邊框的圓角矩形；圓角外填父層底色，邊緣依覆蓋率混色（反鋸齒）。"""
    w, h = img.width(), img.height()
    fill_c, border_c, out_c = _rgb(fill), _rgb(border), _rgb(outside)
    rows = []
    for y in range(h):
        # 左右對稱且直線段顏色相同：只算左側 radius+1 個像素，其餘複製
        qy = abs(y + 0.5 - h / 2) - (h / 2 - radius)
        left = []
        for x in range(radius + 1):
            # 像素中心到圓角矩形邊緣的有號距離（負值在內部）
            qx = abs(x + 0.5 - w / 2) - (w / 2 - radius)
            d = math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - radius
            outer = min(max(0.5 - d, 0), 1)
            inner = min(max(-0.5 - d, 0), 1)
            left.append("#%02x%02x%02x" % tuple(
                round(o * (1 - outer) + b * (outer - inner) + f * inner)
                for o, b, f in zip(out_c, border_c, fill_c)
            ))
        corner = left[:radius]
        rows.append("{" + " ".join(corner + [left[radius]] * (w - 2 * radius) + corner[::-1]) + "}")
    img.put(" ".join(rows))


def apply(root: tk.Misc, p: dict[str, str], px) -> None:
    """依色票套用圓角。px 是像素換算函式。需在 style 的顏色設定之後呼叫。"""
    style = ttk.Style(root)
    top = root.nametowidget(".")
    images: dict[str, tk.PhotoImage] = getattr(top, "_round_images", {})
    top._round_images = images  # PhotoImage 沒有被參照就會被回收

    def element(name: str, radius: int, states: list[tuple[str, str, str]], outside: str,
                size: tuple[int, int] | None = None, center: int = 64) -> None:
        """states：(狀態, 填色, 框色)，第一項是一般狀態（狀態字串留空），其餘依優先順序。

        center 是底圖中段的邊長。ttk 靠平鋪中段來放大元件，中段太小的話大元件要貼上萬次，
        介面會卡住；width／height 另外指定最小尺寸，元件才不會被大底圖撐開。
        """
        least = radius * 2 + 2
        width, height = size or (radius * 2 + center, radius * 2 + center)
        created = []
        for state, fill, border in states:
            key = f"{name}:{state}"
            if key not in images:
                images[key] = tk.PhotoImage(master=top, width=width, height=height)
                created.append(state)
            _paint(images[key], radius, fill, border, outside)
        if created:
            specs = [(state, images[f"{name}:{state}"]) for state, _, _ in states[1:]]
            style.element_create(name, "image", images[f"{name}:"], *specs,
                                 border=(min(radius, (width - 1) // 2), min(radius, (height - 1) // 2)),
                                 sticky="nsew", padding=0, width=min(width, least), height=min(height, least))

    def button(style_name: str, bg: str, active: str) -> None:
        name = f"{style_name}.round"
        element(name, px(9), [("", bg, bg), ("disabled", p["button"], p["button"]),
                              ("pressed", active, active), ("active", active, active),
                              ("focus", bg, p["fg"])], p["bg"])
        style.layout(style_name, [(name, {"sticky": "nsew", "children": [
            ("Button.padding", {"sticky": "nsew", "children": [("Button.label", {"sticky": "nsew"})]})]})])
        style.configure(style_name, background=p["bg"], anchor="center")
        style.map(style_name, background=[])

    button("TButton", p["button"], p["select"])
    button("Accent.TButton", p["accent"], p["accent_active"])
    button("Chip.TButton", p["button"], p["select"])

    field = [("", p["surface"], p["border"]), ("focus", p["surface"], p["accent"])]
    element("Entry.round", px(9), field, p["bg"])
    style.layout("TEntry", [("Entry.round", {"sticky": "nsew", "children": [
        ("Entry.padding", {"sticky": "nsew", "children": [("Entry.textarea", {"sticky": "nsew"})]})]})])
    style.configure("TEntry", background=p["bg"])

    element("Combobox.round", px(8), field, p["bg"])
    # 箭頭放在內距裡面，否則它的方形底會蓋掉右側圓角
    style.layout("TCombobox", [("Combobox.round", {"sticky": "nsew", "children": [
        ("Combobox.padding", {"sticky": "nsew", "children": [
            ("Combobox.downarrow", {"side": "right", "sticky": "ns"}),
            ("Combobox.textarea", {"sticky": "nsew"})]})]})])
    style.configure("TCombobox", background=p["surface"], bordercolor=p["surface"],
                    lightcolor=p["surface"], darkcolor=p["surface"], padding=(px(8), px(5)))

    # clam 在聚焦時會替下拉箭頭另外畫框
    style.map("TCombobox", bordercolor=[("focus", p["surface"])], lightcolor=[("focus", p["surface"])])

    element("Card.round", px(12), [("", p["surface"], p["border"])], p["bg"], center=256)
    style.layout("Card.TFrame", [("Card.round", {"sticky": "nsew"})])
    style.configure("Card.TFrame", background=p["bg"])

    element("Bubble.round", px(12), [("", p["bubble"], p["bubble"])], p["surface"])
    style.layout("Bubble.TLabel", [("Bubble.round", {"sticky": "nsew", "children": [
        ("Label.padding", {"sticky": "nsew", "children": [("Label.label", {"sticky": "nsew"})]})]})])
    style.configure("Bubble.TLabel", background=p["surface"], foreground=p["fg"], padding=(px(12), px(6)))

    # 捲軸只留圓角滑塊，拿掉上下箭頭
    thumb = px(8)
    element("Thumb.round", thumb // 2,
            [("", p["button"], p["button"]), ("disabled", p["surface"], p["surface"]),
             ("pressed", p["muted"], p["muted"]), ("active", p["border"], p["border"])],
            p["surface"], size=(thumb, thumb * 8))
    style.layout("Vertical.TScrollbar", [("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
        ("Thumb.round", {"expand": "1", "sticky": "nsew"})]})])
    style.configure("Vertical.TScrollbar", troughcolor=p["surface"], background=p["surface"],
                    bordercolor=p["surface"], lightcolor=p["surface"], darkcolor=p["surface"])
    style.map("Vertical.TScrollbar", background=[])
