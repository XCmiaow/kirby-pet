"""
卡比 Sprite 交互式标注工具

用法：
  1. 把概念图保存为 assets/raw/concept.png
  2. python pick_sprites.py
  3. 右侧点击状态名，在图上拖拽框选对应卡比
  4. 点击「提取全部」生成透明 PNG
"""

import json
import os
import sys

from PIL import Image, ImageTk
import tkinter as tk
from tkinter import messagebox

RAW        = os.path.join("assets", "raw", "concept.png")
COORDS     = "sprite_coords.json"
OUT_DIR    = "assets"
DISPLAY_W  = 820   # canvas 宽度

# 所有可标注状态
STATES = [
    ("idle",    "待机·呼吸"),
    ("blink",   "眨眼"),
    ("yawn",    "打哈欠"),
    ("sit",     "安静坐着"),
    ("look_up", "抬头发呆"),
    ("click",   "点击被挤扁"),
    ("drag",    "被拖拽移动"),
    ("glow",    "激动发光"),
    ("shout",   "惊讶喊叫"),
    ("inhale",  "吸入空气"),
    ("walk",    "走路"),
    ("run",     "跑步"),
    ("float",   "漂浮飘浮"),
    ("obstacle","越过障碍"),
    ("wand",    "举起星星魔杖"),
    ("star_fx", "召唤星星特效"),
    ("eat",     "吃掉食物"),
    ("sleep",   "睡觉"),
]

STATE_COLORS = {s: "#c8e6c9" for s, _ in STATES}  # 已标注 → 绿色标记


class SpritePicker:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("卡比 Sprite 标注工具  ·  拖拽框选 → 自动保存坐标")
        self.root.configure(bg="#fff0f3")

        # ── 加载图片 ───────────────────────────────────────────────────────
        self.orig = Image.open(RAW)
        self.scale = DISPLAY_W / self.orig.width
        disp_w = DISPLAY_W
        disp_h = int(self.orig.height * self.scale)

        self.disp_img = self.orig.resize((disp_w, disp_h), Image.LANCZOS)
        self.tk_img   = ImageTk.PhotoImage(self.disp_img)

        # ── 布局 ───────────────────────────────────────────────────────────
        # 左：画布
        left = tk.Frame(self.root, bg="#fff0f3")
        left.pack(side="left", fill="both", expand=True)

        self.canvas = tk.Canvas(left, width=disp_w, height=disp_h,
                                cursor="crosshair", bg="#fff0f3",
                                highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.create_image(0, 0, anchor="nw", image=self.tk_img)

        # 右：控制面板
        right = tk.Frame(self.root, width=190, bg="#fff0f3")
        right.pack(side="right", fill="y", padx=8, pady=8)
        right.pack_propagate(False)

        tk.Label(right, text="① 选状态\n② 图上框选",
                 bg="#fff0f3", fg="#c0607f",
                 font=("Microsoft YaHei", 11, "bold")).pack(pady=8)

        # 状态列表
        self.selected = tk.StringVar(value="idle")
        self.status_lbl: dict[str, tk.Label] = {}

        self._load_coords()

        scroll_frame = tk.Frame(right, bg="#fff0f3")
        scroll_frame.pack(fill="both", expand=True)

        for key, name in STATES:
            row = tk.Frame(scroll_frame, bg="#fff0f3")
            row.pack(fill="x", pady=1)

            rb = tk.Radiobutton(row, text=name, variable=self.selected,
                                value=key, bg="#fff0f3", fg="#333",
                                selectcolor="#ffb6c1",
                                activebackground="#ffe4e8",
                                font=("Microsoft YaHei", 9),
                                anchor="w")
            rb.pack(side="left", fill="x", expand=True)

            done = "✓" if key in self.coords else " "
            lbl = tk.Label(row, text=done, width=2,
                           bg="#fff0f3", fg="#4caf50",
                           font=("", 10, "bold"))
            lbl.pack(side="right")
            self.status_lbl[key] = lbl

        # 提取按钮
        tk.Button(right, text="⬇ 提取全部",
                  command=self.extract_all,
                  bg="#ff9eb5", fg="white",
                  font=("Microsoft YaHei", 11, "bold"),
                  relief="flat", padx=8, pady=6,
                  activebackground="#ff6f8e").pack(fill="x", pady=12, padx=4)

        tk.Label(right, text="rembg AI 去背\n自动保存到 assets/",
                 bg="#fff0f3", fg="#aaa",
                 font=("", 8)).pack()

        # ── 拖拽事件 ───────────────────────────────────────────────────────
        self._rect = None
        self._start = None
        self.canvas.bind("<ButtonPress-1>",   self._press)
        self.canvas.bind("<B1-Motion>",       self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._release)

        self._redraw_boxes()

    # ── 坐标持久化 ────────────────────────────────────────────────────────

    def _load_coords(self):
        self.coords: dict[str, tuple] = {}
        if os.path.exists(COORDS):
            with open(COORDS) as f:
                raw = json.load(f)
            self.coords = {k: tuple(v) for k, v in raw.items()}

    def _save_coords(self):
        with open(COORDS, "w") as f:
            json.dump({k: list(v) for k, v in self.coords.items()}, f, indent=2)

    # ── 鼠标事件 ──────────────────────────────────────────────────────────

    def _press(self, e):
        self._start = (e.x, e.y)
        if self._rect:
            self.canvas.delete(self._rect)
            self._rect = None

    def _drag(self, e):
        if not self._start:
            return
        if self._rect:
            self.canvas.delete(self._rect)
        self._rect = self.canvas.create_rectangle(
            self._start[0], self._start[1], e.x, e.y,
            outline="#e91e8c", width=2, dash=(5, 3))

    def _release(self, e):
        if not self._start:
            return
        sx, sy = self._start
        ex, ey = e.x, e.y
        self._start = None

        if abs(ex - sx) < 8 or abs(ey - sy) < 8:
            return

        x1, y1 = int(min(sx, ex) / self.scale), int(min(sy, ey) / self.scale)
        x2, y2 = int(max(sx, ex) / self.scale), int(max(sy, ey) / self.scale)

        key = self.selected.get()
        self.coords[key] = (x1, y1, x2, y2)
        self._save_coords()

        self.status_lbl[key].config(text="✓")
        self._redraw_boxes()

    # ── 画已标注区域 ──────────────────────────────────────────────────────

    def _redraw_boxes(self):
        self.canvas.delete("box")
        for key, (ox1, oy1, ox2, oy2) in self.coords.items():
            x1, y1 = ox1 * self.scale, oy1 * self.scale
            x2, y2 = ox2 * self.scale, oy2 * self.scale
            self.canvas.create_rectangle(x1, y1, x2, y2,
                outline="#4caf50", width=1, tags="box")
            self.canvas.create_text(x1 + 3, y1 + 2,
                text=key, anchor="nw", fill="#2e7d32",
                font=("", 7), tags="box")

    # ── 提取素材 ──────────────────────────────────────────────────────────

    def extract_all(self):
        if not self.coords:
            messagebox.showinfo("提示", "还没有标注任何区域")
            return

        try:
            from rembg import remove as rembg_remove
            use_rembg = True
        except ImportError:
            use_rembg = False

        os.makedirs(OUT_DIR, exist_ok=True)
        done = []

        for key, box in self.coords.items():
            cropped = self.orig.crop(box).convert("RGBA")

            if use_rembg:
                cropped = rembg_remove(cropped)
            else:
                cropped = _remove_light_bg(cropped)

            # 裁掉透明边缘，居中缩放到 200x200
            bbox = cropped.getbbox()
            if bbox:
                cropped = cropped.crop(bbox)

            canvas_img = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
            cropped.thumbnail((190, 190), Image.LANCZOS)
            offset = ((200 - cropped.width) // 2, (200 - cropped.height) // 2)
            canvas_img.paste(cropped, offset, cropped)

            out_path = os.path.join(OUT_DIR, f"{key}.png")
            canvas_img.save(out_path)
            done.append(key)

        msg = f"已提取 {len(done)} 个状态：\n" + "  ".join(done)
        msg += "\n\n重启桌宠即可看到效果！"
        messagebox.showinfo("完成", msg)

    def run(self):
        self.root.mainloop()


def _remove_light_bg(img: Image.Image, thr=235) -> Image.Image:
    """fallback：去掉浅色背景（颜色阈值法）"""
    data = img.getdata()
    out = []
    for r, g, b, a in data:
        if r > thr and g > thr and b > thr:
            out.append((r, g, b, 0))
        elif r > 230 and b > 190 and g < r - 20:  # 粉色背景
            out.append((r, g, b, 0))
        else:
            out.append((r, g, b, a))
    img.putdata(out)
    return img


if __name__ == "__main__":
    if not os.path.exists(RAW):
        print(f"\n找不到 {RAW}")
        print("请把概念图另存为该路径后重试\n")
        sys.exit(1)
    SpritePicker().run()
