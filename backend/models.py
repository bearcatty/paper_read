from pydantic import BaseModel
from typing import List, Optional

class ChatRequest(BaseModel):
    messages: List[dict]
    model: Optional[str] = "gpt-3.5-turbo"
    temperature: Optional[float] = 0.7

class TranslateRequest(BaseModel):
    sectionId: str
    text: str

class Annotation(BaseModel):
    id: Optional[str] = None
    paper_id: str
    section_id: str
    text: str  # The selected text
    comment: Optional[str] = None
    color: str = "#ffeb3b" # Default yellow highlight
    author: str = "admin"
    created_at: Optional[str] = None
