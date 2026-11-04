#!/usr/bin/env python3
"""
Combined Pipeline: Book-Edge Effect + Thumbnail Generator
------------------------------------------------------------
Yeh ek hi program mein do steps karta hai:

  STEP 1: COVERS_FOLDER mein jitni bhi original novel covers hain,
          un sab par "book edge" (Multiply blend) effect lagata hai
          aur result COVERS_FOLDER/output/ mein save karta hai.

  STEP 2: STEP 1 wale output covers ko liya jaata hai aur un par
          "book mockup" style thumbnail banaya jaata hai (background,
          page-edges, shadow, watermark waghera) — result
          COVERS_FOLDER/thumbnails/ mein save hota hai.

Bas neeche "SETTINGS" section mein apne paths/values daal do aur
seedha "python full_pipeline.py" chala do.
"""

import math
import os
import random
import sys

from PIL import (
    Image,
    ImageChops,
    ImageDraw,
    ImageEnhance,
    ImageFilter,
    ImageFont,
    ImageOps,
    ImageStat,
)

# =====================================================================
# SETTINGS — yahan apni values daalo
# =====================================================================

# --- Step 1: Book edge effect settings ---
OVERLAY_PATH = r"C:\Users\PCS\Downloads\pixelcut-export (1).png"  # white/edge wali sample image
COVERS_FOLDER = r"C:\Users\PCS\Downloads\nemrah ahmed - Copy"                 # jis folder mein saray original covers hain

# --- Folder names (COVERS_FOLDER ke andar hi banenge) ---
EFFECT_OUTPUT_FOLDER_NAME = "output"        # Step 1 ka result yahan jayega
THUMBNAIL_FOLDER_NAME = "thumbnails"        # Step 2 ka result yahan jayega

# --- Step 2: Thumbnail generator settings ---
CANVAS_WIDTH = 1200
CANVAS_HEIGHT = 800

BG_MODE = "auto"              # "auto" ya "fixed"
BG_COLOR = "#cbae87"          # sirf BG_MODE = "fixed" ke sath istemal hoga

COVER_WIDTH_FRAC = 0.5
COVER_HEIGHT_FRAC = 0.82
VERTICAL_SHIFT = 15

PAGES_THICKNESS = 14
PAGES_SIDE = "left"           # "left" ya "right" (Urdu novels ke liye "left" default)

SHADOW_ANGLE = 37
SHADOW_DISTANCE = 35
SHADOW_BLUR = 20
SHADOW_OPACITY = 170

WATERMARK_TEXT = ""           # khali rakho to watermark nahi lagega
WATERMARK_FONT = ""           # custom .ttf/.otf path, ya khali chore do
WATERMARK_SIZE = 35
WATERMARK_COLOR = "#ffffff"

NO_ENHANCE = False            # True karo to color/brightness/contrast enhancement band ho jayega
OUTPUT_FORMAT = "webp"        # "webp" / "jpg" / "png"
FILENAME_SUFFIX = "_thumbnail"

# =====================================================================

VALID_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff")


# ---------------------------------------------------------------------
# STEP 1: Book edge (multiply) effect
# ---------------------------------------------------------------------

def apply_multiply_effect(cover_path: str, overlay: Image.Image, output_path: str) -> None:
    cover = Image.open(cover_path).convert("RGB")
    overlay_resized = overlay.resize(cover.size, Image.LANCZOS)
    result = ImageChops.multiply(cover, overlay_resized)
    result.save(output_path, quality=95)


def run_step1_book_edge_effect() -> str:
    """Saaray covers par book-edge effect lagata hai. Output folder path return karta hai."""
    output_folder = os.path.join(COVERS_FOLDER, EFFECT_OUTPUT_FOLDER_NAME)
    os.makedirs(output_folder, exist_ok=True)

    overlay = Image.open(OVERLAY_PATH).convert("RGB")

    covers = [
        f for f in sorted(os.listdir(COVERS_FOLDER))
        if f.lower().endswith(VALID_EXTENSIONS)
    ]

    if not covers:
        print(f"[Step 1] '{COVERS_FOLDER}' mein koi cover image nahi mili.")
        return output_folder

    print(f"[Step 1] Total {len(covers)} covers mil gaye. Book-edge effect laga rahe hain...")

    for filename in covers:
        cover_path = os.path.join(COVERS_FOLDER, filename)
        name_without_ext = os.path.splitext(filename)[0]
        out_path = os.path.join(output_folder, f"{name_without_ext}.jpg")

        try:
            apply_multiply_effect(cover_path, overlay, out_path)
            print(f"  [OK] {filename} -> {out_path}")
        except Exception as e:
            print(f"  [GALTI] {filename} par kaam nahi hua: {e}")

    print(f"[Step 1] Mukammal! Effect wale covers yahan hain: {output_folder}\n")
    return output_folder


# ---------------------------------------------------------------------
# STEP 2: Thumbnail generator
# ---------------------------------------------------------------------

def hex_to_rgb(hex_color: str):
    hex_color = hex_color.lstrip("#")
    return tuple(int(hex_color[i:i + 2], 16) for i in (0, 2, 4))


def add_page_edge_effect(cover: Image.Image, pages_thickness: int, base_color, side="left"):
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
    for fallback in ("DejaVuSans-Bold.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(fallback, size)
        except IOError:
            continue
    return ImageFont.load_default()


def generate_thumbnail(input_path, output_path, font):
    cover = Image.open(input_path)
    cover = ImageOps.exif_transpose(cover)
    cover = cover.convert("RGB")

    if not NO_ENHANCE:
        cover = ImageEnhance.Color(cover).enhance(1.3)
        cover = ImageEnhance.Brightness(cover).enhance(1.1)
        cover = ImageEnhance.Contrast(cover).enhance(1.25)

    if BG_MODE == "auto":
        stat = ImageStat.Stat(cover)
        bg_rgb = tuple(int(round(c)) for c in stat.mean[:3])
    else:
        bg_rgb = hex_to_rgb(BG_COLOR)

    canvas_w, canvas_h = CANVAS_WIDTH, CANVAS_HEIGHT
    canvas = Image.new("RGBA", (canvas_w, canvas_h), bg_rgb + (255,))

    max_cover_w = int(canvas_w * COVER_WIDTH_FRAC) - PAGES_THICKNESS
    max_cover_h = int(canvas_h * COVER_HEIGHT_FRAC)
    ratio = min(max_cover_w / cover.width, max_cover_h / cover.height)
    new_size = (max(1, int(cover.width * ratio)), max(1, int(cover.height * ratio)))
    cover_resized = cover.resize(new_size, Image.LANCZOS)

    cover_with_pages = add_page_edge_effect(cover_resized, PAGES_THICKNESS, bg_rgb, side=PAGES_SIDE)
    cw, ch = cover_with_pages.size

    x = (canvas_w - cw) // 2
    y = (canvas_h - ch) // 2 - VERTICAL_SHIFT

    angle_rad = math.radians(SHADOW_ANGLE)

    def make_shadow_layer(distance, blur, opacity):
        x_off = -int(distance * math.cos(angle_rad))
        y_off = int(distance * math.sin(angle_rad))
        pad = blur * 3
        shadow = Image.new("RGBA", (cw + pad * 2, ch + pad * 2), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).rectangle([pad, pad, pad + cw, pad + ch], fill=(0, 0, 0, opacity))
        shadow = shadow.filter(ImageFilter.GaussianBlur(blur))
        return shadow, x_off - pad, y_off - pad

    ambient_shadow, ax, ay = make_shadow_layer(
        distance=SHADOW_DISTANCE * 1.6,
        blur=max(1, int(SHADOW_BLUR * 2.2)),
        opacity=int(SHADOW_OPACITY * 0.4),
    )
    contact_shadow, cx, cy = make_shadow_layer(
        distance=max(3, int(SHADOW_DISTANCE * 0.35)),
        blur=max(3, int(SHADOW_BLUR * 0.55)),
        opacity=int(SHADOW_OPACITY * 0.85),
    )

    canvas.paste(ambient_shadow, (x + ax, y + ay), ambient_shadow)
    canvas.paste(contact_shadow, (x + cx, y + cy), contact_shadow)

    canvas.paste(cover_with_pages.convert("RGBA"), (x, y), cover_with_pages.convert("RGBA"))

    if WATERMARK_TEXT:
        draw = ImageDraw.Draw(canvas)
        watermark_color = hex_to_rgb(WATERMARK_COLOR) + (255,)
        try:
            bbox = draw.textbbox((0, 0), WATERMARK_TEXT, font=font)
            text_w, text_h = bbox[2] - bbox[0], bbox[3] - bbox[1]
        except AttributeError:
            text_w, text_h = font.getsize(WATERMARK_TEXT)

        wm_x = (canvas_w - text_w) // 2
        remaining_bottom_space = canvas_h - (y + ch)
        wm_y = (y + ch) + (remaining_bottom_space - text_h) // 2 - 10
        draw.text((wm_x, wm_y), WATERMARK_TEXT, font=font, fill=watermark_color)

    final_image = canvas.convert("RGB")

    save_kwargs = {}
    if OUTPUT_FORMAT == "webp":
        save_kwargs.update(dict(format="WEBP", quality=88, method=6))
    elif OUTPUT_FORMAT in ("jpg", "jpeg"):
        save_kwargs.update(dict(format="JPEG", quality=95))
    else:
        save_kwargs.update(dict(format="PNG"))

    final_image.save(output_path, **save_kwargs)


def run_step2_thumbnail_generator(input_folder: str) -> None:
    """Step 1 ke output covers par thumbnail generator chalata hai."""
    thumbnails_folder = os.path.join(COVERS_FOLDER, THUMBNAIL_FOLDER_NAME)
    os.makedirs(thumbnails_folder, exist_ok=True)

    if not os.path.isdir(input_folder):
        print(f"[Step 2] Error: input folder '{input_folder}' nahi mila.")
        return

    font = load_font(WATERMARK_FONT or None, WATERMARK_SIZE) if WATERMARK_TEXT else None

    files = [f for f in sorted(os.listdir(input_folder)) if f.lower().endswith(VALID_EXTENSIONS)]
    if not files:
        print(f"[Step 2] '{input_folder}' mein koi supported image nahi mili.")
        return

    print(f"[Step 2] {len(files)} cover(s) mil gaye. Thumbnails generate ho rahe hain...")

    ext_map = {"webp": ".webp", "jpg": ".jpg", "png": ".png"}
    counter = 0
    for fname in files:
        in_path = os.path.join(input_folder, fname)
        base_name, _ = os.path.splitext(fname)
        out_path = os.path.join(thumbnails_folder, f"{base_name}{FILENAME_SUFFIX}{ext_map[OUTPUT_FORMAT]}")
        try:
            generate_thumbnail(in_path, out_path, font)
            counter += 1
            print(f"  [OK] {fname} -> {os.path.basename(out_path)}")
        except Exception as e:
            print(f"  [GALTI] {fname} par error aaya: {e}")

    print(f"\n[Step 2] Mukammal! Total {counter} thumbnails ban gaye.")
    print(f"[Step 2] Output folder: {thumbnails_folder}")


# ---------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------

def main():
    if not os.path.isdir(COVERS_FOLDER):
        print(f"Error: COVERS_FOLDER '{COVERS_FOLDER}' nahi mila.")
        sys.exit(1)

    effect_output_folder = run_step1_book_edge_effect()
    run_step2_thumbnail_generator(effect_output_folder)


if __name__ == "__main__":
    main()
