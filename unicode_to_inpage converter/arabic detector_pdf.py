import fitz  # PyMuPDF library
import re
import os

# ==========================================
# ⚙️ MAIN SETTINGS (Yahan changes karein)
# ==========================================

# 1. Yahan apne PDF novel ka path daalein
PDF_FILE_PATH = r"C:\Users\PCS\Downloads\333333.pdf"

# 2. Texts ya Sentences jo ignore karne hain (List ki form mein daalein)
# Aap is list mein comma (,) laga kar mazeed sentences ya words add kar sakte hain.
TEXTS_TO_IGNORE = [
    "Published On URDUNOVELBANKS.COM",
    "O"
    
]

# 3. Kam se kam kitne "tashkeel" (zabar/zer/pesh waghera) marks ek block
#    mein hone chahiye taake use "Arabic sentence" mana jaye. Isse normal
#    Urdu lafz jin par kabhi kabhi akela ek tashkeel mark aajata hai (jaise
#    "اللہ") ghalti se detect nahi honge — sirf dense/consecutive tashkeel
#    wale ASAL Arabic jumlay hi pakde jayenge. Zaroorat ho to yeh number
#    barha/ghata sakte hain.
MIN_TASHKEEL_IN_BLOCK = 6
# ==========================================


def extract_english_from_pdf(doc, output_txt_path, texts_to_ignore=[]):
    # Yeh Regex pattern sirf English words aur unke darmiyan spaces/punctuation ko match karega
    eng_pattern = re.compile(r'[a-zA-Z]+(?:[\s.,!?\'-]+[a-zA-Z]+)*')

    with open(output_txt_path, 'w', encoding='utf-8') as f:
        f.write("PDF English Text Extraction Report\n")
        f.write("="*40 + "\n\n")

        total_pages = len(doc)
        print(f"[English Extraction] Total pages: {total_pages}. Processing started...")

        for page_num in range(total_pages):
            page = doc.load_page(page_num)
            text = page.get_text()

            # Jo texts list mein hain, un sab ko bari bari page text se hata dein
            if texts_to_ignore:
                for ignore_text in texts_to_ignore:
                    text = text.replace(ignore_text, "")

            # Regex ke zariye English text ko find karna
            english_matches = eng_pattern.findall(text)
            english_matches = [match.strip() for match in english_matches if match.strip()]

            # Agar is page par koi English word mila hai to file mein write karein
            if english_matches:
                f.write(f"Page Number: {page_num + 1}\n")
                f.write("-" * 20 + "\n")
                for match in english_matches:
                    f.write(f"-> {match}\n")
                f.write("\n")

    print(f"[English Extraction] Done! Report '{output_txt_path}' mein save ho gayi.")


def extract_arabic_from_pdf(doc, output_txt_path, texts_to_ignore=[], min_tashkeel_in_block=4):
    """
    Yeh function PDF ke har page se ASAL ARABIC SENTENCES (jaise Quranic
    ayaat, jo tashkeel/harakat - zabar, zer, pesh waghera - ke sath likhi
    hoti hain) ko detect karta hai, aur unhe page number + line range ke
    sath report mein save karta hai.

    KAISE PEHCHANTA HAI (font-flag heuristic):
    Is PDF ka poora Urdu/Arabic text ek embedded custom font (InPage-style,
    Private Use Area code points) mein hai, isliye character code se Arabic
    sentence ko normal Urdu se alag nahi kiya ja sakta. Lekin diagnostic se
    pata chala ke jin characters par TASHKEEL (harakat) hoti hai, unka PDF
    font-flag "superscript" (bit value 1) set hota hai — jabke baaki normal
    Urdu text mein aisa nahi hota. Chunke sirf Arabic ayaat mein hi itni
    zyada tashkeel hoti hai (Urdu prose mein tashkeel istemal nahi hoti),
    yeh signal reliably Arabic sentences ko detect karta hai.

    NOTE: Yeh readable Arabic/Urdu text NAHI dega (kyunke underlying codes
    khud hi custom glyph-IDs hain, real letters nahi) — sirf yeh batayega
    ke KIS PAGE aur KIN LINES par Arabic sentence (ayat) maujood hai, aur
    us hisse ke raw glyph codes (hex) bhi record karega.

    FALSE-POSITIVE FIX: Sirf ek akela tashkeel mark (jaise kisi Urdu lafz
    "اللہ" mein) is baar Arabic sentence NAHI maana jayega. Ek block tabhi
    qabool hoga jab us mein kam az kam `min_tashkeel_in_block` tashkeel
    marks maujood hon — matlab dense/consecutive harakat, jo sirf asal
    Arabic ayaat mein hoti hai, chhutpit Urdu lafzon mein nahi.
    """
    SUPERSCRIPT_BIT = 1  # PyMuPDF span flags: bit 0 (value 1) = superscript
    FALLBACK_GAP_TOLERANCE = 3  # jab quote-marks na milein to itni non-tashkeel lines allow karein

    with open(output_txt_path, 'w', encoding='utf-8') as f:
        f.write("PDF Arabic Sentence Detection Report\n")
        f.write("="*50 + "\n\n")
        f.write(
            "NOTE: Is PDF ka Urdu/Arabic text custom embedded font (PUA\n"
            "code points) mein hai, is liye yahan Arabic SENTENCES ko do\n"
            "signals se detect kiya gaya hai: (1) double-quote (\") marks\n"
            "jo is PDF mein Arabic ayaat ko wrap karte hain, aur (2)\n"
            "'tashkeel/harakat' font-flag jo confirm karta hai ke quote ke\n"
            "andar wakai Arabic text hai (normal Urdu prose mein tashkeel\n"
            "nahi hoti). Raw glyph codes (hex) diye gaye hain — readable\n"
            "text nahi hai, sirf detection hai ke is page/line range mein\n"
            "Arabic sentence maujood hai.\n\n"
        )

        total_pages = len(doc)
        print(f"[Arabic Extraction] Total pages: {total_pages}. Processing started...")

        total_blocks_found = 0

        for page_num in range(total_pages):
            page = doc.load_page(page_num)
            page_dict = page.get_text("dict")

            # Har line ka flat data nikal lein: line_num, glyph codes, kya
            # is line mein tashkeel (superscript) character hai, aur kya
            # yeh line sirf ek quote-mark (") par mushtamil hai
            line_records = []
            line_counter = 0
            for block in page_dict.get("blocks", []):
                if block.get("type") != 0:  # sirf text blocks
                    continue
                for line in block.get("lines", []):
                    line_counter += 1
                    codes = []
                    tashkeel_count = 0
                    for span in line.get("spans", []):
                        span_text = span.get("text", "")
                        flags = span.get("flags", 0)
                        is_superscript_span = bool(flags & SUPERSCRIPT_BIT)
                        for ch in span_text:
                            if ch.strip():
                                codes.append(f"U+{ord(ch):04X}")
                                if is_superscript_span:
                                    tashkeel_count += 1
                    has_tashkeel = tashkeel_count > 0
                    is_quote_line = (codes == ["U+0022"])
                    line_records.append({
                        "line_num": line_counter,
                        "codes": codes,
                        "has_tashkeel": has_tashkeel,
                        "tashkeel_count": tashkeel_count,
                        "is_quote": is_quote_line,
                    })

            used_indices = set()
            cleaned_blocks = []

            # --- Signal 1: quote-mark (") delimited blocks ---
            pending_start = None
            for idx, rec in enumerate(line_records):
                if rec["is_quote"]:
                    if pending_start is None:
                        pending_start = idx + 1  # content starts after opening quote
                    else:
                        enclosed = line_records[pending_start:idx]
                        if any(r["has_tashkeel"] for r in enclosed) and enclosed:
                            cleaned_blocks.append(enclosed)
                            used_indices.update(range(pending_start, idx))
                        pending_start = None

            # --- Signal 2: fallback gap-tolerant grouping for tashkeel
            #     lines that weren't already captured inside a quote pair ---
            blocks = []
            current_block = []
            gap = 0
            for idx, rec in enumerate(line_records):
                if idx in used_indices:
                    if current_block:
                        blocks.append(current_block)
                        current_block = []
                    gap = 0
                    continue
                if rec["has_tashkeel"]:
                    if current_block and gap > FALLBACK_GAP_TOLERANCE:
                        blocks.append(current_block)
                        current_block = []
                    current_block.append(rec)
                    gap = 0
                elif current_block:
                    gap += 1
                    if gap > FALLBACK_GAP_TOLERANCE:
                        blocks.append(current_block)
                        current_block = []
                    else:
                        current_block.append(rec)
            if current_block:
                blocks.append(current_block)

            for blk in blocks:
                while blk and not blk[-1]["has_tashkeel"]:
                    blk = blk[:-1]
                while blk and not blk[0]["has_tashkeel"]:
                    blk = blk[1:]
                if blk:
                    cleaned_blocks.append(blk)

            # Page order ke hisaab se blocks ko sort kar dein
            cleaned_blocks.sort(key=lambda b: b[0]["line_num"])

            # --- FINAL FILTER: sirf woh blocks rakhein jin mein tashkeel
            #     ki density minimum threshold se zyada ho. Isse chhutpit
            #     ek-do tashkeel wale normal Urdu lafz (jaise "اللہ") false
            #     positive ke tor par report nahi honge. ---
            cleaned_blocks = [
                blk for blk in cleaned_blocks
                if sum(r["tashkeel_count"] for r in blk) >= min_tashkeel_in_block
            ]

            if cleaned_blocks:
                f.write(f"Page Number: {page_num + 1}\n")
                f.write("-" * 20 + "\n")
                for blk in cleaned_blocks:
                    total_blocks_found += 1
                    start_line = blk[0]["line_num"]
                    end_line = blk[-1]["line_num"]
                    if start_line == end_line:
                        f.write(f"  Arabic sentence detected (Line {start_line}):\n")
                    else:
                        f.write(f"  Arabic sentence detected (Lines {start_line}-{end_line}):\n")
                    for rec in blk:
                        hex_codes = " ".join(rec["codes"])
                        f.write(f"    -> Line {rec['line_num']}: {hex_codes}\n")
                f.write("\n")

    print(f"[Arabic Extraction] Complete! Total {total_blocks_found} Arabic sentence block(s) mile hain.")
    print(f"[Arabic Extraction] Report '{output_txt_path}' mein save ho gayi.")


def detect_fazool_question_marks(doc, output_txt_path):
    with open(output_txt_path, 'w', encoding='utf-8') as f:
        f.write("Fazool Question Marks (?) Detection Report\n")
        f.write("="*50 + "\n\n")

        total_pages = len(doc)
        print(f"[Question Mark Detection] Scanning for '?' started...")
        
        issues_found_count = 0

        for page_num in range(total_pages):
            page = doc.load_page(page_num)
            text = page.get_text()

            lines = text.split('\n')
            page_issues = []

            for line in lines:
                if '?' in line:
                    page_issues.append(line.strip())

            if page_issues:
                issues_found_count += len(page_issues)
                f.write(f"Page Number: {page_num + 1}\n")
                f.write("-" * 20 + "\n")
                for issue in page_issues:
                    f.write(f"Line: {issue}\n")
                f.write("\n")

    print(f"[Question Mark Detection] Complete! Total {issues_found_count} fazool '?' mile hain.")
    print(f"[Question Mark Detection] Report '{output_txt_path}' mein save ho gayi.")

def analyze_pdf(pdf_path, ignore_list):
    # Desktop ka path dynamically nikalna aur 'reports' folder banana
    desktop_path = os.path.join(os.path.expanduser("~"), "Desktop")
    reports_folder = os.path.join(desktop_path, "reports")

    if not os.path.exists(reports_folder):
        os.makedirs(reports_folder)
        print(f"Naya folder create ho gaya hai: {reports_folder}\n")

    # Output files ke paths set karna
    eng_output_file = os.path.join(reports_folder, "eng_word.txt")
    qmarks_output_file = os.path.join(reports_folder, "Q_marks.txt")
    arabic_output_file = os.path.join(reports_folder, "arabic_text.txt")

    try:
        doc = fitz.open(pdf_path)
    except Exception as e:
        print(f"Error: PDF file open nahi ho saki. Details: {e}")
        return

    print("="*50)
    print("Starting PDF Analysis...")
    print("="*50 + "\n")

    # Teeno functions ko call karna
    extract_english_from_pdf(doc, eng_output_file, texts_to_ignore=ignore_list)
    print("-" * 30)
    detect_fazool_question_marks(doc, qmarks_output_file)
    print("-" * 30)
    extract_arabic_from_pdf(
        doc, arabic_output_file,
        texts_to_ignore=ignore_list,
        min_tashkeel_in_block=MIN_TASHKEEL_IN_BLOCK,
    )

    # PDF close karna
    doc.close()
    
    print("\n" + "="*50)
    print(f"All tasks completed successfully! Teeno reports aapke Desktop ke 'reports' folder mein mojood hain.")
    print("="*50)

# --- Execution ---
if __name__ == "__main__":
    # Top par set kiye gaye variables yahan use ho rahe hain
    analyze_pdf(PDF_FILE_PATH, TEXTS_TO_IGNORE)