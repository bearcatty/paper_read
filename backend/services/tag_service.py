import uuid
from typing import List, Dict, Any, Optional
import backend.database as db

def list_tags() -> List[Dict[str, Any]]:
    return db.get_all_tags()

def create_tag(name: str) -> str:
    tag_id = str(uuid.uuid4())
    db.create_tag(tag_id, name)
    return tag_id

def delete_tag(tag_id: str):
    db.delete_tag(tag_id)

def add_tag_to_paper(paper_id: str, tag_id: str, user_id: str):
    db.add_tag_to_paper(paper_id, tag_id, user_id)

def remove_tag_from_paper(paper_id: str, tag_id: str):
    db.remove_tag_from_paper(paper_id, tag_id)

def get_tags_for_paper(paper_id: str, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    return db.get_tags_by_paper_id(paper_id, user_id)

def get_papers_for_tag(tag_id: str, user_id: str) -> List[Dict[str, Any]]:
    papers = db.get_papers_by_tag(tag_id)
    for p in papers:
        p["tags"] = db.get_tags_by_paper_id(p["id"], user_id)
    return papers
