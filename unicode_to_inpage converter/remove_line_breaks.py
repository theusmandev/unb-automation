import os

# ====== Yahan apni file ka path likhen ======
INPUT_PATH = r"E:\unb-workstation\InPage DNA\Episode 5\4.txt"
# ============================================

folder = os.path.dirname(INPUT_PATH)
name, ext = os.path.splitext(os.path.basename(INPUT_PATH))
OUTPUT_PATH = os.path.join(folder, f"{name}_no_blank_lines{ext}")

removed = 0
kept = 0

# newline="" ka matlab: line endings bilkul waisi hi rahengi jaisi original file mein hain
with open(INPUT_PATH, "r", encoding="utf-8", newline="") as fin, \
     open(OUTPUT_PATH, "w", encoding="utf-8", newline="") as fout:
    for line in fin:
        if line.strip() == "":   # khali line (ya sirf spaces wali line)
            removed += 1
            continue
        fout.write(line)         # baqi line bilkul unchanged
        kept += 1

print(f"Done. Kept: {kept} lines, Removed blank lines: {removed}")
print(f"New file: {OUTPUT_PATH}")