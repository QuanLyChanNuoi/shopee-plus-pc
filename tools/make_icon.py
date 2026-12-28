#!/usr/bin/env python3
"""Tạo app.ico: ô vuông bo góc màu cam, túi mua sắm trắng + chữ S.

Chạy: python tools/make_icon.py
Cần Pillow (chỉ dùng lúc tạo icon, app chính không cần).
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SIZES = [16, 24, 32, 48, 64, 128, 256]
ORANGE = (238, 77, 45, 255)
ORANGE_DARK = (214, 63, 33, 255)
WHITE = (255, 255, 255, 255)


def load_font(size):
    for name in ("DejaVuSans-Bold.ttf", "arialbd.ttf", "Arial Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def draw(size: int) -> Image.Image:
    scale = 4  # vẽ lớn rồi thu nhỏ cho mượt
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    radius = int(s * 0.22)
    d.rounded_rectangle([0, 0, s - 1, s - 1], radius=radius, fill=ORANGE)
    d.rounded_rectangle([0, int(s * 0.62), s - 1, s - 1], radius=radius,
                        fill=ORANGE_DARK)
    d.rectangle([0, int(s * 0.62), s - 1, int(s * 0.78)], fill=ORANGE_DARK)
    # Túi mua sắm trắng
    bag = [int(s * 0.24), int(s * 0.34), int(s * 0.76), int(s * 0.84)]
    d.rounded_rectangle(bag, radius=int(s * 0.06), fill=WHITE)
    # Quai túi
    handle_w = max(2, int(s * 0.045))
    d.arc([int(s * 0.36), int(s * 0.18), int(s * 0.64), int(s * 0.46)],
          start=180, end=360, fill=WHITE, width=handle_w)
    # Chữ S màu cam trên túi
    font = load_font(int(s * 0.34))
    d.text((s / 2, int(s * 0.59)), "S", font=font, fill=ORANGE, anchor="mm")
    return img.resize((size, size), Image.LANCZOS)


def main():
    out = Path(__file__).resolve().parent.parent / "app.ico"
    images = [draw(size) for size in SIZES]
    images[-1].save(out, format="ICO",
                    sizes=[(size, size) for size in SIZES],
                    append_images=images[:-1])
    # Kiểm tra lại file ICO vừa tạo
    with Image.open(out) as ico:
        print(f"Đã tạo {out} ({out.stat().st_size} bytes), "
              f"các kích thước: {sorted(ico.info.get('sizes', []))}")


if __name__ == "__main__":
    main()
