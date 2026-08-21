










import re
import os
from docx import Document

# ==========================================
# ⚙️ MAIN SETTINGS (Yahan changes karein)
# ==========================================

# 1. Yahan apni Word novel/file ka path daalein
DOCX_FILE_PATH = r"C:\Users\PCS\Downloads\tmp\p\UNB-2026-0086-manuscript-inbound329498432064775714.docx"

# 2. Yahan apni PDF file ka path daalein — jis PDF ke ACTUAL page numbers
#    aapko report mein chahiye (e.g. InPage se bani PDF, jis mein page-
#    count Word file se ALAG bhi ho sakta hai — koi masla nahi, script
#    proportional (character-count) mapping use karti hai, is liye page
#    counts match hone ki zaroorat nahi. Text isi PDF se NAHI liya jayega,
#    sirf page-boundaries maloom karne ke liye use hogi.
PDF_FILE_PATH = r"C:\Users\PCS\Downloads\333333.pdf"

# 3. Texts ya Sentences jo ignore karne hain
TEXTS_TO_IGNORE = [
    "Published On URDUNOVELBANKS.COM",
]

# 4. Detection thresholds — inhe zaroorat parne par tune kar sakte hain
MIN_TASHKEEL_COUNT = 3      # is se kam tashkeel marks wale hisse ignore honge
MIN_TASHKEEL_RATIO = 0.15   # 15% se kam density wale hisse ignore honge
                             # (normal Urdu paragraphs ~2-3% density rakhte hain,
                             #  asal Arabic ayaat ~40-50%+ density rakhti hain)
# ==========================================


ARABIC_LETTERS = r'\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF'
TASHKEEL_MARKS = (
    '\u064B\u064C\u064D\u064E\u064F\u0650\u0651\u0652'
    '\u0653\u0654\u0655\u0656\u0657\u0658\u0659\u065A'
    '\u065B\u065C\u065D\u065E\u065F\u0670'
    '\u06D6\u06D7\u06D8\u06D9\u06DA\u06DB\u06DC\u06DF'
    '\u06E0\u06E1\u06E2\u06E3\u06E4\u06E7\u06E8\u06EA'
    '\u06EB\u06EC\u06ED'
)
tashkeel_pattern = re.compile(f'[{TASHKEEL_MARKS}]')
arabic_letter_pattern = re.compile(f'[{ARABIC_LETTERS}]')
# Paragraph ko sentence-jaisay hisso mein todne ke liye
SENTENCE_SPLIT_PATTERN = re.compile(r'[۔؟!"\u201c\u201d\n]+')


def find_arabic_chunks(text, min_count=MIN_TASHKEEL_COUNT, min_ratio=MIN_TASHKEEL_RATIO):
    """
    Text ko sentence-jaisay hisso mein todta hai aur sirf un hisso ko
    "Arabic sentence" mana jata hai jinme tashkeel ki DENSITY (ratio)
    minimum threshold se zyada ho — isse chhutpit ek-do tashkeel wale
    Urdu lafz (jaise "اُس", "قلبِ") false-positive nahi banenge.
    """
    results = []
    for chunk in SENTENCE_SPLIT_PATTERN.split(text):
        chunk = chunk.strip(' ،.,؛:\u2026')
        if not chunk:
            continue
        t_count = len(tashkeel_pattern.findall(chunk))
        a_count = len(arabic_letter_pattern.findall(chunk))
        ratio = (t_count / a_count) if a_count else 0
        if t_count >= min_count and ratio >= min_ratio:
            results.append((chunk, t_count, ratio))
    return results


def norm_len(text):
    """Whitespace-stripped character count — consistent basis for mapping."""
    return len(re.sub(r'\s+', '', text))


def build_page_estimator(pdf_path):
    """
    PDF ke har page ka cumulative character-length boundary banata hai,
    taake docx ke kisi bhi position (character-offset) ko PROPORTIONALLY
    us page number se map kiya ja sake jahan wo asal mein render hoga.

    NOTE: Yeh EXACT nahi, ANDAZA (estimate) hai — kyunke PDF text ka
    reading-order garbled ho sakta hai, isliye hum direct text-matching
    ke bajaye character-count proportion use kar rahe hain, jo bohat
    reliable rehta hai (±1 page ke andar).
    """
    import fitz
    doc = fitz.open(pdf_path)
    page_boundaries = []
    cum = 0
    for page_num in range(len(doc)):
        page_text = doc.load_page(page_num).get_text()
        cum += norm_len(page_text)
        page_boundaries.append(cum)
    doc.close()
    total_pdf_chars = cum

    def estimate_page(offset_in_docx, total_doc_chars):
        if total_doc_chars == 0 or total_pdf_chars == 0:
            return 1
        scaled = offset_in_docx * (total_pdf_chars / total_doc_chars)
        for i, boundary in enumerate(page_boundaries):
            if scaled <= boundary:
                return i + 1
        return len(page_boundaries)

    return estimate_page


def analyze_docx(docx_path, pdf_path, ignore_list):
    desktop_path = os.path.join(os.path.expanduser("~"), "Desktop")
    reports_folder = os.path.join(desktop_path, "reports")
    if not os.path.exists(reports_folder):
        os.makedirs(reports_folder)
        print(f"Naya folder create ho gaya hai: {reports_folder}\n")

    if not os.path.exists(pdf_path):
        print(f"Error: PDF file nahi mili: {pdf_path}")
        return
    if not os.path.exists(docx_path):
        print(f"Error: Word file nahi mili: {docx_path}")
        return

    print("="*50)
    print("Step 1: Maujood PDF se page-boundaries nikal rahe hain...")
    print("="*50)
    estimate_page = build_page_estimator(pdf_path)

    print("\n" + "="*50)
    print("Step 2: Word file se Arabic sentences detect ki ja rahi hain...")
    print("="*50)

    doc = Document(docx_path)
    paragraphs = [p.text for p in doc.paragraphs]

    cum = 0
    para_offsets = []
    for text in paragraphs:
        for ignore_text in ignore_list:
            text = text.replace(ignore_text, "")
        L = norm_len(text)
        para_offsets.append((cum, cum + L, text))
        cum += L
    total_doc_chars = cum

    arabic_output_file = os.path.join(reports_folder, "arabic_text_docx.txt")
    total_found = 0

    with open(arabic_output_file, 'w', encoding='utf-8') as f:
        f.write("Word (.docx) Arabic Sentence Detection Report\n")
        f.write("="*50 + "\n\n")
        f.write(
            "NOTE: 'Page Number' yahan ANDAZA (estimate) hai — Word file ko\n"
            "page numbers rendering ke waqt milte hain, is liye ise proportional\n"
            "tareeqe se nikala gaya hai (usually ±1 page ke andar sahi hota hai).\n"
            "Detection tashkeel/harakat ki DENSITY (ratio) par mabni hai, isliye\n"
            "chhutpit ek-do tashkeel wale Urdu lafz (jaise 'اُس', 'قلبِ')\n"
            f"false-positive nahi banenge. (Threshold: kam az kam\n"
            f"{MIN_TASHKEEL_COUNT} tashkeel marks, {MIN_TASHKEEL_RATIO:.0%} ya\n"
            f"zyada density.)\n\n"
        )

        for para_num, (start, end, text) in enumerate(para_offsets, start=1):
            if not text.strip():
                continue
            matches = find_arabic_chunks(text)
            for chunk, t_count, ratio in matches:
                total_found += 1
                midpoint = (start + end) / 2
                page_est = estimate_page(midpoint, total_doc_chars)
                f.write(f"Estimated Page Number: {page_est}  (Paragraph {para_num})\n")
                f.write("-" * 20 + "\n")
                f.write(f"  Tashkeel: {t_count} | Density: {ratio:.0%}\n")
                f.write(f"  Text: {chunk}\n\n")

    print(f"[Arabic Extraction] Complete! Total {total_found} Arabic sentence(s) mile hain.")
    print(f"[Arabic Extraction] Report '{arabic_output_file}' mein save ho gayi.")

    print("\n" + "="*50)
    print("Task completed! Report Desktop ke 'reports' folder mein mojood hai.")
    print("="*50)


# --- Execution ---
if __name__ == "__main__":
    analyze_docx(DOCX_FILE_PATH, PDF_FILE_PATH, TEXTS_TO_IGNORE)
















# import re
# import os
# from docx import Document

# # ==========================================
# # ⚙️ MAIN SETTINGS (Yahan changes karein)
# # ==========================================

# # 1. Yahan apni Word novel/file ka path daalein
# DOCX_FILE_PATH = r"C:\Users\PCS\Downloads\tmp\p\UNB-2026-0086-manuscript-inbound329498432064775714.docx"

# # 2. Yahan apni PDF file ka path daalein (isi novel ki PDF version — sirf
# #    page-number reference ke liye use hogi, text isi se nahi liya jayega)
# PDF_FILE_PATH = r"C:\Users\PCS\Downloads\UNB-2026-0086-manuscript-inbound329498432064775714.pdf"

# # 3. Texts ya Sentences jo ignore karne hain
# TEXTS_TO_IGNORE = [
#     "Published On URDUNOVELBANKS.COM",
# ]

# # 4. Detection thresholds — inhe zaroorat parne par tune kar sakte hain
# MIN_TASHKEEL_COUNT = 3      # is se kam tashkeel marks wale hisse ignore honge
# MIN_TASHKEEL_RATIO = 0.15   # 15% se kam density wale hisse ignore honge
#                              # (normal Urdu paragraphs ~2-3% density rakhte hain,
#                              #  asal Arabic ayaat ~40-50%+ density rakhti hain)
# # ==========================================


# ARABIC_LETTERS = r'\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF'
# TASHKEEL_MARKS = (
#     '\u064B\u064C\u064D\u064E\u064F\u0650\u0651\u0652'
#     '\u0653\u0654\u0655\u0656\u0657\u0658\u0659\u065A'
#     '\u065B\u065C\u065D\u065E\u065F\u0670'
#     '\u06D6\u06D7\u06D8\u06D9\u06DA\u06DB\u06DC\u06DF'
#     '\u06E0\u06E1\u06E2\u06E3\u06E4\u06E7\u06E8\u06EA'
#     '\u06EB\u06EC\u06ED'
# )
# tashkeel_pattern = re.compile(f'[{TASHKEEL_MARKS}]')
# arabic_letter_pattern = re.compile(f'[{ARABIC_LETTERS}]')
# # Paragraph ko sentence-jaisay hisso mein todne ke liye
# SENTENCE_SPLIT_PATTERN = re.compile(r'[۔؟!"\u201c\u201d\n]+')


# def find_arabic_chunks(text, min_count=MIN_TASHKEEL_COUNT, min_ratio=MIN_TASHKEEL_RATIO):
#     """
#     Text ko sentence-jaisay hisso mein todta hai aur sirf un hisso ko
#     "Arabic sentence" mana jata hai jinme tashkeel ki DENSITY (ratio)
#     minimum threshold se zyada ho — isse chhutpit ek-do tashkeel wale
#     Urdu lafz (jaise "اُس", "قلبِ") false-positive nahi banenge.
#     """
#     results = []
#     for chunk in SENTENCE_SPLIT_PATTERN.split(text):
#         chunk = chunk.strip(' ،.,؛:\u2026')
#         if not chunk:
#             continue
#         t_count = len(tashkeel_pattern.findall(chunk))
#         a_count = len(arabic_letter_pattern.findall(chunk))
#         ratio = (t_count / a_count) if a_count else 0
#         if t_count >= min_count and ratio >= min_ratio:
#             results.append((chunk, t_count, ratio))
#     return results


# def norm_len(text):
#     """Whitespace-stripped character count — consistent basis for mapping."""
#     return len(re.sub(r'\s+', '', text))


# def build_page_estimator(pdf_path):
#     """
#     PDF ke har page ka cumulative character-length boundary banata hai,
#     taake docx ke kisi bhi position (character-offset) ko PROPORTIONALLY
#     us page number se map kiya ja sake jahan wo asal mein render hoga.

#     NOTE: Yeh EXACT nahi, ANDAZA (estimate) hai — kyunke PDF text ka
#     reading-order garbled ho sakta hai, isliye hum direct text-matching
#     ke bajaye character-count proportion use kar rahe hain, jo bohat
#     reliable rehta hai (±1 page ke andar).
#     """
#     import fitz
#     doc = fitz.open(pdf_path)
#     page_boundaries = []
#     cum = 0
#     for page_num in range(len(doc)):
#         page_text = doc.load_page(page_num).get_text()
#         cum += norm_len(page_text)
#         page_boundaries.append(cum)
#     doc.close()
#     total_pdf_chars = cum

#     def estimate_page(offset_in_docx, total_doc_chars):
#         if total_doc_chars == 0 or total_pdf_chars == 0:
#             return 1
#         scaled = offset_in_docx * (total_pdf_chars / total_doc_chars)
#         for i, boundary in enumerate(page_boundaries):
#             if scaled <= boundary:
#                 return i + 1
#         return len(page_boundaries)

#     return estimate_page


# def analyze_docx(docx_path, pdf_path, ignore_list):
#     desktop_path = os.path.join(os.path.expanduser("~"), "Desktop")
#     reports_folder = os.path.join(desktop_path, "reports")
#     if not os.path.exists(reports_folder):
#         os.makedirs(reports_folder)
#         print(f"Naya folder create ho gaya hai: {reports_folder}\n")

#     if not os.path.exists(pdf_path):
#         print(f"Error: PDF file nahi mili: {pdf_path}")
#         return
#     if not os.path.exists(docx_path):
#         print(f"Error: Word file nahi mili: {docx_path}")
#         return

#     print("="*50)
#     print("Step 1: Maujood PDF se page-boundaries nikal rahe hain...")
#     print("="*50)
#     estimate_page = build_page_estimator(pdf_path)

#     print("\n" + "="*50)
#     print("Step 2: Word file se Arabic sentences detect ki ja rahi hain...")
#     print("="*50)

#     doc = Document(docx_path)
#     paragraphs = [p.text for p in doc.paragraphs]

#     cum = 0
#     para_offsets = []
#     for text in paragraphs:
#         for ignore_text in ignore_list:
#             text = text.replace(ignore_text, "")
#         L = norm_len(text)
#         para_offsets.append((cum, cum + L, text))
#         cum += L
#     total_doc_chars = cum

#     arabic_output_file = os.path.join(reports_folder, "arabic_text_docx.txt")
#     total_found = 0

#     with open(arabic_output_file, 'w', encoding='utf-8') as f:
#         f.write("Word (.docx) Arabic Sentence Detection Report\n")
#         f.write("="*50 + "\n\n")
#         f.write(
#             "NOTE: 'Page Number' yahan ANDAZA (estimate) hai — Word file ko\n"
#             "page numbers rendering ke waqt milte hain, is liye ise proportional\n"
#             "tareeqe se nikala gaya hai (usually ±1 page ke andar sahi hota hai).\n"
#             "Detection tashkeel/harakat ki DENSITY (ratio) par mabni hai, isliye\n"
#             "chhutpit ek-do tashkeel wale Urdu lafz (jaise 'اُس', 'قلبِ')\n"
#             f"false-positive nahi banenge. (Threshold: kam az kam\n"
#             f"{MIN_TASHKEEL_COUNT} tashkeel marks, {MIN_TASHKEEL_RATIO:.0%} ya\n"
#             f"zyada density.)\n\n"
#         )

#         for para_num, (start, end, text) in enumerate(para_offsets, start=1):
#             if not text.strip():
#                 continue
#             matches = find_arabic_chunks(text)
#             for chunk, t_count, ratio in matches:
#                 total_found += 1
#                 midpoint = (start + end) / 2
#                 page_est = estimate_page(midpoint, total_doc_chars)
#                 f.write(f"Estimated Page Number: {page_est}  (Paragraph {para_num})\n")
#                 f.write("-" * 20 + "\n")
#                 f.write(f"  Tashkeel: {t_count} | Density: {ratio:.0%}\n")
#                 f.write(f"  Text: {chunk}\n\n")

#     print(f"[Arabic Extraction] Complete! Total {total_found} Arabic sentence(s) mile hain.")
#     print(f"[Arabic Extraction] Report '{arabic_output_file}' mein save ho gayi.")

#     print("\n" + "="*50)
#     print("Task completed! Report Desktop ke 'reports' folder mein mojood hai.")
#     print("="*50)


# # --- Execution ---
# if __name__ == "__main__":
#     analyze_docx(DOCX_FILE_PATH, PDF_FILE_PATH, TEXTS_TO_IGNORE)






