"""
筱溪新图标生成脚本
从封面 wink 图生成各种尺寸的头像 + ICO 文件
"""
import os

from PIL import Image

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSET_DIR = os.path.join(PROJECT_ROOT, "assets", "xiaoxi_character")
ICON_PATH = os.environ.get("XIAOXI_ICON_PATH", os.path.join(ASSET_DIR, "xiaoxi_icon_final.jpg"))
COVER_PATH = os.environ.get("XIAOXI_COVER_PATH", os.path.join(ASSET_DIR, "xiaoxi_cover_wink.jpg"))
OUTPUT_DIR = os.environ.get("XIAOXI_ICON_OUTPUT_DIR", os.path.join(PROJECT_ROOT, "assets"))

def main():
    # ---------- 1. 加载方形图标原图（已经是正方形了）----------
    square = Image.open(ICON_PATH)
    w, h = square.size
    print(f"图标原图尺寸: {w}x{h}")

    # 确保是正方形
    side = min(w, h)
    if w != h:
        left = (w - side) // 2
        top = (h - side) // 2
        square = square.crop((left, top, left + side, top + side))
        print(f"裁剪为正方形: {side}x{side}")

    # ---------- 2. 生成各种尺寸的 PNG ----------
    sizes = {
        "xiaoxi_avatar.png": 256,
        "xiaoxi_avatar_256.png": 256,
    }

    for name, size in sizes.items():
        out = square.resize((size, size), Image.LANCZOS)
        out_path = os.path.join(OUTPUT_DIR, name)
        out.save(out_path, "PNG")
        print(f"✅ 生成 {name} ({size}x{size})")

    # ---------- 3. 生成 ICO 文件（多尺寸）----------
    # Pillow 直接从 1920 原图按 sizes 缩放生成多尺寸 ICO，
    # 不要再混用 append_images（Pillow 12 下会退化为单 16x16）。
    ico_path = os.path.join(OUTPUT_DIR, "xiaoxi_avatar.ico")
    square.save(
        ico_path,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    )
    print("✅ 生成 xiaoxi_avatar.ico (多尺寸 16/24/32/48/64/128/256)")

    # ---------- 4. 封面图保存为启动背景 ----------
    cover_img = Image.open(COVER_PATH)
    cover_out = os.path.join(OUTPUT_DIR, "xiaoxi_cover.jpg")
    cover_img.save(cover_out, "JPEG", quality=95)
    print("✅ 保存封面图 xiaoxi_cover.jpg")

    print("\n🎉 全部生成完毕！")

if __name__ == "__main__":
    main()
