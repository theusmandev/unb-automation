import os
import math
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

# Drop shadow settings (kept tighter/closer than before -> real contact shadow)
angle_degrees = 37
distance = 14          # was 30 -> a real book's shadow hugs it closer
blur_radius = 16        # was 20 -> slightly crisper near the spine, soft at the edge
opacity = 140
shadow_color = (0, 0, 0, opacity)
angle_radians = math.radians(angle_degrees)
x_offset = -int(distance * math.cos(angle_radians))
y_offset = int(distance * math.sin(angle_radians))

# Watermark Settings
watermark_text = "U R D U N O V E L B A N K S . C O M"
font_path = r"E:\unb-workstation\fonts\ahkio-font\ahkio-light.otf"

try:
    font = ImageFont.truetype(font_path, 35)
except IOError:
    print("Font nahi mila! Default font use kar raha hun.")
    font = ImageFont.load_default()

# ────────────────────────────────────────────────
#   Realism helpers: pages block + spine + gloss
# ────────────────────────────────────────────────

def add_spine_shadow(cover, width_ratio=0.045, max_alpha=100, rtl=True):
    """
    Soft dark gradient hugging the SPINE edge of the cover art to suggest
    the slight curve/thickness of a real book. For rtl=True the spine is on
    the right edge of the cover (correct for Urdu/Arabic books); for
    rtl=False it's on the left.
    """
    cover = cover.convert("RGBA")
    w, h = cover.size
    spine_w = max(4, int(w * width_ratio))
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


def add_gloss_highlight(cover, strength=26):
    """
    Faint diagonal light streak across the cover to mimic light catching a
    laminated/matte book cover.
    """
    cover = cover.convert("RGBA")
    w, h = cover.size
    gloss = Image.new("L", (w, h), 0)
    gdraw = ImageDraw.Draw(gloss)
    band_w = int(w * 0.35)
    gdraw.polygon(
        [(-band_w, 0), (0, 0), (w, h), (w - band_w, h)],
        fill=strength,
    )
    gloss = gloss.filter(ImageFilter.GaussianBlur(w * 0.06))
    white_layer = Image.new("RGBA", cover.size, (0, 0, 0, 0))
    white = Image.new("RGBA", (w, h), (255, 255, 255, 255))
    white_layer.paste(white, (0, 0), gloss)
    cover.alpha_composite(white_layer)
    return cover


def make_realistic_book(cover, rtl=True):
    """
    Runs a flat cover image through the spine-shadow + gloss steps. No
    visible page block -- keeps the cover art clean while still reading as
    a physical object rather than a flat poster.
    rtl=True gives an Urdu/Arabic book (spine on the right) -- this is the
    default since the covers here are Urdu novels.
    """
    book = add_spine_shadow(cover, rtl=rtl)
    book = add_gloss_highlight(book)
    return book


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

    # Average color background
    stat = ImageStat.Stat(img)
    avg_color = tuple(int(c) for c in stat.mean[:3])
    background = Image.new("RGB", thumb_size, avg_color)

    # Resize cover to fit the canvas
    max_cover_width = int(thumb_width * 0.5)
    max_cover_height = int(thumb_height * 0.82)
    img.thumbnail((max_cover_width, max_cover_height), Image.LANCZOS)

    # Build the "realistic book" version of this cover.
    # rtl=True -> spine shadow on the right edge (Urdu books)
    book = make_realistic_book(img, rtl=True)

    # Center position (book now includes the page block in its size)
    x = (thumb_width - book.width) // 2
    y = (thumb_height - book.height) // 2 - 15

    # Contact shadow, sized to the full book (cover + pages)
    shadow = Image.new("RGBA", book.size, (0, 0, 0, 0))
    draw_shadow = ImageDraw.Draw(shadow)
    draw_shadow.rectangle([0, 0, book.width, book.height], fill=shadow_color)
    shadow = shadow.filter(ImageFilter.GaussianBlur(blur_radius))

    # Composite layers
    composite = background.convert("RGBA")
    composite.paste(shadow, (x + x_offset, y + y_offset), shadow)
    composite.paste(book, (x, y), book)

    # Watermark Setup
    draw = ImageDraw.Draw(composite)
    text_color = (255, 255, 255, 255)

    try:
        bbox = draw.textbbox((0, 0), watermark_text, font=font)
        text_w = bbox[2] - bbox[0]
        text_h = bbox[3] - bbox[1]
    except AttributeError:
        text_w, text_h = font.getsize(watermark_text)

    wm_x = (thumb_width - text_w) // 2
    remaining_bottom_space = thumb_height - (y + book.height)
    wm_y = (y + book.height) + (remaining_bottom_space - text_h) // 2 - 10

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