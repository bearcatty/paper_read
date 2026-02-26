from fastapi import FastAPI, UploadFile, File, HTTPException, Query, Header, Depends
from typing import Optional, List, Dict, Any
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import StreamingResponse
import uvicorn
import os
import httpx
import json

from backend.database import init_db
from backend.models import ChatRequest, TranslateRequest
from backend.chunker import SmartChunker
from backend.services.translation_service import stream_translate_service, LM_STUDIO_URL
from backend.database import (
    update_translation_task_status,
    get_translation_task,
    create_or_update_translation_task,
    get_setting,
    set_setting,
    get_annotations_by_paper_id,
    save_annotation,
    delete_annotation
)
from backend.arxiv_processor import search_arxiv
from backend.services.paper_service import (
    list_papers_service, get_paper_service, 
    upload_paper_service, delete_paper_service,
    ingest_arxiv_service, update_last_read_service,
    get_recent_papers_service, get_newest_papers_service
)
from backend.services.collection_service import (
    list_collections_service, create_collection_service,
    delete_collection_service, add_paper_to_collection_service,
    remove_paper_from_collection_service, list_collection_papers_service
)
from backend.services.tag_service import (
    list_tags, create_tag, delete_tag,
    add_tag_to_paper, remove_tag_from_paper,
    get_tags_for_paper, get_papers_for_tag
)
from backend.services.user_service import (
    list_users_service, create_user_service
)
from backend.services.export_service import (
    export_profile_bundle_service, import_profile_bundle_service
)
from backend.services.subscription_service import (
    list_subscriptions_service, add_subscription_service,
    delete_subscription_service, sync_subscription_service
)
from backend.services.activity_service import get_activity_feed_service
from backend.services.importance_service import rate_section_service, get_community_heatmap_service
from backend.services.summary_service import generate_deep_summary_service, get_deep_summary_service

app = FastAPI()
smart_chunker = SmartChunker()

# --- Helpers ---
def get_user_id(x_user_id: str = Header(default="default-user")):
    return x_user_id

# CORS Setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Static Assets ---
assets_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "reader-app", "public", "assets"))
app.mount("/api/assets", StaticFiles(directory=assets_path), name="assets")

@app.on_event("startup")
def startup_event():
    init_db()

# --- Paper Routes ---

@app.get("/api/papers")
def list_papers(user_id: str = Depends(get_user_id)):
    return list_papers_service(user_id)

@app.get("/api/papers/recent")
def get_recent_papers_endpoint(limit: int = 4, user_id: str = Depends(get_user_id)):
    return get_recent_papers_service(user_id, limit)

@app.get("/api/papers/new")
def get_newest_papers_endpoint(limit: int = 10, user_id: str = Depends(get_user_id)):
    return get_newest_papers_service(user_id, limit)

@app.get("/api/papers/{paper_id}")
def get_paper(paper_id: str):
    paper = get_paper_service(paper_id)
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    
    # Fix asset paths in source_html for native rendering
    if paper.get("source_html"):
        import re
        html = paper["source_html"]
        # 1. Remove <base> tags that mess up relative paths
        html = re.sub(r'<base\s+[^>]*>', '', html)
        
        # Remove LaTeXML specific metadata that clutters the view
        meta_selectors = [r'ltx_page_footer', r'ltx_page_header', r'ltx_navigation', r'ltx_sidebar']
        for selector in meta_selectors:
            # Matches tags with the class, including nested content
            # We use a broad match for div/header/footer/nav tags with these classes
            pattern = rf'<(div|header|footer|nav)\s+[^>]*class=["\'][^"\']*{selector}[^"\']*["\'][^>]*>.*?</\1>'
            html = re.sub(pattern, '', html, flags=re.DOTALL | re.IGNORECASE)
            
        # 2. Match src="assets/...". ArXiv processor saves to assets/paper_id/filename
        # We want to point to /api/assets/paper_id/filename
        # Logic: Ensure it starts with /api/ if it doesn't already, but only for assets/ matches
        html = re.sub(r'src=["\']assets/([^"\']+)["\']', rf'src="/api/assets/\1"', html)
        html = re.sub(r'href=["\']assets/([^"\']+)["\']', rf'href="/api/assets/\1"', html)
        
        # Handle cases where it was already prefixed with /api/ (to avoid double prefixing)
        html = html.replace('/api//api/', '/api/')
            
        # 3. Handle relative arxiv static paths
        html = html.replace('href="/static/', 'href="https://arxiv.org/static/')
        html = html.replace('src="/static/', 'src="https://arxiv.org/static/')
        
        paper["source_html"] = html
        
    return paper

@app.post("/api/upload")
async def upload_paper(paper: UploadFile = File(...)):
    if not paper.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files allowed")
    try:
        content = await paper.read()
        paper_id = await upload_paper_service(content, paper.filename)
        return {"success": True, "paperId": paper_id}
    except Exception as e:
        print(f"Error processing PDF: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/ingest/arxiv/stream")
async def ingest_arxiv_stream(url: str = Query(...), title: Optional[str] = Query(None)):
    async def event_generator():
        try:
            async for update in ingest_arxiv_service(url, title):
                yield f"data: {json.dumps(update)}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"
    
    return StreamingResponse(event_generator(), media_type="text/event-stream")

@app.delete("/api/papers/{paper_id}")
def remove_paper(paper_id: str):
    if delete_paper_service(paper_id):
        return {"success": True}
    raise HTTPException(status_code=404, detail="Paper not found")

@app.post("/api/papers/{paper_id}/touch")
def touch_paper(paper_id: str, user_id: str = Depends(get_user_id)):
    update_last_read_service(paper_id, user_id)
    return {"success": True}


# --- Collections Routes ---

@app.get("/api/collections")
def list_collections(user_id: str = Depends(get_user_id)):
    return list_collections_service(user_id)

@app.post("/api/collections")
def create_new_collection(data: dict, user_id: str = Depends(get_user_id)):
    name = data.get("name")
    if not name:
        raise HTTPException(status_code=400, detail="Name is required")
    col_id = create_collection_service(name, user_id)
    return {"success": True, "id": col_id}

@app.get("/api/papers/{paper_id}/deep-summary")
async def get_deep_summary(paper_id: str):
    summary = await get_deep_summary_service(paper_id)
    if not summary:
        raise HTTPException(status_code=404, detail="Summary not found")
    return summary

@app.post("/api/papers/{paper_id}/deep-summary")
async def generate_deep_summary(paper_id: str, force: bool = Query(False)):
    try:
        summary = await generate_deep_summary_service(paper_id, force=force)
        return summary
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/api/collections/{collection_id}")
def remove_collection(collection_id: str):
    delete_collection_service(collection_id)
    return {"success": True}

@app.get("/api/collections/{collection_id}/papers")
def list_collection_papers(collection_id: str, user_id: str = Depends(get_user_id)):
    return list_collection_papers_service(collection_id, user_id)

# --- Tags Routes ---

@app.get("/api/tags")
def get_tags():
    return list_tags()

@app.post("/api/tags")
def create_new_tag(data: dict):
    if "name" not in data:
        raise HTTPException(status_code=400, detail="Tag name required")
    tag_id = create_tag(data["name"])
    return {"id": tag_id, "name": data["name"]}

@app.delete("/api/tags/{tag_id}")
def delete_existing_tag(tag_id: str):
    delete_tag(tag_id)
    return {"success": True}

@app.get("/api/papers/{paper_id}/tags")
def get_paper_tags(paper_id: str):
    return get_tags_for_paper(paper_id)

@app.post("/api/papers/{paper_id}/tags/{tag_id}")
def assign_tag_to_paper(paper_id: str, tag_id: str, user_id: str = Depends(get_user_id)):
    add_tag_to_paper(paper_id, tag_id, user_id)
    return {"success": True}

@app.delete("/api/papers/{paper_id}/tags/{tag_id}")
def unassign_tag_from_paper(paper_id: str, tag_id: str):
    remove_tag_from_paper(paper_id, tag_id)
    return {"success": True}

@app.get("/api/tags/{tag_id}/papers")
def get_papers_by_selected_tag(tag_id: str, user_id: str = Depends(get_user_id)):
    return get_papers_for_tag(tag_id, user_id)

@app.post("/api/collections/{collection_id}/papers/{paper_id}")
def add_to_collection(collection_id: str, paper_id: str):
    add_paper_to_collection_service(collection_id, paper_id)
    return {"success": True}

@app.delete("/api/collections/{collection_id}/papers/{paper_id}")
def remove_from_collection(collection_id: str, paper_id: str):
    remove_paper_from_collection_service(collection_id, paper_id)
    return {"success": True}

# --- User Routes ---

@app.get("/api/users")
def get_users_list():
    return list_users_service()

@app.post("/api/users")
def add_user(data: Dict[str, str]):
    return create_user_service(data["name"])

@app.get("/api/users/export")
def export_profile(user_id: str = Depends(get_user_id)):
    return export_profile_bundle_service(user_id)

@app.post("/api/users/import")
def import_profile(bundle: Dict[str, Any], user_id: str = Depends(get_user_id)):
    import_profile_bundle_service(user_id, bundle)
    return {"success": True}

# --- Subscription Routes ---

@app.get("/api/subscriptions")
def get_subscriptions(user_id: str = Depends(get_user_id)):
    return list_subscriptions_service(user_id)

@app.post("/api/subscriptions")
def create_subscription(data: Dict[str, str], user_id: str = Depends(get_user_id)):
    return add_subscription_service(user_id, data["name"], data["url"])

@app.delete("/api/subscriptions/{sub_id}")
def remove_subscription(sub_id: str):
    delete_subscription_service(sub_id)
    return {"success": True}

@app.post("/api/subscriptions/{sub_id}/sync")
async def sync_sub(sub_id: str):
    await sync_subscription_service(sub_id)
    return {"success": True}

# --- Activity Routes ---

@app.get("/api/activity/feed")
def get_activity_feed(user_id: str = Depends(get_user_id)):
    return get_activity_feed_service(user_id)

@app.get("/api/papers/{paper_id}/importance-heatmap")
async def get_importance_heatmap(paper_id: str):
    return get_community_heatmap_service(paper_id)

@app.post("/api/papers/{paper_id}/importance")
async def rate_importance(paper_id: str, data: dict, user_id: str = Depends(get_user_id)):
    return rate_section_service(
        user_id, 
        paper_id, 
        data.get('section_id'), 
        data.get('content_hash'), 
        data.get('importance', 1)
    )

# --- Translation / AI ---

@app.post("/api/chat")
async def chat_proxy(request: ChatRequest):
    async with httpx.AsyncClient() as client:
        try:
            payload = request.dict()
            # If model is not explicitly sent or is the old default, check settings
            if not payload.get('model') or payload.get('model') == 'gpt-oss-20b':
                configured_model = get_setting('default_model', 'gpt-oss-20b')
                payload['model'] = configured_model
                
            resp = await client.post(
                f"{LM_STUDIO_URL}/chat/completions",
                json=payload,
                timeout=60.0
            )
            return resp.json()
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"LM Studio Error: {str(e)}")

@app.get("/api/models")
async def list_models_proxy():
    async with httpx.AsyncClient() as client:
        try:
            # Use v0 API to get load status (loaded/not-loaded)
            resp = await client.get("http://localhost:1234/api/v0/models", timeout=5.0)
            return resp.json()
        except Exception as e:
            print(f"Error fetching models from LM Studio: {e}")
            return {"data": []} # Return empty list if server is down

@app.get("/api/arxiv/search")
async def search_arxiv_api(query: str = Query(...)):
    results = search_arxiv(query)
    return {"results": results}

@app.get("/api/translate/stream")
async def stream_translate(sectionId: str = Query(...), text: Optional[str] = Query(None), force: bool = Query(False), user_id: str = Depends(get_user_id)):
    async def event_generator():
        # Fallback to database if text is missing or for large payloads
        content = text
        if not content:
            from .database import get_db_connection
            conn = get_db_connection()
            try:
                row = conn.execute("SELECT content FROM sections WHERE id = ?", (sectionId,)).fetchone()
                if row:
                    content = row['content']
            finally:
                conn.close()
        
        if not content:
            yield f"data: {json.dumps({'error': 'Section content not found'})}\n\n"
            return

        # Initialize or update task status
        chunks = smart_chunker.chunk_text(content)
        create_or_update_translation_task(sectionId, "running", 0, len(chunks))

        async for data in stream_translate_service(sectionId, content, smart_chunker, user_id=user_id, force=force):
            yield f"data: {data}\n\n"
        
        # Mark as completed if it finished naturally
        task = get_translation_task(sectionId)
        if task and task['status'] == 'running':
            update_translation_task_status(sectionId, "completed")
            
    return StreamingResponse(
        event_generator(), 
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no" # Prevent Nginx/Proxy buffering
        }
    )

# --- Translation Control ---

@app.post("/api/translate/pause")
def pause_translate(sectionId: str = Query(...)):
    update_translation_task_status(sectionId, "paused")
    return {"success": True}

@app.post("/api/translate/resume")
def resume_translate(sectionId: str = Query(...)):
    update_translation_task_status(sectionId, "running")
    return {"success": True}

@app.post("/api/translate/abort")
def abort_translate(sectionId: str = Query(...)):
    update_translation_task_status(sectionId, "aborted")
    return {"success": True}

@app.get("/api/translate/status/{sectionId}")
def get_translate_status(sectionId: str):
    task = get_translation_task(sectionId)
    if not task:
        return {"status": "none"}
    return dict(task)

# --- Annotations ---

@app.get("/api/papers/{paper_id}/annotations")
def list_annotations(paper_id: str):
    return get_annotations_by_paper_id(paper_id)

@app.post("/api/annotations")
def create_annotation(annotation: dict):
    # 'annotation' here follows the Annotation model structure
    try:
        annot_id = save_annotation(annotation)
        return {"success": True, "id": annot_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/api/annotations/{annotation_id}")
def remove_annotation(annotation_id: str):
    if delete_annotation(annotation_id):
        return {"success": True}
    raise HTTPException(status_code=404, detail="Annotation not found")

# --- Settings ---

@app.get("/api/settings/{key}")
def get_setting_endpoint(key: str):
    val = get_setting(key)
    return {"key": key, "value": val}

@app.post("/api/settings")
async def set_setting_endpoint(config: dict):
    for key, value in config.items():
        set_setting(key, value)
    return {"success": True}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
