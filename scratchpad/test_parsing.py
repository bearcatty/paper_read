
import sys
import os

sys.path.append(os.getcwd())
from backend.pdf_processor import extract_content

def test_parsing():
    pdf_path = "scratchpad/2508.02324.pdf"
    with open(pdf_path, 'rb') as f:
        pdf_bytes = f.read()
    
    paper_id, title, sections, references = extract_content(pdf_bytes, pdf_path)
    
    print(f"Title: {title}")
    print(f"Sections: {len(sections)}")
    
    with_assets = [s for s in sections if s['assets']]
    print(f"Sections with assets: {len(with_assets)}")
    
    for i, sec in enumerate(with_assets[:3]):
        print(f"Sec '{sec['name']}': {len(sec['assets'])} assets. First content bit: {sec['content'][:100]}...")

if __name__ == "__main__":
    test_parsing()
