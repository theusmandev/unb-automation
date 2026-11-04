#!/usr/bin/env python3
"""
Urdu Novel Cover -> Styled Thumbnail Generator (v2)
------------------------------------------------------
Aik folder ma jitni bhi novel covers hon, ye script un sab ko
"book mockup" style thumbnail bana degi:

  - Fixed canvas size (default 1200x800, jaisay pehle wale program mein tha)
  - Background color AUTO decide hota hai (cover ke average color se)
  - Left side per "page edges" (Urdu / RTL books ke liye — spine right per, pages left per)
  - Angled soft drop shadow
  - Watermark text (bottom-center, jaisay pehle wale program mein tha)

Usage:
    python3 book_thumbnail_generator.py --input INPUT_FOLDER --output OUTPUT_FOLDER

Common options:
    --canvas-width / --canvas-height   Canvas size (default 1200x800)
    --bg-mode auto|fixed               auto = cover ke average color se background (default)
                                        fixed = --bg-color use hoga
    --bg-color "#cbae87"               Sirf --bg-mode fixed ke sath
    --pages-side left|right            Page-edge effect kis side (default left, Urdu books ke liye)
    --pages                            Page-edge thickness in pixels (default 14)
    --shadow-angle / --shadow-distance / --shadow-blur / --shadow-opacity
    --watermark-text "..."             Watermark likhna ho to text yahan dein (default: off)
    --watermark-font "path/to.ttf"     Custom font (na dein to system default font use hoga)
    --watermark-size                   Font size (default 35)
    --watermark-color "#ffffff"        Watermark ka color (default white)
    --format webp|jpg|png              Output format (default webp)
    --suffix "_(www.example.com)"      Filename suffix (default "_thumbnail")
"""

import argparse
import math
import os
import random
import sys

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps, ImageStat

SUPPORTED_EXT = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff")


def hex_to_rgb(hex_color: str):
    hex_color = hex_color.lstrip("#")
    return tuple(int(hex_color[i:i + 2], 16) for i in (0, 2, 4))


def add_page_edge_effect(cover: Image.Image, pages_thickness: int, base_color, side="left"):
    """
    Cover ke left (ya right) side per patli patli lines draw karta hai jo
    kitab ke pages (warq) jaisi lagti hain — thoda 3D / thickness ka feel deta hai.

    Urdu novels right-to-left khulti hain, is liye spine right side par hoti
    hai aur pages left side per nazar aati hain — isi liye default side="left".
    """
    if pages_thickness <= 0:
        return cover

    w, h = cover.size
    new_w = w + pages_thickness
    result = Image.new("RGB", (new_w, h), base_color)
    draw = ImageDraw.Draw(result)

    if side == "left":
        pages_range = range(0, pages_thickness)
        cover_paste_x = pages_thickness
        edge_x = pages_thickness
    else:  # "right"
        pages_range = range(w, new_w)
        cover_paste_x = 0
        edge_x = w

    for x in pages_range:
        shade = random.randint(190, 235)
        if random.random() < 0.08:
            shade -= random.randint(20, 40)
        draw.line([(x, 0), (x, h)], fill=(shade, shade - 5, shade - 15))

    result.paste(cover, (cover_paste_x, 0))

    edge_draw = ImageDraw.Draw(result)
    edge_draw.line([(edge_x, 0), (edge_x, h)], fill=(90, 80, 65), width=1)

    return result


def load_font(font_path, size):
    if font_path:
        try:
            return ImageFont.truetype(font_path, size)
        except IOError:
            print(f"  (Font '{font_path}' nahi mila, default font use ho raha hai.)")
    # Try a couple of common fallbacks before giving up
    for fallback in ("DejaVuSans-Bold.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(fallback, size)
        except IOError:
            continue
    return ImageFont.load_default()


def generate_thumbnail(input_path, output_path, args, font):
    cover = Image.open(input_path)
    cover = ImageOps.exif_transpose(cover)
    cover = cover.convert("RGB")

    # Enhance (color pop) — same idea as reference program
    if not args.no_enhance:
        cover = ImageEnhance.Color(cover).enhance(1.3)
        cover = ImageEnhance.Brightness(cover).enhance(1.1)
        cover = ImageEnhance.Contrast(cover).enhance(1.25)

    # ---- Background color: AUTO (average color of cover) or FIXED ----
    if args.bg_mode == "auto":
        stat = ImageStat.Stat(cover)
        bg_rgb = tuple(int(round(c)) for c in stat.mean[:3])
    else:
        bg_rgb = hex_to_rgb(args.bg_color)

    canvas_w, canvas_h = args.canvas_width, args.canvas_height
    canvas = Image.new("RGBA", (canvas_w, canvas_h), bg_rgb + (255,))

    # ---- Resize cover to fit within canvas (leaving room for page-edge strip) ----
    max_cover_w = int(canvas_w * args.cover_width_frac) - args.pages
    max_cover_h = int(canvas_h * args.cover_height_frac)
    ratio = min(max_cover_w / cover.width, max_cover_h / cover.height)
    new_size = (max(1, int(cover.width * ratio)), max(1, int(cover.height * ratio)))
    cover_resized = cover.resize(new_size, Image.LANCZOS)

    # ---- Page-edge effect (left side by default, for Urdu/RTL books) ----
    cover_with_pages = add_page_edge_effect(cover_resized, args.pages, bg_rgb, side=args.pages_side)
    cw, ch = cover_with_pages.size

    x = (canvas_w - cw) // 2
    y = (canvas_h - ch) // 2 - args.vertical_shift

    # ---- Realistic drop shadow: two layers combined (ambient + contact) ----
    # Real shadows aren't one flat blob — they're a soft, wide "ambient" haze
    # plus a tighter, slightly darker "contact" shadow right at the object's edge.
    # Combining both gives a natural sense of depth instead of a flat gray bar.
    angle_rad = math.radians(args.shadow_angle)

    def make_shadow_layer(distance, blur, opacity):
        x_off = -int(distance * math.cos(angle_rad))
        y_off = int(distance * math.sin(angle_rad))
        pad = blur * 3  # room for the blur to fade outward, not get clipped
        shadow = Image.new("RGBA", (cw + pad * 2, ch + pad * 2), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).rectangle([pad, pad, pad + cw, pad + ch], fill=(0, 0, 0, opacity))
        shadow = shadow.filter(ImageFilter.GaussianBlur(blur))
        return shadow, x_off - pad, y_off - pad

    # Ambient: wide spread, very soft, faint
    ambient_shadow, ax, ay = make_shadow_layer(
        distance=args.shadow_distance * 1.6,
        blur=max(1, int(args.shadow_blur * 2.2)),
        opacity=int(args.shadow_opacity * 0.4),
    )
    # Contact: tight, closer to the cover, a touch stronger
    contact_shadow, cx, cy = make_shadow_layer(
        distance=max(3, int(args.shadow_distance * 0.35)),
        blur=max(3, int(args.shadow_blur * 0.55)),
        opacity=int(args.shadow_opacity * 0.85),
    )

    # Ambient first (underneath), then contact on top — gives natural layered depth
    canvas.paste(ambient_shadow, (x + ax, y + ay), ambient_shadow)
    canvas.paste(contact_shadow, (x + cx, y + cy), contact_shadow)

    canvas.paste(cover_with_pages.convert("RGBA"), (x, y), cover_with_pages.convert("RGBA"))

    # ---- Watermark text (bottom-center, like reference program) ----
    if args.watermark_text:
        draw = ImageDraw.Draw(canvas)
        watermark_color = hex_to_rgb(args.watermark_color) + (255,)
        try:
            bbox = draw.textbbox((0, 0), args.watermark_text, font=font)
            text_w, text_h = bbox[2] - bbox[0], bbox[3] - bbox[1]
        except AttributeError:
            text_w, text_h = font.getsize(args.watermark_text)

        wm_x = (canvas_w - text_w) // 2
        remaining_bottom_space = canvas_h - (y + ch)
        wm_y = (y + ch) + (remaining_bottom_space - text_h) // 2 - 10
        draw.text((wm_x, wm_y), args.watermark_text, font=font, fill=watermark_color)

    final_image = canvas.convert("RGB")

    save_kwargs = {}
    if args.format == "webp":
        save_kwargs.update(dict(format="WEBP", quality=88, method=6))
    elif args.format in ("jpg", "jpeg"):
        save_kwargs.update(dict(format="JPEG", quality=95))
    else:
        save_kwargs.update(dict(format="PNG"))

    final_image.save(output_path, **save_kwargs)


def main():
    parser = argparse.ArgumentParser(description="Generate styled book-mockup thumbnails from a folder of covers.")
    parser.add_argument("--input", default=r"C:\Users\PCS\Downloads\thumbnails", help="Input folder containing cover images")
    parser.add_argument("--output", default=r"C:\Users\PCS\Downloads\thumbnails", help="Output folder for generated thumbnails")

    parser.add_argument("--canvas-width", type=int, default=1200)
    parser.add_argument("--canvas-height", type=int, default=800)

    parser.add_argument("--bg-mode", choices=["auto", "fixed"], default="auto",
                         help="'auto' = cover ke average color se background (default), 'fixed' = --bg-color use hoga")
    parser.add_argument("--bg-color", type=str, default="#cbae87", help="Sirf --bg-mode fixed ke sath")

    parser.add_argument("--cover-width-frac", type=float, default=0.5, help="Cover ki max width canvas ke % mein")
    parser.add_argument("--cover-height-frac", type=float, default=0.82, help="Cover ki max height canvas ke % mein")
    parser.add_argument("--vertical-shift", type=int, default=15, help="Cover ko thora upar shift karne ke liye pixels")

    parser.add_argument("--pages", type=int, default=14, help="Page-edge thickness in pixels (default 14)")
    parser.add_argument("--pages-side", choices=["left", "right"], default="left",
                         help="Page-edge effect kis side (default left, Urdu/RTL books ke liye)")

    parser.add_argument("--shadow-angle", type=float, default=37)
    parser.add_argument("--shadow-distance", type=int, default=35)
    parser.add_argument("--shadow-blur", type=int, default=20)
    parser.add_argument("--shadow-opacity", type=int, default=170)

    parser.add_argument("--watermark-text", type=str, default="", help="Watermark text (khali chore to watermark nahi lagega)")
    parser.add_argument("--watermark-font", type=str, default="", help="Custom .ttf/.otf font path")
    parser.add_argument("--watermark-size", type=int, default=35)
    parser.add_argument("--watermark-color", type=str, default="#ffffff")

    parser.add_argument("--no-enhance", action="store_true", help="Color/brightness/contrast enhancement band karne ke liye")
    parser.add_argument("--format", choices=["webp", "jpg", "png"], default="webp")
    parser.add_argument("--suffix", type=str, default="_thumbnail")

    args = parser.parse_args()

    if not os.path.isdir(args.input):
        print(f"Error: input folder '{args.input}' nahi mila.")
        sys.exit(1)

    os.makedirs(args.output, exist_ok=True)

    font = load_font(args.watermark_font or None, args.watermark_size) if args.watermark_text else None

    files = [f for f in sorted(os.listdir(args.input)) if f.lower().endswith(SUPPORTED_EXT)]
    if not files:
        print(f"'{args.input}' mein koi supported image nahi mili ({', '.join(SUPPORTED_EXT)}).")
        sys.exit(0)

    print(f"{len(files)} cover(s) mil gaye. Thumbnails generate ho rahe hain...")

    ext_map = {"webp": ".webp", "jpg": ".jpg", "png": ".png"}
    counter = 0
    for fname in files:
        in_path = os.path.join(args.input, fname)
        base_name, _ = os.path.splitext(fname)
        out_path = os.path.join(args.output, f"{base_name}{args.suffix}{ext_map[args.format]}")
        try:
            generate_thumbnail(in_path, out_path, args, font)
            counter += 1
            print(f"  ✔ {fname} -> {os.path.basename(out_path)}")
        except Exception as e:
            print(f"  ✘ {fname} per error aaya: {e}")

    print(f"\nDone! Total {counter} thumbnails ban gaye.")
    print(f"Output folder: {args.output}")


if __name__ == "__main__":
    main()
