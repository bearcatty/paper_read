from typing import List, Dict, Any
from backend.database import get_db_connection

def get_activity_feed_service(user_id: str, limit: int = 50) -> List[Dict[str, Any]]:
    conn = get_db_connection()
    c = conn.cursor()
    
    # Unified query to pull distinct activity types
    # Types: 'annotation', 'tag_assignment', 'collection_addition'
    
    query = '''
        SELECT 
            'annotation' as activity_type,
            'annot_' || a.id as event_id,
            a.paper_id,
            p.title as paper_title,
            a.text as content_summary,
            a.comment as user_comment,
            null as entity_name,
            null as entity_id,
            a.created_at,
            a.user_id
        FROM annotations a
        JOIN papers p ON a.paper_id = p.id
        WHERE a.user_id = ? OR a.user_id IN (SELECT user_id FROM subscriptions WHERE user_id = ?)

        UNION ALL

        SELECT 
            'tag_assignment' as activity_type,
            'tag_' || pt.paper_id || '_' || pt.tag_id as event_id,
            pt.paper_id,
            p.title as paper_title,
            null as content_summary,
            null as user_comment,
            t.name as entity_name,
            t.id as entity_id,
            pt.created_at,
            pt.user_id
        FROM paper_tags pt
        JOIN papers p ON pt.paper_id = p.id
        JOIN tags t ON pt.tag_id = t.id
        WHERE pt.user_id = ? OR pt.user_id IN (SELECT user_id FROM subscriptions WHERE user_id = ?)

        UNION ALL

        SELECT 
            'collection_addition' as activity_type,
            'coll_' || cp.paper_id || '_' || cp.collection_id as event_id,
            cp.paper_id,
            p.title as paper_title,
            null as content_summary,
            null as user_comment,
            col.name as entity_name,
            col.id as entity_id,
            cp.created_at,
            col.user_id as user_id -- Attribute to collection owner
        FROM collection_papers cp
        JOIN papers p ON cp.paper_id = p.id
        JOIN collections col ON cp.collection_id = col.id
        WHERE col.user_id = ? OR col.user_id IN (SELECT user_id FROM subscriptions WHERE user_id = ?)

        ORDER BY created_at DESC
        LIMIT ?
    '''
    
    # We need to pass user_id multiple times for the UNIONs
    params = (user_id, user_id, user_id, user_id, user_id, user_id, limit)
    c.execute(query, params)
    
    results = [dict(row) for row in c.fetchall()]
    conn.close()
    
    return results
