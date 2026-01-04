import sqlite3
import hashlib
import os
from typing import List, Optional, Dict, Any

# Point to the existing library.db in the reader-app directory to preserve data
# Assuming we are running from the project root or backend directory
# Project structure:
# root/
#   backend/
#   reader-app/library.db
DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "reader-app", "library.db"))

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.execute('PRAGMA foreign_keys = ON')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    c = conn.cursor()
    
    # Paper Table
    c.execute('''
    CREATE TABLE IF NOT EXISTS papers (
        id TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        author TEXT,
        date_added DATETIME DEFAULT CURRENT_TIMESTAMP,
        last_read DATETIME,
        source_html TEXT
    )
    ''')
    
    # Simple migrations
    try:
        c.execute('ALTER TABLE papers ADD COLUMN last_read DATETIME')
    except sqlite3.OperationalError:
        pass # Column already exists

    try:
        c.execute('ALTER TABLE papers ADD COLUMN source_html TEXT')
    except sqlite3.OperationalError:
        pass # Column already exists

    # --- PHASE 2: User Profiles ---
    
    # Users Table
    c.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        avatar_url TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # User-Paper Activity Table (Per-user reading history)
    c.execute('''
    CREATE TABLE IF NOT EXISTS user_paper_activity (
        user_id TEXT NOT NULL,
        paper_id TEXT NOT NULL,
        last_read DATETIME,
        is_pinned INTEGER DEFAULT 0,
        PRIMARY KEY (user_id, paper_id),
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
        FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE
    )
    ''')

    # Sections Table
    c.execute('''
    CREATE TABLE IF NOT EXISTS sections (
        id TEXT PRIMARY KEY,
        paper_id TEXT NOT NULL,
        section_name TEXT NOT NULL,
        content TEXT NOT NULL,
        summary TEXT,
        display_order INTEGER NOT NULL,
        FOREIGN KEY (paper_id) REFERENCES papers(id)
    )
    ''')

    # Translations Table
    c.execute('''
    CREATE TABLE IF NOT EXISTS translations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        section_id TEXT NOT NULL,
        content_hash TEXT NOT NULL,
        translation_text TEXT NOT NULL,
        importance INTEGER DEFAULT 1, -- 1: General, 2: Valuable, 3: Extremely Valuable
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (section_id) REFERENCES sections(id)
    )
    ''')
    
    # Chunk Importance Table (for untranslated content)
    c.execute('''
    CREATE TABLE IF NOT EXISTS chunk_importance (
        content_hash TEXT PRIMARY KEY,
        importance INTEGER DEFAULT 1,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # Assets Table
    c.execute('''
    CREATE TABLE IF NOT EXISTS assets (
        id TEXT PRIMARY KEY,
        section_id TEXT NOT NULL,
        type TEXT NOT NULL, -- 'image' or 'table'
        content TEXT, -- markdown for tables, path for images
        display_order INTEGER NOT NULL,
        FOREIGN KEY (section_id) REFERENCES sections(id)
    )
    ''')

    # Translation Tasks Table
    c.execute('''
    CREATE TABLE IF NOT EXISTS translation_tasks (
        section_id TEXT PRIMARY KEY,
        status TEXT NOT NULL, -- 'running', 'paused', 'aborted', 'completed', 'failed'
        current_chunk INTEGER DEFAULT 0,
        total_chunks INTEGER,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (section_id) REFERENCES sections(id)
    )
    ''')

    # Settings Table
    c.execute('''
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # Collections Table
    c.execute('''
    CREATE TABLE IF NOT EXISTS collections (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # Collection Papers Mapping Table
    c.execute('''
    CREATE TABLE IF NOT EXISTS collection_papers (
        collection_id TEXT NOT NULL,
        paper_id TEXT NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (collection_id, paper_id),
        FOREIGN KEY (collection_id) REFERENCES collections(id) ON DELETE CASCADE,
        FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE
    )
    ''')

    # Subscriptions Table
    c.execute('''
    CREATE TABLE IF NOT EXISTS subscriptions (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        name TEXT NOT NULL,
        url TEXT NOT NULL,
        last_synced DATETIME,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    ''')

    # --- Migrations for Phase 2 ---
    
    # Add user_id to collections
    try:
        c.execute('ALTER TABLE collections ADD COLUMN user_id TEXT')
    except sqlite3.OperationalError:
        pass
        
    # Add user_id to annotations
    try:
        c.execute('ALTER TABLE annotations ADD COLUMN user_id TEXT')
    except sqlite3.OperationalError:
        pass

    # Add created_at to collection_papers
    try:
        c.execute('ALTER TABLE collection_papers ADD COLUMN created_at DATETIME DEFAULT CURRENT_TIMESTAMP')
    except sqlite3.OperationalError:
        pass

    # Bibliography References Table
    c.execute('''
    CREATE TABLE IF NOT EXISTS bib_references (
        id TEXT PRIMARY KEY,
        paper_id TEXT NOT NULL,
        ref_key TEXT NOT NULL,
        content TEXT NOT NULL,
        FOREIGN KEY (paper_id) REFERENCES papers(id)
    )
    ''')

    # Annotations Table
    c.execute('''
    CREATE TABLE IF NOT EXISTS annotations (
        id TEXT PRIMARY KEY,
        paper_id TEXT NOT NULL,
        section_id TEXT NOT NULL,
        text TEXT NOT NULL,
        comment TEXT,
        color TEXT NOT NULL,
        author TEXT NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (paper_id) REFERENCES papers(id),
        FOREIGN KEY (section_id) REFERENCES sections(id)
    )
    ''')

    # Tags Table
    c.execute('''
    CREATE TABLE IF NOT EXISTS tags (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL UNIQUE,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # Paper Tags Mapping Table
    c.execute('''
    CREATE TABLE IF NOT EXISTS paper_tags (
        paper_id TEXT NOT NULL,
        tag_id TEXT NOT NULL,
        user_id TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (paper_id, tag_id, user_id),
        FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE,
        FOREIGN KEY (tag_id) REFERENCES tags(id) ON DELETE CASCADE,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    ''')

    # Add user_id to existing paper_tags if they only have (paper_id, tag_id)
    try:
        c.execute('ALTER TABLE paper_tags ADD COLUMN user_id TEXT')
    except sqlite3.OperationalError:
        pass

    # Add created_at to paper_tags
    try:
        c.execute('ALTER TABLE paper_tags ADD COLUMN created_at DATETIME DEFAULT CURRENT_TIMESTAMP')
    except sqlite3.OperationalError:
        pass

    # Indexes
    c.execute('CREATE INDEX IF NOT EXISTS idx_translations_hash ON translations(content_hash)')
    c.execute('CREATE INDEX IF NOT EXISTS idx_assets_section ON assets(section_id)')
    c.execute('CREATE INDEX IF NOT EXISTS idx_bib_paper ON bib_references(paper_id)')
    c.execute('CREATE INDEX IF NOT EXISTS idx_activity_user ON user_paper_activity(user_id)')
    c.execute('CREATE INDEX IF NOT EXISTS idx_col_user ON collections(user_id)')
    
    # Paper Summaries Table
    c.execute('''
    CREATE TABLE IF NOT EXISTS paper_summaries (
        paper_id TEXT PRIMARY KEY,
        summary_json TEXT NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE
    )
    ''')
    
    conn.commit()

    # --- Phase 3: Community Importance ---
    c.execute('''
    CREATE TABLE IF NOT EXISTS importance_ratings (
        id TEXT PRIMARY KEY,
        paper_id TEXT NOT NULL,
        section_id TEXT,
        content_hash TEXT,
        user_id TEXT NOT NULL,
        importance INTEGER NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    ''')

    # Migration: Populate importance_ratings from legacy tables
    # 1. From translations
    c.execute('''
        INSERT INTO importance_ratings (id, paper_id, section_id, content_hash, user_id, importance, created_at)
        SELECT 
            'legacy_tr_' || id, 
            (SELECT paper_id FROM sections WHERE id = section_id),
            section_id, 
            content_hash, 
            COALESCE((SELECT id FROM users LIMIT 1), 'default-user'), 
            importance, 
            created_at
        FROM translations
        WHERE NOT EXISTS (SELECT 1 FROM importance_ratings WHERE id = 'legacy_tr_' || translations.id)
    ''')
    
    # 2. From chunk_importance
    c.execute('''
        INSERT INTO importance_ratings (id, paper_id, section_id, content_hash, user_id, importance, created_at)
        SELECT 
            'legacy_ch_' || content_hash, 
            'unknown', 
            null, 
            content_hash, 
            COALESCE((SELECT id FROM users LIMIT 1), 'default-user'), 
            importance, 
            created_at
        FROM chunk_importance
        WHERE NOT EXISTS (SELECT 1 FROM importance_ratings WHERE id = 'legacy_ch_' || content_hash)
    ''')
    conn.commit()

    # --- Data Migration: Ensure at least one user exists ---
    c.execute('SELECT COUNT(*) FROM users')
    if c.fetchone()[0] == 0:
        default_user_id = 'default-user'
        c.execute('INSERT INTO users (id, name) VALUES (?, ?)', (default_user_id, 'Default User'))
        
        # Migrate existing data to default user
        c.execute('UPDATE collections SET user_id = ? WHERE user_id IS NULL', (default_user_id,))
        c.execute('UPDATE annotations SET user_id = ? WHERE user_id IS NULL', (default_user_id,))
        c.execute('UPDATE paper_tags SET user_id = ? WHERE user_id IS NULL', (default_user_id,))

        # Initialize activity from legacy column
        c.execute('''
            INSERT OR IGNORE INTO user_paper_activity (user_id, paper_id, last_read) 
            SELECT ?, id, last_read FROM papers WHERE last_read IS NOT NULL
        ''', (default_user_id,))
        
        conn.commit()
    
    # Default Settings
    c.execute('INSERT OR IGNORE INTO settings (key, value) VALUES ("default_model", "gpt-oss-20b")')
    
    conn.commit()
    conn.close()
    print(f"Database initialized at {DB_PATH}")

def get_hash(text: str) -> str:
    return hashlib.md5(text.encode('utf-8')).hexdigest()

# --- Paper Operations ---

def get_all_papers() -> List[Dict[str, Any]]:
    conn = get_db_connection()
    papers = conn.execute('SELECT * FROM papers ORDER BY date_added DESC').fetchall()
    conn.close()
    return [dict(p) for p in papers]

def get_paper_by_id(paper_id: str) -> Optional[Dict[str, Any]]:
    conn = get_db_connection()
    paper = conn.execute('SELECT * FROM papers WHERE id = ?', (paper_id,)).fetchone()
    conn.close()
    return dict(paper) if paper else None

def check_paper_exists_by_arxiv_id(arxiv_id: str) -> Optional[str]:
    conn = get_db_connection()
    # Paper IDs are formatted as title_arxiv_id or similar, ending with _arxivId
    paper = conn.execute('SELECT id FROM papers WHERE id LIKE ?', (f'%_{arxiv_id}',)).fetchone()
    conn.close()
    return paper['id'] if paper else None

def get_sections_by_paper_id(paper_id: str) -> List[Dict[str, Any]]:
    conn = get_db_connection()
    sections = conn.execute('SELECT * FROM sections WHERE paper_id = ? ORDER BY display_order ASC', (paper_id,)).fetchall()
    conn.close()
    return [dict(s) for s in sections]

def get_assets_by_section_id(section_id: str) -> List[Dict[str, Any]]:
    conn = get_db_connection()
    assets = conn.execute('SELECT * FROM assets WHERE section_id = ? ORDER BY display_order ASC', (section_id,)).fetchall()
    conn.close()
    return [dict(a) for a in assets]

# --- Translation Operations ---

def get_translation(content_hash: str) -> Optional[Dict[str, Any]]:
    conn = get_db_connection()
    # Get the latest translation for this hash
    translation = conn.execute('SELECT translation_text, importance FROM translations WHERE content_hash = ? ORDER BY created_at DESC', (content_hash,)).fetchone()
    conn.close()
    return dict(translation) if translation else None

# --- Translation Task Operations ---

def get_translation_task(section_id: str) -> Optional[Dict[str, Any]]:
    conn = get_db_connection()
    task = conn.execute('SELECT * FROM translation_tasks WHERE section_id = ?', (section_id,)).fetchone()
    conn.close()
    return dict(task) if task else None

def create_or_update_translation_task(section_id: str, status: str, current_chunk: int = 0, total_chunks: int = None):
    conn = get_db_connection()
    if total_chunks is not None:
        conn.execute(
            'INSERT OR REPLACE INTO translation_tasks (section_id, status, current_chunk, total_chunks, updated_at) VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)',
            (section_id, status, current_chunk, total_chunks)
        )
    else:
        conn.execute(
            'UPDATE translation_tasks SET status = ?, current_chunk = ?, updated_at = CURRENT_TIMESTAMP WHERE section_id = ?',
            (status, current_chunk, section_id)
        )
    conn.commit()
    conn.close()

def update_translation_task_status(section_id: str, status: str):
    conn = get_db_connection()
    conn.execute(
        'UPDATE translation_tasks SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE section_id = ?',
        (status, section_id)
    )
    conn.commit()
    conn.close()

def save_translation(section_id: str, content_hash: str, translation_text: str, importance: int = 1, user_id: str = 'default-user'):
    conn = get_db_connection()
    # Check if a translation with this hash and text already exists to avoid redundant rows
    existing = conn.execute('SELECT id FROM translations WHERE content_hash = ? AND translation_text = ?', (content_hash, translation_text)).fetchone()
    if not existing:
        conn.execute(
            'INSERT INTO translations (section_id, content_hash, translation_text, importance) VALUES (?, ?, ?, ?)',
            (section_id, content_hash, translation_text, importance)
        )
    # Also sync to generic chunk_importance for the English side
    # Only overwrite if the new importance is higher than the existing one, or if it's the first time
    curr_imp = get_chunk_importance(content_hash)
    if importance > curr_imp:
        conn.execute(
            'INSERT OR REPLACE INTO chunk_importance (content_hash, importance) VALUES (?, ?)',
            (content_hash, importance)
        )
    elif curr_imp == 1: # If it was just default, accept whatever we got
        conn.execute(
            'INSERT OR REPLACE INTO chunk_importance (content_hash, importance) VALUES (?, ?)',
            (content_hash, importance)
        )
    
    # Sync with importance_ratings
    # Get paper_id
    paper_row = conn.execute('SELECT paper_id FROM sections WHERE id = ?', (section_id,)).fetchone()
    paper_id = paper_row['paper_id'] if paper_row else 'unknown'
    
    # Upsert into importance_ratings
    existing_rating = conn.execute('SELECT id FROM importance_ratings WHERE user_id = ? AND section_id = ?', (user_id, section_id)).fetchone()
    if existing_rating:
        conn.execute('UPDATE importance_ratings SET importance = ?, created_at = CURRENT_TIMESTAMP WHERE id = ?', (importance, existing_rating['id']))
    else:
        import uuid
        conn.execute(
            'INSERT INTO importance_ratings (id, user_id, paper_id, section_id, content_hash, importance) VALUES (?, ?, ?, ?, ?, ?)',
            (str(uuid.uuid4()), user_id, paper_id, section_id, content_hash, importance)
        )
        
    conn.commit()
    conn.close()

def get_chunk_importance(content_hash: str) -> int:
    try:
        conn = get_db_connection()
        row = conn.execute('SELECT importance FROM chunk_importance WHERE content_hash = ?', (content_hash,)).fetchone()
        conn.close()
        return row['importance'] if row else 1
    except Exception as e:
        print(f"Error fetching chunk importance: {e}")
        return 1

def save_chunk_importance(content_hash: str, importance: int, user_id: str = 'default-user'):
    conn = get_db_connection()
    conn.execute(
        'INSERT OR REPLACE INTO chunk_importance (content_hash, importance) VALUES (?, ?)',
        (content_hash, importance)
    )
    
    # Sync with importance_ratings
    existing_rating = conn.execute('SELECT id FROM importance_ratings WHERE user_id = ? AND content_hash = ?', (user_id, content_hash)).fetchone()
    if existing_rating:
        conn.execute('UPDATE importance_ratings SET importance = ?, created_at = CURRENT_TIMESTAMP WHERE id = ?', (importance, existing_rating['id']))
    else:
        import uuid
        conn.execute(
            'INSERT INTO importance_ratings (id, user_id, paper_id, section_id, content_hash, importance) VALUES (?, ?, ?, ?, ?, ?)',
            (str(uuid.uuid4()), user_id, 'unknown', None, content_hash, importance)
        )
        
    conn.commit()
    conn.close()

def get_references_by_paper_id(paper_id: str) -> List[Dict[str, Any]]:
    conn = get_db_connection()
    refs = conn.execute('SELECT * FROM bib_references WHERE paper_id = ?', (paper_id,)).fetchall()
    conn.close()
    return [dict(r) for r in refs]

# --- Annotation Operations ---

def get_annotations_by_paper_id(paper_id: str) -> List[Dict[str, Any]]:
    conn = get_db_connection()
    annotations = conn.execute('SELECT * FROM annotations WHERE paper_id = ? ORDER BY created_at ASC', (paper_id,)).fetchall()
    conn.close()
    return [dict(a) for a in annotations]

def save_annotation(annot: Dict[str, Any]):
    conn = get_db_connection()
    if not annot.get('id'):
        annot['id'] = hashlib.md5(f"{annot['paper_id']}{annot['section_id']}{annot['text']}{os.urandom(4)}".encode()).hexdigest()
    
    conn.execute(
        'INSERT OR REPLACE INTO annotations (id, paper_id, section_id, text, comment, color, author) VALUES (?, ?, ?, ?, ?, ?, ?)',
        (annot['id'], annot['paper_id'], annot['section_id'], annot['text'], annot.get('comment'), annot['color'], annot['author'])
    )
    conn.commit()
    conn.close()
    return annot['id']

def delete_annotation(annotation_id: str) -> bool:
    conn = get_db_connection()
    result = conn.execute('DELETE FROM annotations WHERE id = ?', (annotation_id,))
    conn.commit()
    conn.close()
    return result.rowcount > 0

# --- Settings Operations ---

def get_setting(key: str, default: str = None) -> Optional[str]:
    conn = get_db_connection()
    row = conn.execute('SELECT value FROM settings WHERE key = ?', (key,)).fetchone()
    conn.close()
    return row['value'] if row else default

def set_setting(key: str, value: str):
    conn = get_db_connection()
    conn.execute(
        'INSERT OR REPLACE INTO settings (key, value, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP)',
        (key, value)
    )
    conn.commit()
    conn.close()

# --- Ingestion / Write Operations ---

def upsert_paper(paper_data: Dict[str, Any]):
    conn = get_db_connection()
    try:
        # Insert Paper
        conn.execute(
            'INSERT OR REPLACE INTO papers (id, title, source_html) VALUES (?, ?, ?)',
            (paper_data['id'], paper_data['title'], paper_data.get('source_html'))
        )
        
        # Insert Sections and Assets
        for i, section in enumerate(paper_data.get('sections', [])):
            full_section_id = f"{paper_data['id']}_{section.get('id', f'sect_{i}')}"
            
            conn.execute(
                'INSERT OR REPLACE INTO sections (id, paper_id, section_name, content, summary, display_order) VALUES (?, ?, ?, ?, ?, ?)',
                (full_section_id, paper_data['id'], section['name'], section['content'], section.get('summary', ''), i)
            )
            
            if 'assets' in section:
                for j, asset in enumerate(section['assets']):
                    asset_id = f"{full_section_id}_asset_{j}"
                    conn.execute(
                        'INSERT OR REPLACE INTO assets (id, section_id, type, content, display_order) VALUES (?, ?, ?, ?, ?)',
                        (asset_id, full_section_id, asset['type'], asset['content'], j)
                    )
        
        # Insert Bibliography References
        if 'references' in paper_data:
            for ref in paper_data['references']:
                ref_id = f"{paper_data['id']}_ref_{ref['key']}"
                conn.execute(
                    'INSERT OR REPLACE INTO bib_references (id, paper_id, ref_key, content) VALUES (?, ?, ?, ?)',
                    (ref_id, paper_data['id'], ref['key'], ref['content'])
                )

        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def update_last_read(paper_id: str, user_id: str):
    conn = get_db_connection()
    conn.execute('''
        INSERT INTO user_paper_activity (user_id, paper_id, last_read)
        VALUES (?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(user_id, paper_id) DO UPDATE SET last_read = CURRENT_TIMESTAMP
    ''', (user_id, paper_id))
    conn.commit()
    conn.close()

def get_recent_papers(user_id: str, limit: int = 4) -> List[Dict[str, Any]]:
    conn = get_db_connection()
    rows = conn.execute('''
        SELECT p.*, a.last_read 
        FROM papers p
        JOIN user_paper_activity a ON p.id = a.paper_id
        WHERE a.user_id = ?
        ORDER BY a.last_read DESC 
        LIMIT ?
    ''', (user_id, limit)).fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_newest_papers(limit: int = 10) -> List[Dict[str, Any]]:
    conn = get_db_connection()
    rows = conn.execute('''
        SELECT * FROM papers 
        ORDER BY date_added DESC 
        LIMIT ?
    ''', (limit,)).fetchall()
    conn.close()
    return [dict(row) for row in rows]

def delete_paper(paper_id: str) -> bool:
    conn = get_db_connection()
    try:
        # Delete related data first to satisfy foreign key constraints (if manual)
        # 1. Bibliography References
        conn.execute('DELETE FROM bib_references WHERE paper_id = ?', (paper_id,))
        
        # 2. Annotations
        conn.execute('DELETE FROM annotations WHERE paper_id = ?', (paper_id,))
        
        # 3. Sections and their children
        sections = conn.execute('SELECT id FROM sections WHERE paper_id = ?', (paper_id,)).fetchall()
        section_ids = [s['id'] for s in sections]
        
        if section_ids:
            placeholders = ','.join('?' for _ in section_ids)
            # Delete Translations connected to sections
            conn.execute(f'DELETE FROM translations WHERE section_id IN ({placeholders})', tuple(section_ids))
            # Delete Assets
            conn.execute(f'DELETE FROM assets WHERE section_id IN ({placeholders})', tuple(section_ids))
            # Delete Tasks
            conn.execute(f'DELETE FROM translation_tasks WHERE section_id IN ({placeholders})', tuple(section_ids))
        
        # 4. Delete Sections
        conn.execute('DELETE FROM sections WHERE paper_id = ?', (paper_id,))
        
        # 5. Delete Paper (Cascade handles collection_papers, paper_tags, importance_ratings if enabled)
        result = conn.execute('DELETE FROM papers WHERE id = ?', (paper_id,))
        conn.commit()
        return result.rowcount > 0
    except Exception as e:
        print(f"Error deleting paper {paper_id}: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()

if __name__ == "__main__":
    init_db()

# --- Collections Operations ---

def get_all_collections(user_id: str) -> List[Dict[str, Any]]:
    conn = get_db_connection()
    rows = conn.execute('''
        SELECT c.*, COUNT(DISTINCT p.id) as paper_count 
        FROM collections c
        LEFT JOIN collection_papers cp ON c.id = cp.collection_id
        LEFT JOIN papers p ON cp.paper_id = p.id
        WHERE c.user_id = ? 
        GROUP BY c.id
        ORDER BY c.created_at DESC
    ''', (user_id,)).fetchall()
    conn.close()
    return [dict(row) for row in rows]

def create_collection(collection_id: str, name: str, user_id: str):
    conn = get_db_connection()
    conn.execute('INSERT INTO collections (id, name, user_id) VALUES (?, ?, ?)', (collection_id, name, user_id))
    conn.commit()
    conn.close()

def delete_collection(collection_id: str):
    conn = get_db_connection()
    conn.execute('DELETE FROM collections WHERE id = ?', (collection_id,))
    # Cascade should handle collection_papers, but being explicit is safer if needed
    conn.execute('DELETE FROM collection_papers WHERE collection_id = ?', (collection_id,))
    conn.commit()
    conn.close()

def add_paper_to_collection(collection_id: str, paper_id: str):
    conn = get_db_connection()
    conn.execute('INSERT OR IGNORE INTO collection_papers (collection_id, paper_id) VALUES (?, ?)', (collection_id, paper_id))
    conn.commit()
    conn.close()

def remove_paper_from_collection(collection_id: str, paper_id: str):
    conn = get_db_connection()
    conn.execute('DELETE FROM collection_papers WHERE collection_id = ? AND paper_id = ?', (collection_id, paper_id))
    conn.commit()
    conn.close()

def get_papers_by_collection(collection_id: str) -> List[Dict[str, Any]]:
    conn = get_db_connection()
    rows = conn.execute('''
        SELECT p.* FROM papers p
        JOIN collection_papers cp ON p.id = cp.paper_id
        WHERE cp.collection_id = ?
        ORDER BY p.date_added DESC
    ''', (collection_id,)).fetchall()
    conn.close()
    return [dict(row) for row in rows]

# --- Tags Operations ---

def get_all_tags() -> List[Dict[str, Any]]:
    conn = get_db_connection()
    rows = conn.execute('''
        SELECT t.*, COUNT(DISTINCT p.id) as paper_count 
        FROM tags t
        LEFT JOIN paper_tags pt ON t.id = pt.tag_id
        LEFT JOIN papers p ON pt.paper_id = p.id
        GROUP BY t.id
        ORDER BY t.name ASC
    ''').fetchall()
    conn.close()
    return [dict(row) for row in rows]

def create_tag(tag_id: str, name: str):
    conn = get_db_connection()
    conn.execute('INSERT OR IGNORE INTO tags (id, name) VALUES (?, ?)', (tag_id, name))
    conn.commit()
    conn.close()

def delete_tag(tag_id: str):
    conn = get_db_connection()
    conn.execute('DELETE FROM tags WHERE id = ?', (tag_id,))
    conn.commit()
    conn.close()

def add_tag_to_paper(paper_id: str, tag_id: str, user_id: str):
    conn = get_db_connection()
    conn.execute('INSERT OR IGNORE INTO paper_tags (paper_id, tag_id, user_id) VALUES (?, ?, ?)', (paper_id, tag_id, user_id))
    conn.commit()
    conn.close()

def remove_tag_from_paper(paper_id: str, tag_id: str):
    conn = get_db_connection()
    conn.execute('DELETE FROM paper_tags WHERE paper_id = ? AND tag_id = ?', (paper_id, tag_id))
    conn.commit()
    conn.close()

def get_tags_by_paper_id(paper_id: str, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    conn = get_db_connection()
    query = '''
        SELECT t.* FROM tags t
        JOIN paper_tags pt ON t.id = pt.tag_id
        WHERE pt.paper_id = ?
    '''
    params = [paper_id]
    if user_id:
        query += ' AND pt.user_id = ?'
        params.append(user_id)
        
    query += ' ORDER BY t.name ASC'
    rows = conn.execute(query, tuple(params)).fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_papers_by_tag(tag_id: str) -> List[Dict[str, Any]]:
    conn = get_db_connection()
    rows = conn.execute('''
        SELECT DISTINCT p.* FROM papers p
        JOIN paper_tags pt ON p.id = pt.paper_id
        WHERE pt.tag_id = ?
        ORDER BY p.date_added DESC
    ''', (tag_id,)).fetchall()
    conn.close()
    return [dict(row) for row in rows]

# --- Summary Operations ---

def get_paper_summary(paper_id: str) -> Optional[Dict[str, Any]]:
    conn = get_db_connection()
    row = conn.execute('SELECT summary_json FROM paper_summaries WHERE paper_id = ?', (paper_id,)).fetchone()
    conn.close()
    if row:
        import json
        return json.loads(row['summary_json'])
    return None

def save_paper_summary(paper_id: str, summary_json: str):
    conn = get_db_connection()
    conn.execute('INSERT OR REPLACE INTO paper_summaries (paper_id, summary_json, created_at) VALUES (?, ?, CURRENT_TIMESTAMP)', (paper_id, summary_json))
    conn.commit()
    conn.close()
