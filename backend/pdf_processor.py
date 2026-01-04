
import re
import os
import time
import random
import io
import hashlib
from typing import Dict, Any, List, Tuple

from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.backend.pypdfium2_backend import PyPdfiumDocumentBackend

def sanitize_filename(name: str) -> str:
    return re.sub(r'[^a-zA-Z0-9]', '_', name).lower()

def extract_content(pdf_bytes: bytes, filename: str) -> Tuple[str, str, List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Extracts structured content from PDF bytes using Docling.
    Returns: (paper_id, title, list_of_sections, references)
    """
    
    # Generate Paper ID
    original_name = re.sub(r'\.pdf$', '', filename, flags=re.IGNORECASE)
    sanitized_name = sanitize_filename(original_name)
    paper_id = f"{sanitized_name}__{random.randint(0, 10000)}_{int(time.time())}"
    
    # Setup Paths
    assets_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "reader-app", "public", "assets", paper_id))
    os.makedirs(assets_dir, exist_ok=True)
    
    # Configure Docling Options
    pipeline_options = PdfPipelineOptions()
    pipeline_options.do_ocr = True # Enable OCR for better results on figures/scans
    pipeline_options.do_table_structure = True
    pipeline_options.images_scale = 2.0 # Higher res images
    pipeline_options.generate_picture_images = True
    
    # Create Converter
    converter = DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(
                pipeline_options=pipeline_options,
                backend=PyPdfiumDocumentBackend
            )
        }
    )
    
    print(f"Starting Docling conversion for {paper_id}...")
    
    # Convert Stream - Docling usually takes path, so verify stream support or use temp file
    # Writing to temp file is safer and more robust for now given Docling API
    temp_pdf_path = os.path.join(assets_dir, f"{paper_id}.pdf")
    with open(temp_pdf_path, "wb") as f:
        f.write(pdf_bytes)
        
    try:
        doc_result = converter.convert(temp_pdf_path)
        doc = doc_result.document
        
        # --- Markdown Generation ---
        # Export logic
        markdown_content = doc.export_to_markdown()
        
        # --- Title Extraction ---
        # Refined search: look for first "real" header (H1, then H2/H3)
        title = None
        # Common non-title keywords to ABSOLUTELY skip (instructions/meta)
        skip_kws = ["annotator", "step 1", "sample output", "instruction", "qwen team", "abstract", "introduction", "system prompt", "input prompt", "input chained prompt", "authors"]
        
        # Check H1, then H2, then H3
        candidates = []
        for level in [1, 2, 3]:
            pattern = rf'^{"#" * level} (.*)$'
            matches = re.finditer(pattern, markdown_content, re.MULTILINE)
            for match in matches:
                candidate = match.group(1).strip()
                if any(kw in candidate.lower() for kw in skip_kws):
                    continue
                if 5 < len(candidate) < 150:
                    # Score candidates: keywords like 'Qwen' or 'Report' increase priority
                    score = 0
                    if "qwen" in candidate.lower(): score += 10
                    if "report" in candidate.lower(): score += 5
                    if level == 1: score += 5
                    
                    candidates.append((score, candidate))
        
        if candidates:
            # Sort by score descending
            candidates.sort(key=lambda x: x[0], reverse=True)
            title = candidates[0][1]

        if not title:
            # Fallback to doc name or filename
            title = doc.name or sanitized_name.replace("_", " ").title()

        if not title or title.lower() == "untitled" or len(title) < 3:
             title = sanitized_name.replace("_", " ").title()

        # Clean up title if it contains Markdown
        title = re.sub(r'[*_`#]', '', title).strip()

        # --- Asset Extraction ---
        # We need to manually save images and map them.
        image_paths = []
        for i, pic in enumerate(doc.pictures):
            if pic.image:
                try:
                    # Get PIL Image from ImageRef
                    pil_img = None
                    if hasattr(pic.image, 'pil_image'):
                        pil_img = pic.image.pil_image
                    elif hasattr(pic.image, 'save'):
                        pil_img = pic.image
                    
                    if pil_img:
                        img_filename = f"figure_{i}.png"
                        img_path = os.path.join(assets_dir, img_filename)
                        pil_img.save(img_path)
                        # Relative path for frontend
                        image_paths.append(f"assets/{paper_id}/{img_filename}")
                except Exception as e:
                    print(f"Error saving image {i}: {e}")

        # --- Section Parsing ---
        # Convert Markdown to our Structure, injecting assets
        sections, references = parse_markdown_to_sections(markdown_content, paper_id, image_paths)
        
        return paper_id, title, sections, references
        
    except Exception as e:
        print(f"Docling conversion failed: {e}")
        # Cleanup temp file
        if os.path.exists(temp_pdf_path):
             os.remove(temp_pdf_path)
        raise e
    finally:
        # Cleanup temp file if not needed (optional, keeping it might be useful for debug)
        if os.path.exists(temp_pdf_path):
             os.remove(temp_pdf_path)


def parse_markdown_to_sections(markdown_text: str, paper_id: str, image_paths: List[str]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Parses a Markdown string into a list of Section objects and maps images.
    """
    lines = markdown_text.split('\n')
    sections = []
    current_section = {"name": "Introduction", "content": "", "assets": []}
    references = []
    
    img_cursor = 0
    in_ref_block = False
    
    for line in lines:
        stripped = line.strip()
        
        # Check for Header (Markdown style)
        if stripped.startswith('#'):
            # Determine Header Level
            level = 0
            for char in stripped:
                if char == '#': level += 1
                else: break
            
            header_text = stripped[level:].strip()
            # Clean Markdown bold/italics from header
            header_text = re.sub(r'[*_`]', '', header_text).strip()
            
            if not header_text: continue
                
            if "reference" in header_text.lower() or "bibliography" in header_text.lower():
                in_ref_block = True
            else:
                in_ref_block = False

            if current_section["content"].strip() or current_section["assets"]:
                sec_id = sanitize_filename(current_section["name"])
                sections.append({**current_section, "id": sec_id})
            
            current_section = {"name": header_text, "content": "", "assets": []}
            
        else:
            # Content Line
            if in_ref_block:
                if re.match(r'\[?\d+\]?\.?', stripped):
                    references.append({
                        "key": stripped.split(' ')[0].strip('[]().'), 
                        "content": stripped 
                    })
            else:
                # Handle images placeholders from Docling: <!-- image -->
                if "<!-- image -->" in line:
                    if img_cursor < len(image_paths):
                        asset_idx = len(current_section["assets"])
                        current_section["assets"].append({
                            "type": "image",
                            "content": image_paths[img_cursor]
                        })
                        line = line.replace("<!-- image -->", f"\n\n[[IMAGE:{asset_idx}]]\n\n")
                        img_cursor += 1
                    else:
                        line = line.replace("<!-- image -->", "") # Remove orphan placeholders
                
                current_section["content"] += line + "\n"

    # Append last section
    if current_section["content"].strip() or current_section["assets"]:
        sec_id = sanitize_filename(current_section["name"])
        sections.append({**current_section, "id": sec_id})
        
    return sections, references
