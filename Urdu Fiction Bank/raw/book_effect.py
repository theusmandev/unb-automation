"""
Novel covers par "book edge" effect lagane wala script.

Ye ek overlay image (white/edge wali sample, jis mein right side par
shadow/line hoti hai) ko ek folder ke andar rakhay gaye SAARE cover
images ke sath "Multiply" blend mode mein mix karta hai - bilkul
Photopea wale Multiply layer jaisa.

Har cover ke liye:
  1) Covers wale folder se image uthata hai
  2) Us par overlay multiply karta hai
  3) Result usi folder ke andar "output" naam ke sub-folder mein save karta hai

Paths neeche hardcoded hain - bas apni values daal do.
"""

import os
from PIL import Image, ImageChops

# ----------------- Yahan apne paths daalo -----------------
OVERLAY_PATH = r"C:\Users\PCS\Downloads\pixelcut-export (1).png" # white/edge wali sample image
COVERS_FOLDER = r"C:\Users\PCS\Downloads\nemrah ahmed - Copy"                  # jis folder mein saray original covers hain
OUTPUT_FOLDER_NAME = "output"                                 # covers folder ke andar banne wala output folder
# ------------------------------------------------------------

# Sirf inhi extensions wali files ko cover samjha jayega
VALID_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".bmp")


def apply_multiply_effect(cover_path: str, overlay: Image.Image, output_path: str) -> None:
    # Cover (asli novel cover) ko RGB mein khol lo
    cover = Image.open(cover_path).convert("RGB")

    # Overlay ko is cover ke exact size ke barabar resize karo
    # taake edge/line theek cover ke right side par aaye
    overlay_resized = overlay.resize(cover.size, Image.LANCZOS)

    # Multiply blend mode apply karo
    result = ImageChops.multiply(cover, overlay_resized)

    # Result ko save karo (hamesha .jpg ke taur par, quality achi rakh ke)
    result.save(output_path, quality=95)


def process_folder() -> None:
    output_folder = os.path.join(COVERS_FOLDER, OUTPUT_FOLDER_NAME)
    os.makedirs(output_folder, exist_ok=True)

    # Overlay image ek hi baar khol lo, baar baar khaolne ki zaroorat nahi
    overlay = Image.open(OVERLAY_PATH).convert("RGB")

    covers = [
        f for f in os.listdir(COVERS_FOLDER)
        if f.lower().endswith(VALID_EXTENSIONS)
    ]

    if not covers:
        print(f"'{COVERS_FOLDER}' mein koi cover image nahi mili.")
        return

    print(f"Total {len(covers)} covers mil gaye. Processing shuru...")

    for filename in covers:
        cover_path = os.path.join(COVERS_FOLDER, filename)

        # Output ka naam hamesha .jpg rakhenge, chahe input .png/.webp ho
        name_without_ext = os.path.splitext(filename)[0]
        output_path = os.path.join(output_folder, f"{name_without_ext}.jpg")

        try:
            apply_multiply_effect(cover_path, overlay, output_path)
            print(f"[OK] {filename} -> {output_path}")
        except Exception as e:
            print(f"[GALTI] {filename} par kaam nahi hua: {e}")

    print(f"\nSaara kaam mukammal! Output yahan dekho: {output_folder}")


if __name__ == "__main__":
    process_folder()
