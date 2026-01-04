
import sys
import os
import json
from docling.document_converter import DocumentConverter

def test_docling():
    pdf_path = "scratchpad/2508.02324.pdf"
    print(f"Converting {pdf_path} with Docling...")
    
    try:
        converter = DocumentConverter()
        result = converter.convert(pdf_path)
        doc = result.document
        
        md_output = doc.export_to_markdown()
        
        print("\n--- Markdown Output Preview (First 500 chars) ---")
        print(md_output[:500])
        
        print("\n--- Structural Analysis ---")
        print(f"Title: {doc.name}")
        
        # Count headers/sections
        headers = [item for item in doc.main_text if item.label == 'section_header']
        print(f"Detected Headers: {len(headers)}")
        
        # Check for tables
        tables = [item for item in doc.tables]
        print(f"Detected Tables: {len(tables)}")
        
        # Check for images/figures
        figures = [item for item in doc.pictures]
        print(f"Detected Figures: {len(figures)}")

        print("\n--- Table Sample ---")
        if tables:
            print(tables[0].export_to_markdown())
            
        # Save full MD for manual inspection if needed
        with open("scratchpad/docling_output.md", "w") as f:
            f.write(md_output)
            print("\nFull Markdown saved to scratchpad/docling_output.md")

    except Exception as e:
        print(f"Docling Error: {e}")

if __name__ == "__main__":
    test_docling()
