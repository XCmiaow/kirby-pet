"""
基于概念图布局预设坐标，自动裁剪 + rembg 去背
图片尺寸：1122 x 1402
"""

import os
from PIL import Image

try:
    from rembg import remove as rembg_remove
    USE_REMBG = True
    print("✓ rembg AI 去背")
except ImportError:
    USE_REMBG = False
    print("⚠ rembg 未安装，用颜色阈值去背")

RAW = os.path.join("assets", "raw", "concept.png")
OUT = "assets"

# (x1, y1, x2, y2) — 基于 1122x1402 图片的预设坐标
REGIONS = {
    # ── 待机区（左上）──────────────────────────────────────────
    "idle":     ( 30, 195, 180, 355),   # 待机·呼吸
    "blink":    (175, 195, 320, 355),   # 眨眼
    "yawn":     (300, 195, 430, 345),   # 打哈欠
    "sit":      ( 30, 365, 200, 545),   # 安静坐在角落
    "look_up":  (205, 375, 385, 540),   # 抬头发呆

    # ── 交互反馈（右上）────────────────────────────────────────
    "follow":   (630, 200, 790, 365),   # 跟随鼠标
    "click":    (810, 195, 990, 375),   # 点击被挤扁
    "drag":     (630, 385, 800, 545),   # 被拖拽移动
    "glow":     (820, 375, 1000, 545),  # 激动发光
    "shout":    (630, 545, 805, 660),   # 惊讶喊叫
    "inhale":   (820, 520, 1000, 650),  # 吸入空气

    # ── 移动动作（左中）────────────────────────────────────────
    "walk":     ( 30, 580, 200, 730),   # 走路
    "run":      (200, 580, 375, 730),   # 跑步
    "float":    ( 30, 730, 240, 840),   # 漂浮/飘浮
    "obstacle": (225, 725, 390, 840),   # 越过障碍

    # ── 彩蛋动作（中）──────────────────────────────────────────
    "wand":     (385, 540, 555, 730),   # 举起星星魔杖
    "star_fx":  (560, 540, 750, 730),   # 召唤星星特效
    "eat":      (385, 735, 565, 845),   # 吃掉食物
    "sleep":    (560, 735, 755, 845),   # 睡觉

    # ── 皮肤（底部）────────────────────────────────────────────
    "skin_classic": ( 30, 1080, 200, 1260),
    "skin_cap":     (200, 1080, 385, 1260),
    "skin_cake":    (380, 1080, 560, 1260),
    "skin_ocean":   (555, 1080, 735, 1260),
    "skin_explorer":(730, 1080, 915, 1260),
    "skin_wizard":  (910, 1080, 1095, 1260),
}

# 只提取状态机用到的（皮肤留待以后）
MAIN_STATES = [k for k in REGIONS if not k.startswith("skin_")]


def remove_bg(img: Image.Image) -> Image.Image:
    if USE_REMBG:
        return rembg_remove(img)
    # fallback 颜色阈值
    data = img.convert("RGBA").getdata()
    out = []
    for r, g, b, a in data:
        # 粉色背景 or 白色
        if (r > 235 and g > 200 and b > 200) or (r > 245 and g > 245 and b > 245):
            out.append((r, g, b, 0))
        else:
            out.append((r, g, b, a))
    result = img.convert("RGBA").copy()
    result.putdata(out)
    return result


def extract(img: Image.Image, key: str, box: tuple):
    print(f"  处理 {key}...", end=" ", flush=True)
    cropped = img.crop(box).convert("RGBA")
    no_bg   = remove_bg(cropped)

    # 自动裁掉透明边缘
    bbox = no_bg.getbbox()
    if bbox:
        no_bg = no_bg.crop(bbox)

    # 居中放入 200x200 画布
    canvas = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    no_bg.thumbnail((188, 188), Image.LANCZOS)
    ox = (200 - no_bg.width)  // 2
    oy = (200 - no_bg.height) // 2
    canvas.paste(no_bg, (ox, oy), no_bg)

    out_path = os.path.join(OUT, f"{key}.png")
    canvas.save(out_path)
    print("✓")
    return out_path


def main():
    if not os.path.exists(RAW):
        print(f"找不到 {RAW}")
        return

    img = Image.open(RAW)
    print(f"原图: {img.size[0]}x{img.size[1]}")
    os.makedirs(OUT, exist_ok=True)

    print("\n── 主状态 ──")
    for key in MAIN_STATES:
        extract(img, key, REGIONS[key])

    print("\n── 皮肤（存为 skin_*.png，之后换皮肤用）──")
    for key in REGIONS:
        if key.startswith("skin_"):
            extract(img, key, REGIONS[key])

    print(f"\n全部完成！共 {len(REGIONS)} 张")
    print("重启 python main.py 查看效果，若某个卡比位置不对用 pick_sprites.py 微调")


if __name__ == "__main__":
    main()
