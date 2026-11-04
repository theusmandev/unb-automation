
import os
import math
import numpy as np
from PIL import Image, ImageEnhance, ImageStat, ImageDraw, ImageFilter, ImageFont

# ────────────────────────────────────────────────
#                 Input & Output
# ────────────────────────────────────────────────
input_folder = r"C:\Users\PCS\Downloads\thumbnails"
output_folder = os.path.join(input_folder, 'thumbnails_1200x800')
os.makedirs(output_folder, exist_ok=True)

# Clean output folder (except existing .webp files)
for f in os.listdir(output_folder):
    file_path = os.path.join(output_folder, f)
    if os.path.isfile(file_path) and not f.lower().endswith('.webp'):
        os.remove(file_path)

# Canvas size
thumb_width = 1200
thumb_height = 800
thumb_size = (thumb_width, thumb_height)

# Watermark Settings
watermark_text = "U R D U F I C T I O N B A N K . C O M"
font_path = r"E:\unb-workstation\fonts\ahkio-font\ahkio-light.otf"

try:
    font = ImageFont.truetype(font_path, 35)
except IOError:
    print("Font nahi mila! Default font use kar raha hun.")
    font = ImageFont.load_default()

# ────────────────────────────────────────────────
#   Realism helpers: clean flat-pastel product-shot
#   look -> subtle 3D turn + page edge + soft shadow
# ────────────────────────────────────────────────

def make_pastel_background(cover, size):
    """Flat background using the cover's plain average color, same as the
    original program's logic (no lightening/tinting)."""
    stat = ImageStat.Stat(cover.convert("RGB"))
    avg_color = tuple(int(c) for c in stat.mean[:3])
    return Image.new("RGB", size, avg_color)


def add_edge_line(cover, side="right", offset_ratio=0.014, line_width=2, darkness=75):
    """A crisp thin line a couple of pixels in from one edge, like the
    subtle fold/crease real hardcover book photos show at the spine —
    distinct from the soft gradient shading, which alone reads as blurry
    rather than as an actual edge."""
    cover = cover.convert("RGBA")
    w, h = cover.size
    x = int(w * (1 - offset_ratio)) if side == "right" else int(w * offset_ratio)
    draw = ImageDraw.Draw(cover)
    draw.line([(x, 0), (x, h)], fill=(0, 0, 0, darkness), width=line_width)
    hx = x - line_width - 1 if side == "right" else x + line_width + 1
    draw.line([(hx, 0), (hx, h)], fill=(255, 255, 255, 40), width=1)
    return cover


def add_spine_shading(cover, width_ratio=0.02, max_alpha=45, rtl=True):
    """A very subtle dark gradient right where the cover meets the page
    edge, so that boundary doesn't look like a flat pasted seam."""
    cover = cover.convert("RGBA")
    w, h = cover.size
    spine_w = max(3, int(w * width_ratio))
    grad = Image.new("L", (spine_w, h), 0)
    gdraw = ImageDraw.Draw(grad)
    for i in range(spine_w):
        col = (spine_w - 1 - i) if rtl else i
        alpha = int(max_alpha * (1 - col / spine_w))
        gdraw.line([(i, 0), (i, h)], fill=alpha)
    shadow_layer = Image.new("RGBA", cover.size, (0, 0, 0, 0))
    black = Image.new("RGBA", (spine_w, h), (0, 0, 0, 255))
    spine_x = w - spine_w if rtl else 0
    shadow_layer.paste(black, (spine_x, 0), grad)
    cover.alpha_composite(shadow_layer)
    return cover


def add_page_edge(cover, thickness=10, side="left"):
    """Attaches a thin paper-edge (page block) to one side of the cover,
    so it reads as a closed book seen slightly from the side. side="left"
    for Urdu/Arabic novels (spine binds on the right, pages fan to the
    left); side="right" for LTR-language covers."""
    cover = cover.convert("RGBA")
    w, h = cover.size
    canvas = Image.new("RGBA", (w + thickness, h), (0, 0, 0, 0))
    page_color = (238, 233, 219, 255)
    shade_color = (206, 197, 174, 255)
    draw = ImageDraw.Draw(canvas)

    if side == "left":
        draw.rectangle([0, 0, thickness, h], fill=page_color)
        for i in range(0, thickness, 2):
            col = shade_color if (i % 4 == 0) else page_color
            draw.line([(i, 0), (i, h)], fill=col)
        cover_pos = (thickness, 0)
    else:
        draw.rectangle([w, 0, w + thickness, h], fill=page_color)
        for i in range(0, thickness, 2):
            col = shade_color if (i % 4 == 0) else page_color
            draw.line([(w + i, 0), (w + i, h)], fill=col)
        cover_pos = (0, 0)

    canvas.alpha_composite(cover, cover_pos)
    return canvas


def find_coeffs(dest_pts, src_pts):
    """Solves for PIL's PERSPECTIVE transform coefficients that map the
    four dest_pts corners (in the output) back to src_pts (in the source)."""
    matrix = []
    for p1, p2 in zip(dest_pts, src_pts):
        matrix.append([p2[0], p2[1], 1, 0, 0, 0, -p1[0] * p2[0], -p1[0] * p2[1]])
        matrix.append([0, 0, 0, p2[0], p2[1], 1, -p1[1] * p2[0], -p1[1] * p2[1]])
    A = np.array(matrix, dtype=float)
    B = np.array(dest_pts, dtype=float).reshape(8)
    res = np.linalg.solve(A, B)
    return res.reshape(8)


def tilt_book(img, taper=0.06, hinge="right"):
    """A subtle 3D turn: the hinge edge (spine) stays full height while
    the opposite edge (page edge) tapers inward top & bottom -- the same
    effect as a CSS 'perspective + rotateY' book-cover hover, and exactly
    what a book photographed turned slightly away from the camera looks
    like. hinge="right" for Urdu/Arabic novels (spine on the right)."""
    img = img.convert("RGBA")
    w, h = img.size
    src = [(0, 0), (w, 0), (w, h), (0, h)]
    if hinge == "right":
        dest = [(0, h * taper), (w, 0), (w, h), (0, h * (1 - taper))]
    else:
        dest = [(0, 0), (w, h * taper), (w, h * (1 - taper)), (0, h)]
    coeffs = find_coeffs(dest, src)
    return img.transform((w, h), Image.PERSPECTIVE, coeffs, Image.BICUBIC,
                          fillcolor=(0, 0, 0, 0))


# For Urdu/Arabic novel covers the spine binds on the RIGHT, so the page
# edge and 3D taper belong on the LEFT. Flip to "right"/"left" for
# LTR-language covers.
PAGES_SIDE = "left"


def make_realistic_book(cover, pages_side=PAGES_SIDE):
    """Runs a flat cover through subtle edge-shading -> gentle 3D turn,
    producing a clean, understated product-photo look (matte, near-frontal,
    only a hint of depth) rather than a flat poster."""
    hinge = "right" if pages_side == "left" else "left"
    book = add_spine_shading(cover, rtl=(pages_side == "right"))
    book = add_edge_line(book, side=hinge)
    book = tilt_book(book, hinge=hinge)
    return book


def make_silhouette_shadow(book, offset=(18, 20), blur=28, opacity=85):
    """Builds a soft drop shadow shaped like the book's own silhouette
    instead of a plain rectangle, so it grounds the book naturally."""
    alpha = book.split()[-1]
    shadow = Image.new("RGBA", book.size, (0, 0, 0, 0))
    black = Image.new("RGBA", book.size, (0, 0, 0, opacity))
    shadow.paste(black, (0, 0), alpha)
    shadow = shadow.filter(ImageFilter.GaussianBlur(blur))
    return shadow, offset


# ────────────────────────────────────────────────
#              Main Processing Loop
# ────────────────────────────────────────────────

counter = 0
for filename in os.listdir(input_folder):
    if not filename.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
        continue

    img_path = os.path.join(input_folder, filename)
    try:
        img = Image.open(img_path).convert("RGB")
    except Exception:
        print(f"Skip: {filename} (open error)")
        continue

    counter += 1

    # Enhance
    img = ImageEnhance.Color(img).enhance(1.3)
    img = ImageEnhance.Brightness(img).enhance(1.1)
    img = ImageEnhance.Contrast(img).enhance(1.25)

    # Average-color background (same logic as original program)
    background = make_pastel_background(img, thumb_size)

    # Resize cover to fit the canvas
    max_cover_width = int(thumb_width * 0.42)
    max_cover_height = int(thumb_height * 0.78)
    img.thumbnail((max_cover_width, max_cover_height), Image.LANCZOS)

    # Build the gently-turned "realistic book" version of this cover
    book = make_realistic_book(img)

    # Center position
    x = (thumb_width - book.width) // 2
    y = (thumb_height - book.height) // 2

    # Shadow shaped to the book's own silhouette
    shadow, (sx, sy) = make_silhouette_shadow(book)

    # Composite layers
    composite = background.convert("RGBA")
    composite.alpha_composite(shadow, (x + sx, y + sy))
    composite.alpha_composite(book, (x, y))

    # Watermark
    draw = ImageDraw.Draw(composite)
    text_color = (255, 255, 255, 255)

    try:
        bbox = draw.textbbox((0, 0), watermark_text, font=font)
        text_w = bbox[2] - bbox[0]
        text_h = bbox[3] - bbox[1]
    except AttributeError:
        text_w, text_h = font.getsize(watermark_text)

    wm_x = (thumb_width - text_w) // 2
    wm_y = thumb_height - text_h - 30
    # subtle shadow behind the watermark text so it stays legible on busy backgrounds
    draw.text((wm_x + 1, wm_y + 1), watermark_text, font=font, fill=(0, 0, 0, 140))
    draw.text((wm_x, wm_y), watermark_text, font=font, fill=text_color)

    # Save with ORIGINAL filename + suffix
    final_image = composite.convert("RGB")
    base_name = os.path.splitext(filename)[0]
    output_filename = f"{base_name}_(www.urdunovelbanks.com).webp"
    output_path = os.path.join(output_folder, output_filename)
    final_image.save(output_path, format="WEBP", optimize=True, quality=88)

    print(f"Generated: {output_filename}")

print(f"\nDone! Total {counter} thumbnails ban gaye.")
print(f"Output folder: {output_folder}")






















# import os
# import math
# import numpy as np
# from PIL import Image, ImageEnhance, ImageStat, ImageDraw, ImageFilter, ImageFont

# # ────────────────────────────────────────────────
# #                 Input & Output
# # ────────────────────────────────────────────────
# input_folder = r"C:\Users\PCS\Downloads\thumbnails"
# output_folder = os.path.join(input_folder, 'thumbnails_1200x800')
# os.makedirs(output_folder, exist_ok=True)

# # Clean output folder (except existing .webp files)
# for f in os.listdir(output_folder):
#     file_path = os.path.join(output_folder, f)
#     if os.path.isfile(file_path) and not f.lower().endswith('.webp'):
#         os.remove(file_path)

# # Canvas size
# thumb_width = 1200
# thumb_height = 800
# thumb_size = (thumb_width, thumb_height)

# # Watermark Settings
# watermark_text = "U R D U F I C T I O N B A N K . C O M"
# font_path = r"E:\unb-workstation\fonts\ahkio-font\ahkio-light.otf"

# try:
#     font = ImageFont.truetype(font_path, 35)
# except IOError:
#     print("Font nahi mila! Default font use kar raha hun.")
#     font = ImageFont.load_default()

# # ────────────────────────────────────────────────
# #   Realism helpers: clean flat-pastel product-shot
# #   look -> subtle 3D turn + page edge + soft shadow
# # ────────────────────────────────────────────────

# def make_pastel_background(cover, size):
#     """Flat background using the cover's plain average color."""
#     stat = ImageStat.Stat(cover.convert("RGB"))
#     avg_color = tuple(int(c) for c in stat.mean[:3])
#     return Image.new("RGB", size, avg_color)


# def add_edge_line(cover, side="right", offset_ratio=0.014, line_width=2, darkness=75):
#     """A crisp thin line a couple of pixels in from the spine edge, like the
#     subtle fold real hardcover book photos show at the binding."""
#     cover = cover.convert("RGBA")
#     w, h = cover.size
#     x = int(w * (1 - offset_ratio)) if side == "right" else int(w * offset_ratio)
#     draw = ImageDraw.Draw(cover)
#     draw.line([(x, 0), (x, h)], fill=(0, 0, 0, darkness), width=line_width)
#     hx = x - line_width - 1 if side == "right" else x + line_width + 1
#     draw.line([(hx, 0), (hx, h)], fill=(255, 255, 255, 40), width=1)
#     return cover


# def add_spine_shading(cover, width_ratio=0.02, max_alpha=45, rtl=True):
#     """A subtle dark gradient right at the spine edge, so that edge
#     doesn't read as a flat pasted seam. rtl=True shades the RIGHT edge
#     (used when the spine/hinge is on the right), rtl=False shades the LEFT."""
#     cover = cover.convert("RGBA")
#     w, h = cover.size
#     spine_w = max(3, int(w * width_ratio))
#     grad = Image.new("L", (spine_w, h), 0)
#     gdraw = ImageDraw.Draw(grad)
#     for i in range(spine_w):
#         col = (spine_w - 1 - i) if rtl else i
#         alpha = int(max_alpha * (1 - col / spine_w))
#         gdraw.line([(i, 0), (i, h)], fill=alpha)
#     shadow_layer = Image.new("RGBA", cover.size, (0, 0, 0, 0))
#     black = Image.new("RGBA", (spine_w, h), (0, 0, 0, 255))
#     spine_x = w - spine_w if rtl else 0
#     shadow_layer.paste(black, (spine_x, 0), grad)
#     cover.alpha_composite(shadow_layer)
#     return cover


# def add_page_edge(cover, thickness=10, side="left"):
#     """Attaches a thin paper-edge (page block) to one side of the cover,
#     so it reads as a closed book seen slightly from the side. side="left"
#     for Urdu/Arabic novels (spine binds on the right, pages fan to the
#     left); side="right" for LTR-language covers."""
#     cover = cover.convert("RGBA")
#     w, h = cover.size
#     canvas = Image.new("RGBA", (w + thickness, h), (0, 0, 0, 0))
#     page_color = (238, 233, 219, 255)
#     shade_color = (206, 197, 174, 255)
#     draw = ImageDraw.Draw(canvas)

#     if side == "left":
#         draw.rectangle([0, 0, thickness, h], fill=page_color)
#         for i in range(0, thickness, 2):
#             col = shade_color if (i % 4 == 0) else page_color
#             draw.line([(i, 0), (i, h)], fill=col)
#         cover_pos = (thickness, 0)
#     else:
#         draw.rectangle([w, 0, w + thickness, h], fill=page_color)
#         for i in range(0, thickness, 2):
#             col = shade_color if (i % 4 == 0) else page_color
#             draw.line([(w + i, 0), (w + i, h)], fill=col)
#         cover_pos = (0, 0)

#     canvas.alpha_composite(cover, cover_pos)
#     return canvas


# def find_coeffs(dest_pts, src_pts):
#     """Solves for PIL's PERSPECTIVE transform coefficients that map the
#     four dest_pts corners (in the output) back to src_pts (in the source)."""
#     matrix = []
#     for p1, p2 in zip(dest_pts, src_pts):
#         matrix.append([p2[0], p2[1], 1, 0, 0, 0, -p1[0] * p2[0], -p1[0] * p2[1]])
#         matrix.append([0, 0, 0, p2[0], p2[1], 1, -p1[1] * p2[0], -p1[1] * p2[1]])
#     A = np.array(matrix, dtype=float)
#     B = np.array(dest_pts, dtype=float).reshape(8)
#     res = np.linalg.solve(A, B)
#     return res.reshape(8)


# def tilt_book(img, taper=0.035, hinge="right"):
#     """A subtle 3D turn: the hinge edge (spine) stays full height while
#     the opposite edge (page edge) tapers inward top & bottom -- a book
#     photographed turned very slightly away from the camera. hinge="right"
#     for Urdu/Arabic novels (spine on the right)."""
#     img = img.convert("RGBA")
#     w, h = img.size
#     src = [(0, 0), (w, 0), (w, h), (0, h)]
#     if hinge == "right":
#         dest = [(0, h * taper), (w, 0), (w, h), (0, h * (1 - taper))]
#     else:
#         dest = [(0, 0), (w, h * taper), (w, h * (1 - taper)), (0, h)]
#     coeffs = find_coeffs(dest, src)
#     return img.transform((w, h), Image.PERSPECTIVE, coeffs, Image.BICUBIC,
#                           fillcolor=(0, 0, 0, 0))


# # For Urdu/Arabic novel covers the spine binds on the RIGHT, so the page
# # edge and 3D taper belong on the LEFT. Flip to "right"/"left" for
# # LTR-language covers.
# PAGES_SIDE = "left"


# def make_realistic_book(cover, pages_side=PAGES_SIDE):
#     """Runs a flat cover through spine shading -> page-edge attach ->
#     crisp hinge line -> gentle 3D turn, producing the clean, understated
#     product-photo look (matte, near-frontal, only a hint of depth)."""
#     hinge = "right" if pages_side == "left" else "left"
#     book = add_spine_shading(cover, rtl=(hinge == "right"))
#     book = add_page_edge(book, side=pages_side)
#     book = add_edge_line(book, side=hinge)
#     book = tilt_book(book, hinge=hinge)
#     return book


# def make_silhouette_shadow(book, offset=(18, 20), blur=28, opacity=85):
#     """Builds a soft drop shadow shaped like the book's own silhouette
#     instead of a plain rectangle, so it grounds the book naturally."""
#     alpha = book.split()[-1]
#     shadow = Image.new("RGBA", book.size, (0, 0, 0, 0))
#     black = Image.new("RGBA", book.size, (0, 0, 0, opacity))
#     shadow.paste(black, (0, 0), alpha)
#     shadow = shadow.filter(ImageFilter.GaussianBlur(blur))
#     return shadow, offset


# # ────────────────────────────────────────────────
# #              Main Processing Loop
# # ────────────────────────────────────────────────

# counter = 0
# for filename in os.listdir(input_folder):
#     if not filename.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
#         continue

#     img_path = os.path.join(input_folder, filename)
#     try:
#         img = Image.open(img_path).convert("RGB")
#     except Exception:
#         print(f"Skip: {filename} (open error)")
#         continue

#     counter += 1

#     # Enhance
#     img = ImageEnhance.Color(img).enhance(1.3)
#     img = ImageEnhance.Brightness(img).enhance(1.1)
#     img = ImageEnhance.Contrast(img).enhance(1.25)

#     # Average-color background
#     background = make_pastel_background(img, thumb_size)

#     # Resize cover to fit the canvas
#     max_cover_width = int(thumb_width * 0.42)
#     max_cover_height = int(thumb_height * 0.78)
#     img.thumbnail((max_cover_width, max_cover_height), Image.LANCZOS)

#     # Build the gently-turned "realistic book" version of this cover
#     book = make_realistic_book(img)

#     # Center position
#     x = (thumb_width - book.width) // 2
#     y = (thumb_height - book.height) // 2

#     # Shadow shaped to the book's own silhouette
#     shadow, (sx, sy) = make_silhouette_shadow(book)

#     # Composite layers
#     composite = background.convert("RGBA")
#     composite.alpha_composite(shadow, (x + sx, y + sy))
#     composite.alpha_composite(book, (x, y))

#     # Watermark
#     draw = ImageDraw.Draw(composite)
#     text_color = (255, 255, 255, 255)

#     try:
#         bbox = draw.textbbox((0, 0), watermark_text, font=font)
#         text_w = bbox[2] - bbox[0]
#         text_h = bbox[3] - bbox[1]
#     except AttributeError:
#         text_w, text_h = font.getsize(watermark_text)

#     wm_x = (thumb_width - text_w) // 2
#     wm_y = thumb_height - text_h - 30
#     # subtle shadow behind the watermark text so it stays legible on busy backgrounds
#     draw.text((wm_x + 1, wm_y + 1), watermark_text, font=font, fill=(0, 0, 0, 140))
#     draw.text((wm_x, wm_y), watermark_text, font=font, fill=text_color)

#     # Save with ORIGINAL filename + suffix
#     final_image = composite.convert("RGB")
#     base_name = os.path.splitext(filename)[0]
#     output_filename = f"{base_name}_(www.urdunovelbanks.com).webp"
#     output_path = os.path.join(output_folder, output_filename)
#     final_image.save(output_path, format="WEBP", optimize=True, quality=88)

#     print(f"Generated: {output_filename}")

# print(f"\nDone! Total {counter} thumbnails ban gaye.")
# print(f"Output folder: {output_folder}")








# import os
# import math
# import numpy as np
# from PIL import Image, ImageEnhance, ImageStat, ImageDraw, ImageFilter, ImageFont

# # ────────────────────────────────────────────────
# #                 Input & Output
# # ────────────────────────────────────────────────
# input_folder = r"C:\Users\PCS\Downloads\New folder"
# output_folder = os.path.join(input_folder, 'thumbnails_1200x800')
# os.makedirs(output_folder, exist_ok=True)

# # Clean output folder (except existing .webp files)
# for f in os.listdir(output_folder):
#     file_path = os.path.join(output_folder, f)
#     if os.path.isfile(file_path) and not f.lower().endswith('.webp'):
#         os.remove(file_path)

# # Canvas size
# thumb_width = 1200
# thumb_height = 800
# thumb_size = (thumb_width, thumb_height)

# # Watermark Settings
# watermark_text = "U R D U N O V E L B A N K S . C O M"
# font_path = r"E:\unb-workstation\fonts\ahkio-font\ahkio-light.otf"

# try:
#     font = ImageFont.truetype(font_path, 35)
# except IOError:
#     print("Font nahi mila! Default font use kar raha hun.")
#     font = ImageFont.load_default()

# # ────────────────────────────────────────────────
# #   Realism helpers: clean flat-pastel product-shot
# #   look -> subtle 3D turn + page edge + soft shadow
# # ────────────────────────────────────────────────

# def make_pastel_background(cover, size):
#     """Flat background using the cover's plain average color, same as the
#     original program's logic (no lightening/tinting)."""
#     stat = ImageStat.Stat(cover.convert("RGB"))
#     avg_color = tuple(int(c) for c in stat.mean[:3])
#     return Image.new("RGB", size, avg_color)


# def add_edge_line(cover, side="right", offset_ratio=0.014, line_width=2, darkness=75):
#     """A crisp thin line a couple of pixels in from one edge, like the
#     subtle fold/crease real hardcover book photos show at the spine —
#     distinct from the soft gradient shading, which alone reads as blurry
#     rather than as an actual edge."""
#     cover = cover.convert("RGBA")
#     w, h = cover.size
#     x = int(w * (1 - offset_ratio)) if side == "right" else int(w * offset_ratio)
#     draw = ImageDraw.Draw(cover)
#     draw.line([(x, 0), (x, h)], fill=(0, 0, 0, darkness), width=line_width)
#     hx = x - line_width - 1 if side == "right" else x + line_width + 1
#     draw.line([(hx, 0), (hx, h)], fill=(255, 255, 255, 40), width=1)
#     return cover


# def add_spine_shading(cover, width_ratio=0.02, max_alpha=45, rtl=True):
#     """A very subtle dark gradient right where the cover meets the page
#     edge, so that boundary doesn't look like a flat pasted seam."""
#     cover = cover.convert("RGBA")
#     w, h = cover.size
#     spine_w = max(3, int(w * width_ratio))
#     grad = Image.new("L", (spine_w, h), 0)
#     gdraw = ImageDraw.Draw(grad)
#     for i in range(spine_w):
#         col = (spine_w - 1 - i) if rtl else i
#         alpha = int(max_alpha * (1 - col / spine_w))
#         gdraw.line([(i, 0), (i, h)], fill=alpha)
#     shadow_layer = Image.new("RGBA", cover.size, (0, 0, 0, 0))
#     black = Image.new("RGBA", (spine_w, h), (0, 0, 0, 255))
#     spine_x = w - spine_w if rtl else 0
#     shadow_layer.paste(black, (spine_x, 0), grad)
#     cover.alpha_composite(shadow_layer)
#     return cover


# def add_page_edge(cover, thickness=10, side="left"):
#     """Attaches a thin paper-edge (page block) to one side of the cover,
#     so it reads as a closed book seen slightly from the side. side="left"
#     for Urdu/Arabic novels (spine binds on the right, pages fan to the
#     left); side="right" for LTR-language covers."""
#     cover = cover.convert("RGBA")
#     w, h = cover.size
#     canvas = Image.new("RGBA", (w + thickness, h), (0, 0, 0, 0))
#     page_color = (238, 233, 219, 255)
#     shade_color = (206, 197, 174, 255)
#     draw = ImageDraw.Draw(canvas)

#     if side == "left":
#         draw.rectangle([0, 0, thickness, h], fill=page_color)
#         for i in range(0, thickness, 2):
#             col = shade_color if (i % 4 == 0) else page_color
#             draw.line([(i, 0), (i, h)], fill=col)
#         cover_pos = (thickness, 0)
#     else:
#         draw.rectangle([w, 0, w + thickness, h], fill=page_color)
#         for i in range(0, thickness, 2):
#             col = shade_color if (i % 4 == 0) else page_color
#             draw.line([(w + i, 0), (w + i, h)], fill=col)
#         cover_pos = (0, 0)

#     canvas.alpha_composite(cover, cover_pos)
#     return canvas


# def find_coeffs(dest_pts, src_pts):
#     """Solves for PIL's PERSPECTIVE transform coefficients that map the
#     four dest_pts corners (in the output) back to src_pts (in the source)."""
#     matrix = []
#     for p1, p2 in zip(dest_pts, src_pts):
#         matrix.append([p2[0], p2[1], 1, 0, 0, 0, -p1[0] * p2[0], -p1[0] * p2[1]])
#         matrix.append([0, 0, 0, p2[0], p2[1], 1, -p1[1] * p2[0], -p1[1] * p2[1]])
#     A = np.array(matrix, dtype=float)
#     B = np.array(dest_pts, dtype=float).reshape(8)
#     res = np.linalg.solve(A, B)
#     return res.reshape(8)


# def tilt_book(img, taper=0.06, hinge="right"):
#     """A subtle 3D turn: the hinge edge (spine) stays full height while
#     the opposite edge (page edge) tapers inward top & bottom -- the same
#     effect as a CSS 'perspective + rotateY' book-cover hover, and exactly
#     what a book photographed turned slightly away from the camera looks
#     like. hinge="right" for Urdu/Arabic novels (spine on the right)."""
#     img = img.convert("RGBA")
#     w, h = img.size
#     src = [(0, 0), (w, 0), (w, h), (0, h)]
#     if hinge == "right":
#         dest = [(0, h * taper), (w, 0), (w, h), (0, h * (1 - taper))]
#     else:
#         dest = [(0, 0), (w, h * taper), (w, h * (1 - taper)), (0, h)]
#     coeffs = find_coeffs(dest, src)
#     return img.transform((w, h), Image.PERSPECTIVE, coeffs, Image.BICUBIC,
#                           fillcolor=(0, 0, 0, 0))


# # For Urdu/Arabic novel covers the spine binds on the RIGHT, so the page
# # edge and 3D taper belong on the LEFT. Flip to "right"/"left" for
# # LTR-language covers.
# PAGES_SIDE = "left"


# def make_realistic_book(cover, pages_side=PAGES_SIDE):
#     """Runs a flat cover through subtle edge-shading -> page-edge ->
#     gentle 3D turn, producing a clean, understated product-photo look
#     (matte, near-frontal, only a hint of depth) rather than a flat poster."""
#     hinge = "right" if pages_side == "left" else "left"
#     book = add_spine_shading(cover, rtl=(pages_side == "right"))
#     book = add_edge_line(book, side=hinge)
#     book = add_page_edge(book, side=pages_side)
#     book = tilt_book(book, hinge=hinge)
#     return book


# def make_silhouette_shadow(book, offset=(18, 20), blur=28, opacity=85):
#     """Builds a soft drop shadow shaped like the book's own silhouette
#     instead of a plain rectangle, so it grounds the book naturally."""
#     alpha = book.split()[-1]
#     shadow = Image.new("RGBA", book.size, (0, 0, 0, 0))
#     black = Image.new("RGBA", book.size, (0, 0, 0, opacity))
#     shadow.paste(black, (0, 0), alpha)
#     shadow = shadow.filter(ImageFilter.GaussianBlur(blur))
#     return shadow, offset


# # ────────────────────────────────────────────────
# #              Main Processing Loop
# # ────────────────────────────────────────────────

# counter = 0
# for filename in os.listdir(input_folder):
#     if not filename.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
#         continue

#     img_path = os.path.join(input_folder, filename)
#     try:
#         img = Image.open(img_path).convert("RGB")
#     except Exception:
#         print(f"Skip: {filename} (open error)")
#         continue

#     counter += 1

#     # Enhance
#     img = ImageEnhance.Color(img).enhance(1.3)
#     img = ImageEnhance.Brightness(img).enhance(1.1)
#     img = ImageEnhance.Contrast(img).enhance(1.25)

#     # Average-color background (same logic as original program)
#     background = make_pastel_background(img, thumb_size)

#     # Resize cover to fit the canvas
#     max_cover_width = int(thumb_width * 0.42)
#     max_cover_height = int(thumb_height * 0.78)
#     img.thumbnail((max_cover_width, max_cover_height), Image.LANCZOS)

#     # Build the gently-turned "realistic book" version of this cover
#     book = make_realistic_book(img)

#     # Center position
#     x = (thumb_width - book.width) // 2
#     y = (thumb_height - book.height) // 2

#     # Shadow shaped to the book's own silhouette
#     shadow, (sx, sy) = make_silhouette_shadow(book)

#     # Composite layers
#     composite = background.convert("RGBA")
#     composite.alpha_composite(shadow, (x + sx, y + sy))
#     composite.alpha_composite(book, (x, y))

#     # Watermark
#     draw = ImageDraw.Draw(composite)
#     text_color = (255, 255, 255, 255)

#     try:
#         bbox = draw.textbbox((0, 0), watermark_text, font=font)
#         text_w = bbox[2] - bbox[0]
#         text_h = bbox[3] - bbox[1]
#     except AttributeError:
#         text_w, text_h = font.getsize(watermark_text)

#     wm_x = (thumb_width - text_w) // 2
#     wm_y = thumb_height - text_h - 30
#     # subtle shadow behind the watermark text so it stays legible on busy backgrounds
#     draw.text((wm_x + 1, wm_y + 1), watermark_text, font=font, fill=(0, 0, 0, 140))
#     draw.text((wm_x, wm_y), watermark_text, font=font, fill=text_color)

#     # Save with ORIGINAL filename + suffix
#     final_image = composite.convert("RGB")
#     base_name = os.path.splitext(filename)[0]
#     output_filename = f"{base_name}_(www.urdunovelbanks.com).webp"
#     output_path = os.path.join(output_folder, output_filename)
#     final_image.save(output_path, format="WEBP", optimize=True, quality=88)

#     print(f"Generated: {output_filename}")

# print(f"\nDone! Total {counter} thumbnails ban gaye.")
# print(f"Output folder: {output_folder}")













# import os
# import math
# import numpy as np
# from PIL import Image, ImageEnhance, ImageStat, ImageDraw, ImageFilter, ImageFont

# # ────────────────────────────────────────────────
# #                 Input & Output
# # ────────────────────────────────────────────────
# input_folder = r"C:\Users\PCS\Downloads\New folder"
# output_folder = os.path.join(input_folder, 'thumbnails_1200x800')
# os.makedirs(output_folder, exist_ok=True)

# # Clean output folder (except existing .webp files)
# for f in os.listdir(output_folder):
#     file_path = os.path.join(output_folder, f)
#     if os.path.isfile(file_path) and not f.lower().endswith('.webp'):
#         os.remove(file_path)

# # Canvas size
# thumb_width = 1200
# thumb_height = 800
# thumb_size = (thumb_width, thumb_height)

# # Watermark Settings
# watermark_text = "U R D U N O V E L B A N K S . C O M"
# font_path = r"E:\unb-workstation\fonts\ahkio-font\ahkio-light.otf"

# try:
#     font = ImageFont.truetype(font_path, 35)
# except IOError:
#     print("Font nahi mila! Default font use kar raha hun.")
#     font = ImageFont.load_default()

# # ────────────────────────────────────────────────
# #   Realism helpers: clean flat-pastel product-shot
# #   look -> subtle 3D turn + page edge + soft shadow
# # ────────────────────────────────────────────────

# def make_pastel_background(cover, size, lighten=0.72):
#     """A calm, flat, softly-tinted backdrop derived from the cover's own
#     average color (not the raw color -- blended toward white so it reads
#     as a designed pastel backdrop, like a product-photo studio sweep)."""
#     stat = ImageStat.Stat(cover.convert("RGB"))
#     r, g, b = [int(c) for c in stat.mean[:3]]
#     r = int(r + (255 - r) * lighten)
#     g = int(g + (255 - g) * lighten)
#     b = int(b + (255 - b) * lighten)
#     return Image.new("RGB", size, (r, g, b))


# def add_edge_line(cover, side="right", offset_ratio=0.014, line_width=2, darkness=75):
#     """A crisp thin line a couple of pixels in from one edge, like the
#     subtle fold/crease real hardcover book photos show at the spine —
#     distinct from the soft gradient shading, which alone reads as blurry
#     rather than as an actual edge."""
#     cover = cover.convert("RGBA")
#     w, h = cover.size
#     x = int(w * (1 - offset_ratio)) if side == "right" else int(w * offset_ratio)
#     draw = ImageDraw.Draw(cover)
#     draw.line([(x, 0), (x, h)], fill=(0, 0, 0, darkness), width=line_width)
#     hx = x - line_width - 1 if side == "right" else x + line_width + 1
#     draw.line([(hx, 0), (hx, h)], fill=(255, 255, 255, 40), width=1)
#     return cover


# def add_spine_shading(cover, width_ratio=0.02, max_alpha=45, rtl=True):
#     """A very subtle dark gradient right where the cover meets the page
#     edge, so that boundary doesn't look like a flat pasted seam."""
#     cover = cover.convert("RGBA")
#     w, h = cover.size
#     spine_w = max(3, int(w * width_ratio))
#     grad = Image.new("L", (spine_w, h), 0)
#     gdraw = ImageDraw.Draw(grad)
#     for i in range(spine_w):
#         col = (spine_w - 1 - i) if rtl else i
#         alpha = int(max_alpha * (1 - col / spine_w))
#         gdraw.line([(i, 0), (i, h)], fill=alpha)
#     shadow_layer = Image.new("RGBA", cover.size, (0, 0, 0, 0))
#     black = Image.new("RGBA", (spine_w, h), (0, 0, 0, 255))
#     spine_x = w - spine_w if rtl else 0
#     shadow_layer.paste(black, (spine_x, 0), grad)
#     cover.alpha_composite(shadow_layer)
#     return cover


# def add_page_edge(cover, thickness=10, side="left"):
#     """Attaches a thin paper-edge (page block) to one side of the cover,
#     so it reads as a closed book seen slightly from the side. side="left"
#     for Urdu/Arabic novels (spine binds on the right, pages fan to the
#     left); side="right" for LTR-language covers."""
#     cover = cover.convert("RGBA")
#     w, h = cover.size
#     canvas = Image.new("RGBA", (w + thickness, h), (0, 0, 0, 0))
#     page_color = (238, 233, 219, 255)
#     shade_color = (206, 197, 174, 255)
#     draw = ImageDraw.Draw(canvas)

#     if side == "left":
#         draw.rectangle([0, 0, thickness, h], fill=page_color)
#         for i in range(0, thickness, 2):
#             col = shade_color if (i % 4 == 0) else page_color
#             draw.line([(i, 0), (i, h)], fill=col)
#         cover_pos = (thickness, 0)
#     else:
#         draw.rectangle([w, 0, w + thickness, h], fill=page_color)
#         for i in range(0, thickness, 2):
#             col = shade_color if (i % 4 == 0) else page_color
#             draw.line([(w + i, 0), (w + i, h)], fill=col)
#         cover_pos = (0, 0)

#     canvas.alpha_composite(cover, cover_pos)
#     return canvas


# def find_coeffs(dest_pts, src_pts):
#     """Solves for PIL's PERSPECTIVE transform coefficients that map the
#     four dest_pts corners (in the output) back to src_pts (in the source)."""
#     matrix = []
#     for p1, p2 in zip(dest_pts, src_pts):
#         matrix.append([p2[0], p2[1], 1, 0, 0, 0, -p1[0] * p2[0], -p1[0] * p2[1]])
#         matrix.append([0, 0, 0, p2[0], p2[1], 1, -p1[1] * p2[0], -p1[1] * p2[1]])
#     A = np.array(matrix, dtype=float)
#     B = np.array(dest_pts, dtype=float).reshape(8)
#     res = np.linalg.solve(A, B)
#     return res.reshape(8)


# def tilt_book(img, taper=0.06, hinge="right"):
#     """A subtle 3D turn: the hinge edge (spine) stays full height while
#     the opposite edge (page edge) tapers inward top & bottom -- the same
#     effect as a CSS 'perspective + rotateY' book-cover hover, and exactly
#     what a book photographed turned slightly away from the camera looks
#     like. hinge="right" for Urdu/Arabic novels (spine on the right)."""
#     img = img.convert("RGBA")
#     w, h = img.size
#     src = [(0, 0), (w, 0), (w, h), (0, h)]
#     if hinge == "right":
#         dest = [(0, h * taper), (w, 0), (w, h), (0, h * (1 - taper))]
#     else:
#         dest = [(0, 0), (w, h * taper), (w, h * (1 - taper)), (0, h)]
#     coeffs = find_coeffs(dest, src)
#     return img.transform((w, h), Image.PERSPECTIVE, coeffs, Image.BICUBIC,
#                           fillcolor=(0, 0, 0, 0))


# # For Urdu/Arabic novel covers the spine binds on the RIGHT, so the page
# # edge and 3D taper belong on the LEFT. Flip to "right"/"left" for
# # LTR-language covers.
# PAGES_SIDE = "left"


# def make_realistic_book(cover, pages_side=PAGES_SIDE):
#     """Runs a flat cover through subtle edge-shading -> page-edge ->
#     gentle 3D turn, producing a clean, understated product-photo look
#     (matte, near-frontal, only a hint of depth) rather than a flat poster."""
#     hinge = "right" if pages_side == "left" else "left"
#     book = add_spine_shading(cover, rtl=(pages_side == "right"))
#     book = add_edge_line(book, side=hinge)
#     book = add_page_edge(book, side=pages_side)
#     book = tilt_book(book, hinge=hinge)
#     return book


# def make_silhouette_shadow(book, offset=(18, 20), blur=28, opacity=85):
#     """Builds a soft drop shadow shaped like the book's own silhouette
#     instead of a plain rectangle, so it grounds the book naturally."""
#     alpha = book.split()[-1]
#     shadow = Image.new("RGBA", book.size, (0, 0, 0, 0))
#     black = Image.new("RGBA", book.size, (0, 0, 0, opacity))
#     shadow.paste(black, (0, 0), alpha)
#     shadow = shadow.filter(ImageFilter.GaussianBlur(blur))
#     return shadow, offset


# # ────────────────────────────────────────────────
# #              Main Processing Loop
# # ────────────────────────────────────────────────

# counter = 0
# for filename in os.listdir(input_folder):
#     if not filename.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
#         continue

#     img_path = os.path.join(input_folder, filename)
#     try:
#         img = Image.open(img_path).convert("RGB")
#     except Exception:
#         print(f"Skip: {filename} (open error)")
#         continue

#     counter += 1

#     # Enhance
#     img = ImageEnhance.Color(img).enhance(1.3)
#     img = ImageEnhance.Brightness(img).enhance(1.1)
#     img = ImageEnhance.Contrast(img).enhance(1.25)

#     # Flat pastel studio-style background, tinted from the cover's colors
#     background = make_pastel_background(img, thumb_size)

#     # Resize cover to fit the canvas
#     max_cover_width = int(thumb_width * 0.42)
#     max_cover_height = int(thumb_height * 0.78)
#     img.thumbnail((max_cover_width, max_cover_height), Image.LANCZOS)

#     # Build the gently-turned "realistic book" version of this cover
#     book = make_realistic_book(img)

#     # Center position
#     x = (thumb_width - book.width) // 2
#     y = (thumb_height - book.height) // 2

#     # Shadow shaped to the book's own silhouette
#     shadow, (sx, sy) = make_silhouette_shadow(book)

#     # Composite layers
#     composite = background.convert("RGBA")
#     composite.alpha_composite(shadow, (x + sx, y + sy))
#     composite.alpha_composite(book, (x, y))

#     # Watermark
#     draw = ImageDraw.Draw(composite)
#     text_color = (255, 255, 255, 255)

#     try:
#         bbox = draw.textbbox((0, 0), watermark_text, font=font)
#         text_w = bbox[2] - bbox[0]
#         text_h = bbox[3] - bbox[1]
#     except AttributeError:
#         text_w, text_h = font.getsize(watermark_text)

#     wm_x = (thumb_width - text_w) // 2
#     wm_y = thumb_height - text_h - 30
#     # subtle shadow behind the watermark text so it stays legible on busy backgrounds
#     draw.text((wm_x + 1, wm_y + 1), watermark_text, font=font, fill=(0, 0, 0, 140))
#     draw.text((wm_x, wm_y), watermark_text, font=font, fill=text_color)

#     # Save with ORIGINAL filename + suffix
#     final_image = composite.convert("RGB")
#     base_name = os.path.splitext(filename)[0]
#     output_filename = f"{base_name}_(www.urdunovelbanks.com).webp"
#     output_path = os.path.join(output_folder, output_filename)
#     final_image.save(output_path, format="WEBP", optimize=True, quality=88)

#     print(f"Generated: {output_filename}")

# print(f"\nDone! Total {counter} thumbnails ban gaye.")
# print(f"Output folder: {output_folder}")












# import os
# import math
# import numpy as np
# from PIL import Image, ImageEnhance, ImageStat, ImageDraw, ImageFilter, ImageFont

# # ────────────────────────────────────────────────
# #                 Input & Output
# # ────────────────────────────────────────────────
# input_folder = r"C:\Users\PCS\Downloads\New folder"
# output_folder = os.path.join(input_folder, 'thumbnails_1200x800')
# os.makedirs(output_folder, exist_ok=True)

# # Clean output folder (except existing .webp files)
# for f in os.listdir(output_folder):
#     file_path = os.path.join(output_folder, f)
#     if os.path.isfile(file_path) and not f.lower().endswith('.webp'):
#         os.remove(file_path)

# # Canvas size
# thumb_width = 1200
# thumb_height = 800
# thumb_size = (thumb_width, thumb_height)

# # Watermark Settings
# watermark_text = "U R D U N O V E L B A N K S . C O M"
# font_path = r"E:\unb-workstation\fonts\ahkio-font\ahkio-light.otf"

# try:
#     font = ImageFont.truetype(font_path, 35)
# except IOError:
#     print("Font nahi mila! Default font use kar raha hun.")
#     font = ImageFont.load_default()

# # ────────────────────────────────────────────────
# #   Realism helpers: clean flat-pastel product-shot
# #   look -> subtle 3D turn + page edge + soft shadow
# # ────────────────────────────────────────────────

# def make_pastel_background(cover, size, lighten=0.72):
#     """A calm, flat, softly-tinted backdrop derived from the cover's own
#     average color (not the raw color -- blended toward white so it reads
#     as a designed pastel backdrop, like a product-photo studio sweep)."""
#     stat = ImageStat.Stat(cover.convert("RGB"))
#     r, g, b = [int(c) for c in stat.mean[:3]]
#     r = int(r + (255 - r) * lighten)
#     g = int(g + (255 - g) * lighten)
#     b = int(b + (255 - b) * lighten)
#     return Image.new("RGB", size, (r, g, b))


# def add_spine_shading(cover, width_ratio=0.02, max_alpha=45, rtl=True):
#     """A very subtle dark gradient right where the cover meets the page
#     edge, so that boundary doesn't look like a flat pasted seam."""
#     cover = cover.convert("RGBA")
#     w, h = cover.size
#     spine_w = max(3, int(w * width_ratio))
#     grad = Image.new("L", (spine_w, h), 0)
#     gdraw = ImageDraw.Draw(grad)
#     for i in range(spine_w):
#         col = (spine_w - 1 - i) if rtl else i
#         alpha = int(max_alpha * (1 - col / spine_w))
#         gdraw.line([(i, 0), (i, h)], fill=alpha)
#     shadow_layer = Image.new("RGBA", cover.size, (0, 0, 0, 0))
#     black = Image.new("RGBA", (spine_w, h), (0, 0, 0, 255))
#     spine_x = w - spine_w if rtl else 0
#     shadow_layer.paste(black, (spine_x, 0), grad)
#     cover.alpha_composite(shadow_layer)
#     return cover


# def add_page_edge(cover, thickness=10, side="left"):
#     """Attaches a thin paper-edge (page block) to one side of the cover,
#     so it reads as a closed book seen slightly from the side. side="left"
#     for Urdu/Arabic novels (spine binds on the right, pages fan to the
#     left); side="right" for LTR-language covers."""
#     cover = cover.convert("RGBA")
#     w, h = cover.size
#     canvas = Image.new("RGBA", (w + thickness, h), (0, 0, 0, 0))
#     page_color = (238, 233, 219, 255)
#     shade_color = (206, 197, 174, 255)
#     draw = ImageDraw.Draw(canvas)

#     if side == "left":
#         draw.rectangle([0, 0, thickness, h], fill=page_color)
#         for i in range(0, thickness, 2):
#             col = shade_color if (i % 4 == 0) else page_color
#             draw.line([(i, 0), (i, h)], fill=col)
#         cover_pos = (thickness, 0)
#     else:
#         draw.rectangle([w, 0, w + thickness, h], fill=page_color)
#         for i in range(0, thickness, 2):
#             col = shade_color if (i % 4 == 0) else page_color
#             draw.line([(w + i, 0), (w + i, h)], fill=col)
#         cover_pos = (0, 0)

#     canvas.alpha_composite(cover, cover_pos)
#     return canvas


# def find_coeffs(dest_pts, src_pts):
#     """Solves for PIL's PERSPECTIVE transform coefficients that map the
#     four dest_pts corners (in the output) back to src_pts (in the source)."""
#     matrix = []
#     for p1, p2 in zip(dest_pts, src_pts):
#         matrix.append([p2[0], p2[1], 1, 0, 0, 0, -p1[0] * p2[0], -p1[0] * p2[1]])
#         matrix.append([0, 0, 0, p2[0], p2[1], 1, -p1[1] * p2[0], -p1[1] * p2[1]])
#     A = np.array(matrix, dtype=float)
#     B = np.array(dest_pts, dtype=float).reshape(8)
#     res = np.linalg.solve(A, B)
#     return res.reshape(8)


# def tilt_book(img, taper=0.06, hinge="right"):
#     """A subtle 3D turn: the hinge edge (spine) stays full height while
#     the opposite edge (page edge) tapers inward top & bottom -- the same
#     effect as a CSS 'perspective + rotateY' book-cover hover, and exactly
#     what a book photographed turned slightly away from the camera looks
#     like. hinge="right" for Urdu/Arabic novels (spine on the right)."""
#     img = img.convert("RGBA")
#     w, h = img.size
#     src = [(0, 0), (w, 0), (w, h), (0, h)]
#     if hinge == "right":
#         dest = [(0, h * taper), (w, 0), (w, h), (0, h * (1 - taper))]
#     else:
#         dest = [(0, 0), (w, h * taper), (w, h * (1 - taper)), (0, h)]
#     coeffs = find_coeffs(dest, src)
#     return img.transform((w, h), Image.PERSPECTIVE, coeffs, Image.BICUBIC,
#                           fillcolor=(0, 0, 0, 0))


# # For Urdu/Arabic novel covers the spine binds on the RIGHT, so the page
# # edge and 3D taper belong on the LEFT. Flip to "right"/"left" for
# # LTR-language covers.
# PAGES_SIDE = "left"


# def make_realistic_book(cover, pages_side=PAGES_SIDE):
#     """Runs a flat cover through subtle edge-shading -> page-edge ->
#     gentle 3D turn, producing a clean, understated product-photo look
#     (matte, near-frontal, only a hint of depth) rather than a flat poster."""
#     hinge = "right" if pages_side == "left" else "left"
#     book = add_spine_shading(cover, rtl=(pages_side == "right"))
#     book = add_page_edge(book, side=pages_side)
#     book = tilt_book(book, hinge=hinge)
#     return book


# def make_silhouette_shadow(book, offset=(-14, 16), blur=26, opacity=70):
#     """Builds a soft drop shadow shaped like the book's own silhouette
#     instead of a plain rectangle, so it grounds the book naturally.
#     Negative x-offset casts the shadow toward the left (page-edge) side."""
#     alpha = book.split()[-1]
#     shadow = Image.new("RGBA", book.size, (0, 0, 0, 0))
#     black = Image.new("RGBA", book.size, (0, 0, 0, opacity))
#     shadow.paste(black, (0, 0), alpha)
#     shadow = shadow.filter(ImageFilter.GaussianBlur(blur))
#     return shadow, offset


# # ────────────────────────────────────────────────
# #              Main Processing Loop
# # ────────────────────────────────────────────────

# counter = 0
# for filename in os.listdir(input_folder):
#     if not filename.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
#         continue

#     img_path = os.path.join(input_folder, filename)
#     try:
#         img = Image.open(img_path).convert("RGB")
#     except Exception:
#         print(f"Skip: {filename} (open error)")
#         continue

#     counter += 1

#     # Enhance
#     img = ImageEnhance.Color(img).enhance(1.3)
#     img = ImageEnhance.Brightness(img).enhance(1.1)
#     img = ImageEnhance.Contrast(img).enhance(1.25)

#     # Flat pastel studio-style background, tinted from the cover's colors
#     background = make_pastel_background(img, thumb_size)

#     # Resize cover to fit the canvas
#     max_cover_width = int(thumb_width * 0.42)
#     max_cover_height = int(thumb_height * 0.78)
#     img.thumbnail((max_cover_width, max_cover_height), Image.LANCZOS)

#     # Build the gently-turned "realistic book" version of this cover
#     book = make_realistic_book(img)

#     # Center position
#     x = (thumb_width - book.width) // 2
#     y = (thumb_height - book.height) // 2

#     # Shadow shaped to the book's own silhouette
#     shadow, (sx, sy) = make_silhouette_shadow(book)

#     # Composite layers
#     composite = background.convert("RGBA")
#     composite.alpha_composite(shadow, (x + sx, y + sy))
#     composite.alpha_composite(book, (x, y))

#     # Watermark
#     draw = ImageDraw.Draw(composite)
#     text_color = (255, 255, 255, 255)

#     try:
#         bbox = draw.textbbox((0, 0), watermark_text, font=font)
#         text_w = bbox[2] - bbox[0]
#         text_h = bbox[3] - bbox[1]
#     except AttributeError:
#         text_w, text_h = font.getsize(watermark_text)

#     wm_x = (thumb_width - text_w) // 2
#     wm_y = thumb_height - text_h - 30
#     # subtle shadow behind the watermark text so it stays legible on busy backgrounds
#     draw.text((wm_x + 1, wm_y + 1), watermark_text, font=font, fill=(0, 0, 0, 140))
#     draw.text((wm_x, wm_y), watermark_text, font=font, fill=text_color)

#     # Save with ORIGINAL filename + suffix
#     final_image = composite.convert("RGB")
#     base_name = os.path.splitext(filename)[0]
#     output_filename = f"{base_name}_(www.urdunovelbanks.com).webp"
#     output_path = os.path.join(output_folder, output_filename)
#     final_image.save(output_path, format="WEBP", optimize=True, quality=88)

#     print(f"Generated: {output_filename}")

# print(f"\nDone! Total {counter} thumbnails ban gaye.")
# print(f"Output folder: {output_folder}")






