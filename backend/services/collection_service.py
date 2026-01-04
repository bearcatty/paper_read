from typing import List, Dict, Any, Optional
import uuid
from backend.database import (
    get_all_collections, create_collection as db_create_collection,
    delete_collection as db_delete_collection, add_paper_to_collection,
    remove_paper_from_collection, get_papers_by_collection, get_tags_by_paper_id
)

def list_collections_service(user_id: str) -> List[Dict[str, Any]]:
    return get_all_collections(user_id)

def create_collection_service(name: str, user_id: str) -> str:
    collection_id = str(uuid.uuid4())[:8]
    db_create_collection(collection_id, name, user_id)
    return collection_id

def delete_collection_service(collection_id: str):
    db_delete_collection(collection_id)

def add_paper_to_collection_service(collection_id: str, paper_id: str):
    add_paper_to_collection(collection_id, paper_id)

def remove_paper_from_collection_service(collection_id: str, paper_id: str):
    remove_paper_from_collection(collection_id, paper_id)

def list_collection_papers_service(collection_id: str, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    papers = get_papers_by_collection(collection_id)
    for p in papers:
        p["tags"] = get_tags_by_paper_id(p["id"], user_id)
    return papers
