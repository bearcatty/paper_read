from typing import List, Dict, Any, Optional
from backend.database import (
    get_all_papers, get_paper_by_id, get_sections_by_paper_id,
    get_assets_by_section_id, get_translation, get_hash,
    upsert_paper, delete_paper, get_references_by_paper_id,
    get_tags_by_paper_id, update_last_read, get_recent_papers, get_newest_papers
)
from backend.pdf_processor import extract_content
from backend.arxiv_processor import ingest_arxiv_html_stream, extract_arxiv_id
from backend.chunker import SmartChunker

smart_chunker = SmartChunker()

def list_papers_service(user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    papers = get_all_papers()
    for paper in papers:
        paper["tags"] = get_tags_by_paper_id(paper["id"], user_id)
    return papers

def update_last_read_service(paper_id: str, user_id: str):
    update_last_read(paper_id, user_id)

def get_recent_papers_service(user_id: str, limit: int = 4) -> List[Dict[str, Any]]:
    papers = get_recent_papers(user_id, limit)
    for p in papers:
        p["tags"] = get_tags_by_paper_id(p["id"], user_id)
    return papers

def get_newest_papers_service(user_id: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
    papers = get_newest_papers(limit)
    for p in papers:
        p["tags"] = get_tags_by_paper_id(p["id"], user_id)
    return papers

def get_paper_service(paper_id: str) -> Optional[Dict[str, Any]]:
    paper = get_paper_by_id(paper_id)
    if not paper:
        return None
    
    paper["tags"] = get_tags_by_paper_id(paper_id)
    
    sections = get_sections_by_paper_id(paper_id)
    enriched_sections = []
    
    for section in sections:
        assets = get_assets_by_section_id(section['id'])
        chunks_text = smart_chunker.chunk_text(section['content'])
        
        chunk_data = []
        for index, chunk in enumerate(chunks_text):
            c_hash = get_hash(chunk)
            cached = get_translation(c_hash)
            
            # Get importance: priority to cached translation, fallback to generic importance
            importance = 1
            if cached and 'importance' in cached:
                importance = cached['importance']
            else:
                from ..database import get_chunk_importance
                importance = get_chunk_importance(c_hash)

            chunk_data.append({
                "id": f"{section['id']}_chunk_{index}",
                "text": chunk,
                "translation": cached['translation_text'] if cached else None,
                "importance": importance,
                "content_hash": c_hash
            })

        enriched_sections.append({
            **section,
            "chunks": chunk_data,
            "assets": assets
        })
        
    paper["sections"] = enriched_sections
    paper["references"] = get_references_by_paper_id(paper_id)
    # source_html is already in the 'paper' dict from get_paper_by_id(paper_id)
    return paper

async def upload_paper_service(file_bytes: bytes, filename: str) -> str:
    paper_id, title, sections, references = extract_content(file_bytes, filename)
    
    paper_data = {
        "id": paper_id,
        "title": title,
        "sections": sections,
        "references": references # Pass references to upsert
    }
    
    upsert_paper(paper_data)
    return paper_id

def delete_paper_service(paper_id: str) -> bool:
    return delete_paper(paper_id)

async def ingest_arxiv_service(arxiv_id_or_url: str, title_override: Optional[str] = None):
    from ..arxiv_processor import ingest_arxiv_html_stream, extract_arxiv_id
    from ..database import check_paper_exists_by_arxiv_id
    
    # Extract ID if URL is provided
    arxiv_id = extract_arxiv_id(arxiv_id_or_url) or arxiv_id_or_url
    
    # Check if exists
    existing_id = check_paper_exists_by_arxiv_id(arxiv_id)
    if existing_id:
        yield {"status": "Paper already exists in library.", "paper_id": existing_id, "already_exists": True}
        return

    try:
        async for update in ingest_arxiv_service_html(arxiv_id):
            yield update
    except Exception as e:
        error_msg = str(e)
        if any(x in error_msg for x in ["HTML", "404", "Extraction failed", "No content", "No sections"]):
            yield {"status": "ArXiv HTML not available or empty. Falling back to PDF parse..."}
            pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
            try:
                import requests
                resp = requests.get(pdf_url)
                resp.raise_for_status()
                
                # Use PDF processor
                paper_id, title, sections, references = extract_content(resp.content, f"{arxiv_id}.pdf")
                
                # Use title override if provided and fallback title is weak
                final_title = title
                if title_override and (not title or title == "Untitled Paper"):
                    final_title = title_override
                
                if not sections:
                    raise Exception("PDF extraction failed: No sections found.")
                
                paper_data = {
                    "id": paper_id,
                    "title": final_title,
                    "sections": sections,
                    "references": references
                }
                upsert_paper(paper_data)
                
                # Background analysis
                from .importance_service import analyze_paper_importance
                import asyncio
                asyncio.create_task(analyze_paper_importance(paper_id))
                
                yield {"status": "Complete! (PDF Fallback used)", "paper_id": paper_id}
            except Exception as pdf_err:
                yield {"error": f"ArXiv Ingest failed (HTML & PDF): {str(pdf_err)}"}
        else:
            yield {"error": f"ArXiv Ingest error: {str(e)}"}

async def ingest_arxiv_service_html(arxiv_id: str):
    async for update in ingest_arxiv_html_stream(arxiv_id):
        if update.get("error"):
            raise Exception(update["error"])
            
        if update.get("done"):
            if not update.get("sections"):
                yield {"error": "Ingest failed: No content sections found in HTML."}
                return

            paper_data = {
                "id": update["paper_id"],
                "title": update["title"],
                "sections": update["sections"],
                "references": update["references"],
                "source_html": update.get("source_html")
            }
            upsert_paper(paper_data)
            
            from .importance_service import analyze_paper_importance
            import asyncio
            asyncio.create_task(analyze_paper_importance(update["paper_id"]))
            
            yield {"status": "Complete! Analyzing importance in background...", "paper_id": update["paper_id"]}
        else:
            yield update
