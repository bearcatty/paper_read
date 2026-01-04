
import sys
import os
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.backend.pypdfium2_backend import PyPdfiumDocumentBackend

def debug_docling():
    pdf_path = "scratchpad/2508.02324.pdf"
    pipeline_options = PdfPipelineOptions()
    pipeline_options.generate_picture_images = True
    
    converter = DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(
                pipeline_options=pipeline_options,
                backend=PyPdfiumDocumentBackend
            )
        }
    )
    
    result = converter.convert(pdf_path)
    doc = result.document
    
    print(f"Total Pictures: {len(doc.pictures)}")
    for i, pic in enumerate(doc.pictures[:5]):
        print(f"Pic {i}: type={type(pic)}, has_image={pic.image is not None}")
        if pic.image:
             print(f"  Image Type: {type(pic.image)}")
             if hasattr(pic.image, 'save'):
                  print("  Has 'save' method")

if __name__ == "__main__":
    debug_docling()
