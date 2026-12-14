"""
XUiDa64 - High-Resolution Logo & Multi-Size Icon Generator
Generates icon.png, icon.ico, logo.png, and logo_small.png with anti-aliasing.
"""

import os
import math
from PIL import Image, ImageDraw, ImageFont, ImageFilter

def create_emblem(size=1024):
    """Raster formats for Windows resources and PNG exports share the SVG master."""
    from PyQt5.QtCore import QBuffer, QIODevice
    from PyQt5.QtGui import QImage, QPainter
    from PyQt5.QtSvg import QSvgRenderer
    from io import BytesIO
    svg = QSvgRenderer("assets/icons/brand.svg")
    if not svg.isValid():
        raise ValueError("Invalid SVG brand asset")
    image = QImage(size, size, QImage.Format_ARGB32)
    image.fill(0)
    painter = QPainter(image)
    svg.render(painter)
    painter.end()
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    image.save(buf, "PNG")
    return Image.open(BytesIO(bytes(buf.data()))).convert("RGBA")


def create_full_logo(emblem_img):
    """Creates an 800x220 banner logo with emblem + modern typography."""
    w, h = 840, 220
    banner = Imagenew = Image.new('RGBA', (w, h), (0, 0, 0, 0))

    # Resize emblem
    emb_size = 190
    emb = emblem_img.resize((emb_size, emb_size), Image.Resampling.LANCZOS)
    banner.paste(emb, (16, (h - emb_size) // 2), emb)

    draw = ImageDraw.Draw(banner)
    text_x = emb_size + 36

    # Typography
    try:
        font_title = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 68)
        font_64 = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 34)
        font_sub = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 18)
        font_desc = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", 13)
    except Exception:
        font_title = ImageFont.load_default()
        font_64 = ImageFont.load_default()
        font_sub = ImageFont.load_default()
        font_desc = ImageFont.load_default()

    # Title "XUiDa"
    draw.text((text_x, 42), "XUiDa", fill=(255, 255, 255, 255), font=font_title)
    
    # "64" badge
    badge_x = text_x + 235
    badge_y = 52
    draw.rounded_rectangle([badge_x, badge_y, badge_x + 64, badge_y + 44], radius=8, fill=(16, 185, 129, 255))
    draw.text((badge_x + 32, badge_y + 22), "64", fill=(13, 17, 24, 255), font=font_64, anchor="mm")

    # Subtitle "EXTREME EDITION"
    draw.text((text_x + 2, 126), "EXTREME EDITION", fill=(84, 230, 189, 255), font=font_sub)

    # Description
    draw.text((text_x + 2, 156), "OPEN HARDWARE DIAGNOSTICS & BENCHMARK SUITE", fill=(156, 163, 175, 255), font=font_desc)

    return banner

def create_compact_logo(emblem_img):
    """Creates a 260x54 compact header logo for the sidebar."""
    w, h = 260, 54
    banner = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    emb_size = 46
    emb = emblem_img.resize((emb_size, emb_size), Image.Resampling.LANCZOS)
    banner.paste(emb, (6, (h - emb_size) // 2), emb)

    draw = ImageDraw.Draw(banner)
    text_x = emb_size + 14

    try:
        font_title = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 22)
        font_64 = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 13)
        font_sub = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", 10)
    except Exception:
        font_title = ImageFont.load_default()
        font_64 = ImageFont.load_default()
        font_sub = ImageFont.load_default()

    draw.text((text_x, 10), "XUiDa", fill=(255, 255, 255, 255), font=font_title)

    badge_x = text_x + 72
    badge_y = 12
    draw.rounded_rectangle([badge_x, badge_y, badge_x + 26, badge_y + 18], radius=4, fill=(16, 185, 129, 255))
    draw.text((badge_x + 13, badge_y + 9), "64", fill=(13, 17, 24, 255), font=font_64, anchor="mm")

    draw.text((text_x, 34), "EXTREME EDITION", fill=(84, 230, 189, 255), font=font_sub)

    return banner

def main():
    os.makedirs("assets", exist_ok=True)
    print("Generating high-res emblem...")
    emblem_1024 = create_emblem(1024)

    # 1. assets/icon.png (512x512)
    icon_512 = emblem_1024.resize((512, 512), Image.Resampling.LANCZOS)
    icon_512.save("assets/icon.png", "PNG")
    print("Saved: assets/icon.png")

    # 2. assets/icon.ico (multi-resolution Windows ICO)
    ico_sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
    ico_imgs = [emblem_1024.resize(sz, Image.Resampling.LANCZOS) for sz in ico_sizes]
    ico_imgs[0].save("assets/icon.ico", format="ICO", sizes=ico_sizes)
    print("Saved: assets/icon.ico")

    # 3. assets/logo.png
    full_logo = create_full_logo(emblem_1024)
    full_logo.save("assets/logo.png", "PNG")
    print("Saved: assets/logo.png")

    # 4. assets/logo_small.png
    small_logo = create_compact_logo(emblem_1024)
    small_logo.save("assets/logo_small.png", "PNG")
    print("Saved: assets/logo_small.png")

    print("All branding assets generated successfully!")

if __name__ == "__main__":
    main()
