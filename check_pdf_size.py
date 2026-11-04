import fitz  # PyMuPDF library (install via: pip install pymupdf)

def check_pdf_dimensions(file_path):
    try:
        # PDF file open karein
        doc = fitz.open(file_path)
        
        # Pehle safhay (page 0) ki dimensions get karein
        page = doc[0] 
        width_pts = page.rect.width
        height_pts = page.rect.height
        
        # Points ko inches aur millimeters mein convert karein
        # (1 inch = 72 points, 1 inch = 25.4 mm)
        width_in = width_pts / 72
        height_in = height_pts / 72
        
        width_mm = width_in * 25.4
        height_mm = height_in * 25.4
        
        print("-" * 40)
        print(f"📄 PDF File: {file_path}")
        print("-" * 40)
        print(f"📏 Size (Points): {width_pts:.2f} x {height_pts:.2f} pts")
        print(f"📏 Size (Inches): {width_in:.2f} x {height_in:.2f} inches")
        print(f"📏 Size (mm)    : {width_mm:.2f} x {height_mm:.2f} mm")
        
        # Standard sizes ka andaza
        if abs(width_mm - 148) < 5 and abs(height_mm - 210) < 5:
            print("📌 Note: Ye taqreeban A5 size hai (Novel standard).")
        elif abs(width_mm - 210) < 5 and abs(height_mm - 297) < 5:
            print("📌 Note: Ye taqreeban A4 size hai.")
            
        doc.close()
        
    except Exception as e:
        # Line 37 ko single line f-string se replace kar diya gaya hai
        print(f"⚠️ Error: File read nahi ho saki. \nDetails: {e}")

# Yahan apne novel ki PDF ka exact path enter karein
pdf_path = r"C:\Users\PCS\Downloads\Dasht e Sous by Jameela Hashmi.pdf"

check_pdf_dimensions(pdf_path)