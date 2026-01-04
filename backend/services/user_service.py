import uuid
from typing import List, Optional, Dict, Any
from backend.database import get_db_connection

def list_users_service() -> List[Dict[str, Any]]:
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('SELECT * FROM users ORDER BY created_at ASC')
    return [dict(row) for row in c.fetchall()]

def create_user_service(name: str) -> Dict[str, Any]:
    user_id = str(uuid.uuid4())
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('INSERT INTO users (id, name) VALUES (?, ?)', (user_id, name))
    conn.commit()
    return {"id": user_id, "name": name}

def get_recent_papers_for_user(user_id: str, limit: int = 4) -> List[Dict[str, Any]]:
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''
        SELECT p.*, a.last_read 
        FROM papers p
        JOIN user_paper_activity a ON p.id = a.paper_id
        WHERE a.user_id = ?
        ORDER BY a.last_read DESC
        LIMIT ?
    ''', (user_id, limit))
    return [dict(row) for row in c.fetchall()]

def update_user_activity(user_id: str, paper_id: str):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''
        INSERT INTO user_paper_activity (user_id, paper_id, last_read)
        VALUES (?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(user_id, paper_id) DO UPDATE SET last_read = CURRENT_TIMESTAMP
    ''', (user_id, paper_id))
    conn.commit()
