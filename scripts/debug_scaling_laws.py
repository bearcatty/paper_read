import sys
import os
import fitz

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.pdf_processor import extract_content

def debug_pdf():
    pdf_path = "/Users/bytedance/work/github/paper_read/Scaling Laws for Neural Language Models .pdf"
    if not os.path.exists(pdf_path):
        print(f"File not found at {pdf_path}")
        return

    with open(pdf_path, "rb") as f:
        content = f.read()

    print("Extracting content...")
    paper_id, title, sections = extract_content(content, "Scaling Laws.pdf")
    
    print(f"files Title: {title}")
    print(f"Num Sections: {len(sections)}")
    
    print("\n--- Sections Found ---")
    
    doc = fitz.open(pdf_path)
    print("\n--- Inspecting Page Elements ---")
    for i, page in enumerate(doc):
        drawings = page.get_drawings()
        images = page.get_images()
        if drawings:
            print(f"Page {i+1}: {len(drawings)} vector drawings, {len(images)} bitmap images")
            
    print("\n--- Sections Found ---")

    for s in sections:
        print(f"[{s['name']}] (Content Length: {len(s['content'])})")

if __name__ == "__main__":
    debug_pdf()
