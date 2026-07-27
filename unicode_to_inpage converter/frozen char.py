import docx
import unicodedata

# Aap ki file ka path
input_file = r"C:\Users\PCS\Downloads\final fixed.docx"

# Nayi theek ki hui file ka path
output_file = r"C:\Users\PCS\Downloads\Rang e sharab_PERFECT.docx"

try:
    doc = docx.Document(input_file)
    new_doc = docx.Document()
    
    for para in doc.paragraphs:
        text = para.text
        
        if text.strip():
            # YAHAN JADOO HAI: Yeh line frozen letters ko normal Urdu mein badal degi
            normal_text = unicodedata.normalize('NFKC', text)
            
            new_doc.add_paragraph(normal_text)
            new_doc.add_paragraph("") # Aik khali line chhorne ke liye
            
    new_doc.save(output_file)
    print("Mubarrak ho! Saara text normal Urdu mein badal gaya hai.")
    print("Ab 'Rang e sharab_PERFECT.docx' open karein aur font change kar ke dekhein.")

except Exception as e:
    print("Masla aa gaya:", e)