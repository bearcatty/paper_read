import uuid
from typing import List, Dict, Any
from backend.database import get_db_connection

def rate_section_service(user_id: str, paper_id: str, section_id: str, content_hash: str, importance: int):
    conn = get_db_connection()
    c = conn.cursor()
    
    # Check for existing rating to perform an upsert
    # Priority on section_id if available
    if section_id:
        c.execute('SELECT id FROM importance_ratings WHERE user_id = ? AND paper_id = ? AND section_id = ?', 
                  (user_id, paper_id, section_id))
    else:
        c.execute('SELECT id FROM importance_ratings WHERE user_id = ? AND paper_id = ? AND content_hash = ?', 
                  (user_id, paper_id, content_hash))
                  
    row = c.fetchone()
    if row:
        c.execute('UPDATE importance_ratings SET importance = ?, created_at = CURRENT_TIMESTAMP WHERE id = ?', 
                  (importance, row['id']))
    else:
        rating_id = str(uuid.uuid4())
        c.execute('''
            INSERT INTO importance_ratings (id, user_id, paper_id, section_id, content_hash, importance)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (rating_id, user_id, paper_id, section_id, content_hash, importance))
        
    conn.commit()
    conn.close()
    return {"success": True}

def get_community_heatmap_service(paper_id: str) -> List[Dict[str, Any]]:
    conn = get_db_connection()
    c = conn.cursor()
    
    # Aggregate importance by section/hash
    c.execute('''
        SELECT 
            section_id,
            content_hash,
            AVG(CAST(importance AS FLOAT)) as average_importance,
            COUNT(*) as rater_count
        FROM importance_ratings
        WHERE paper_id = ?
        GROUP BY COALESCE(section_id, content_hash)
    ''', (paper_id,))
    
    results = [dict(row) for row in c.fetchall()]
    conn.close()
    return results
