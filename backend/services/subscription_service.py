import uuid
import httpx
from typing import List, Dict, Any
from backend.database import get_db_connection
from backend.services.export_service import import_profile_bundle_service

def list_subscriptions_service(user_id: str) -> List[Dict[str, Any]]:
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('SELECT * FROM subscriptions WHERE user_id = ? ORDER BY created_at DESC', (user_id,))
    return [dict(row) for row in c.fetchall()]

def add_subscription_service(user_id: str, name: str, url: str) -> Dict[str, Any]:
    sub_id = str(uuid.uuid4())[:8]
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('INSERT INTO subscriptions (id, user_id, name, url) VALUES (?, ?, ?, ?)', 
              (sub_id, user_id, name, url))
    conn.commit()
    conn.close()
    return {"id": sub_id, "name": name, "url": url}

def delete_subscription_service(sub_id: str):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('DELETE FROM subscriptions WHERE id = ?', (sub_id,))
    conn.commit()
    conn.close()

async def sync_subscription_service(sub_id: str):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('SELECT * FROM subscriptions WHERE id = ?', (sub_id,))
    sub = c.fetchone()
    if not sub:
        return
    
    sub = dict(sub)
    user_id = sub['user_id']
    url = sub['url']
    
    async with httpx.AsyncClient() as client:
        resp = await client.get(url, timeout=10.0)
        resp.raise_for_status()
        bundle = resp.json()
        
    # reconciliation logic (modified to prefix collections/tags if needed)
    # For now, let's use the standard import but we could refine it later
    # to tag them as [S] in the service
    
    # We tweak the bundle before import to add prefixes
    if 'collections' in bundle:
        for col in bundle['collections']:
            if not col['name'].startswith('[S]'):
                col['name'] = f"[S] {col['name']} ({sub['name']})"
                
    if 'tags' in bundle:
        for tag in bundle['tags']:
            if not tag['name'].startswith('[S]'):
                tag['name'] = f"[S] {tag['name']}"

    import_profile_bundle_service(user_id, bundle)
    
    # Update last_synced
    c.execute('UPDATE subscriptions SET last_synced = CURRENT_TIMESTAMP WHERE id = ?', (sub_id,))
    conn.commit()
    conn.close()
