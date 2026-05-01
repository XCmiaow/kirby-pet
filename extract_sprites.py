"""
把贴纸图里的卡比扣出来，保存为透明背景 PNG

用法：
  1. 把第三张贴纸合集图保存为 assets/raw/sticker.png
  2. python extract_sprites.py

会生成 assets/idle.png / click.png / happy.png / focus.png / alert.png
之后重启桌宠就能用真实素材了
"""

from PIL import Image
import os

RAW = os.path.join("assets", "raw", "sticker.png")
OUT = "assets"


def remove_white_bg(img: Image.Image, threshold: int = 240) -> Image.Image:
    """把接近白色的像素变透明"""
    img = img.convert("RGBA")
    data = img.getdata()
    new_data = []
    for r, g, b, a in data:
        if r > threshold and g > threshold and b > threshold:
            new_data.append((r, g, b, 0))
        else:
            new_data.append((r, g, b, a))
    img.putdata(new_data)
    return img


def crop_kirby(img: Image.Image, box: tuple, size: int = 200) -> Image.Image:
    """裁剪 + 去白 + 缩放到 size x size"""
    cropped = img.crop(box)
    no_bg = remove_white_bg(cropped)
    return no_bg.resize((size, size), Image.LANCZOS)


def main():
    if not os.path.exists(RAW):
        print(f"找不到 {RAW}")
        print("请把那张贴纸合集图保存为 assets/raw/sticker.png 后重试")
        return

    img = Image.open(RAW)
    w, h = img.size
    print(f"原图尺寸: {w}x{h}")

    # 贴纸合集里卡比的大致位置（需要根据实际图片调整）
    # 这里先给出占位坐标，运行后看效果再微调
    regions = {
        "idle":  (0,    0,    w//3,   h//2),   # 左上区域
        "happy": (w//3, 0,    w*2//3, h//2),   # 中上区域
        "click": (w*2//3, 0,  w,      h//2),   # 右上区域
        "focus": (0,    h//2, w//3,   h),      # 左下区域
        "alert": (w//3, h//2, w*2//3, h),      # 中下区域
    }

    os.makedirs(OUT, exist_ok=True)
    for state, box in regions.items():
        out_path = os.path.join(OUT, f"{state}.png")
        crop_kirby(img, box).save(out_path)
        print(f"  ✓ {state}.png")

    print("\n完成！重启桌宠查看效果。")
    print("如果卡比位置不对，用图片编辑器量出实际坐标后修改 regions 字典。")


if __name__ == "__main__":
    main()
