import json
import uuid
from datetime import datetime
from typing import Dict, Any, List
from backend.database import (
    get_db_connection, 
    get_all_collections, 
    get_all_tags,
    get_tags_by_paper_id,
    get_annotations_by_paper_id,
    get_all_papers
)

def export_profile_bundle_service(user_id: str) -> Dict[str, Any]:
    conn = get_db_connection()
    c = conn.cursor()
    
    # 1. Fetch Collections
    c.execute('SELECT id, name FROM collections WHERE user_id = ?', (user_id,))
    collections = [dict(row) for row in c.fetchall()]
    
    # 2. Fetch all papers (to get metadata)
    papers = get_all_papers()
    
    # 3. Aggregated Data
    papers_metadata = []
    
    for paper in papers:
        paper_id = paper['id']
        
        # Get collections for this paper (scoped to this user)
        c.execute('''
            SELECT collection_id, created_at FROM collection_papers cp
            JOIN collections c ON cp.collection_id = c.id
            WHERE cp.paper_id = ? AND c.user_id = ?
        ''', (paper_id, user_id))
        paper_collections = [dict(row) for row in c.fetchall()]
        
        # Get tags for this paper (scoped to this user)
        c.execute('''
            SELECT tag_id, created_at FROM paper_tags
            WHERE paper_id = ? AND user_id = ?
        ''', (paper_id, user_id))
        paper_tags = [dict(row) for row in c.fetchall()]
        
        # Get annotations for this paper (scoped to this user)
        c.execute('SELECT * FROM annotations WHERE paper_id = ? AND user_id = ?', (paper_id, user_id))
        annotations = [dict(row) for row in c.fetchall()]
        
        # Get importance ratings for this paper (scoped to this user)
        c.execute('SELECT * FROM importance_ratings WHERE paper_id = ? AND user_id = ?', (paper_id, user_id))
        importance_ratings = [dict(row) for row in c.fetchall()]
        
        if paper_collections or paper_tags or annotations or importance_ratings:
            papers_metadata.append({
                "id": paper_id,
                "title": paper['title'],
                "collections": paper_collections,
                "tags": paper_tags,
                "annotations": annotations,
                "importance_ratings": importance_ratings
            })
            
    # 4. Fetch Global Tags (referenced by IDs above)
    all_tags = get_all_tags()
    
    bundle = {
        "version": "1.0",
        "export_date": datetime.now().isoformat(),
        "collections": collections,
        "tags": all_tags,
        "papers_metadata": papers_metadata
    }
    
    conn.close()
    return bundle

def import_profile_bundle_service(user_id: str, bundle: Dict[str, Any]):
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        # Map old IDs to new IDs to avoid global collisions (though names are unique for tags)
        col_id_map = {}
        tag_id_map = {}
        
        # 1. Import Collections
        for col in bundle.get('collections', []):
            new_id = str(uuid.uuid4())[:8]
            c.execute('INSERT INTO collections (id, name, user_id) VALUES (?, ?, ?)', 
                      (new_id, col['name'], user_id))
            col_id_map[col['id']] = new_id
            
        # 2. Import Tags (Tags are shared, but check existence)
        for tag in bundle.get('tags', []):
            c.execute('SELECT id FROM tags WHERE name = ?', (tag['name'],))
            row = c.fetchone()
            if row:
                tag_id_map[tag['id']] = row['id']
            else:
                new_id = str(uuid.uuid4())
                c.execute('INSERT INTO tags (id, name) VALUES (?, ?)', (new_id, tag['name']))
                tag_id_map[tag['id']] = new_id
                
        # 3. Import Paper Associations & Annotations
        for p_meta in bundle.get('papers_metadata', []):
            paper_id = p_meta['id']
            
            # Ensure paper exists (at least as a placeholder if not present)
            c.execute('SELECT id FROM papers WHERE id = ?', (paper_id,))
            if not c.fetchone():
                c.execute('INSERT INTO papers (id, title) VALUES (?, ?)', (paper_id, p_meta['title'] + " (External Reference)"))
                
            # Add to collections
            for col_entry in p_meta.get('collections', []):
                old_col_id = col_entry if isinstance(col_entry, str) else col_entry['collection_id']
                created_at = None if isinstance(col_entry, str) else col_entry.get('created_at')
                if old_col_id in col_id_map:
                    if created_at:
                        c.execute('INSERT OR IGNORE INTO collection_papers (collection_id, paper_id, created_at) VALUES (?, ?, ?)', 
                                  (col_id_map[old_col_id], paper_id, created_at))
                    else:
                        c.execute('INSERT OR IGNORE INTO collection_papers (collection_id, paper_id) VALUES (?, ?)', 
                                  (col_id_map[old_col_id], paper_id))
            
            # Add tags
            for tag_entry in p_meta.get('tags', []):
                old_tag_id = tag_entry if isinstance(tag_entry, str) else tag_entry['tag_id']
                created_at = None if isinstance(tag_entry, str) else tag_entry.get('created_at')
                if old_tag_id in tag_id_map:
                    if created_at:
                        c.execute('INSERT OR IGNORE INTO paper_tags (paper_id, tag_id, user_id, created_at) VALUES (?, ?, ?, ?)', 
                                  (paper_id, tag_id_map[old_tag_id], user_id, created_at))
                    else:
                        c.execute('INSERT OR IGNORE INTO paper_tags (paper_id, tag_id, user_id) VALUES (?, ?, ?)', 
                                  (paper_id, tag_id_map[old_tag_id], user_id))
                    
            # Add annotations
            for annot in p_meta.get('annotations', []):
                new_annot_id = str(uuid.uuid4())
                created_at = annot.get('created_at')
                if created_at:
                    c.execute('''
                        INSERT INTO annotations (id, paper_id, section_id, text, comment, color, author, user_id, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (new_annot_id, paper_id, annot['section_id'], annot['text'], 
                          annot['comment'], annot['color'], annot['author'], user_id, created_at))
                else:
                    c.execute('''
                        INSERT INTO annotations (id, paper_id, section_id, text, comment, color, author, user_id)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (new_annot_id, paper_id, annot['section_id'], annot['text'], 
                          annot['comment'], annot['color'], annot['author'], user_id))
                          
            # Add importance ratings
            for rating in p_meta.get('importance_ratings', []):
                # Upsert by user_id and section/hash to avoid duplicates on re-sync
                if rating.get('section_id'):
                    c.execute('SELECT id FROM importance_ratings WHERE user_id = ? AND section_id = ?', (user_id, rating['section_id']))
                else:
                    c.execute('SELECT id FROM importance_ratings WHERE user_id = ? AND content_hash = ?', (user_id, rating['content_hash']))
                
                existing = c.fetchone()
                if existing:
                    c.execute('UPDATE importance_ratings SET importance = ?, created_at = ? WHERE id = ?', 
                              (rating['importance'], rating['created_at'], existing['id']))
                else:
                    new_rating_id = str(uuid.uuid4())
                    c.execute('''
                        INSERT INTO importance_ratings (id, user_id, paper_id, section_id, content_hash, importance, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    ''', (new_rating_id, user_id, paper_id, rating.get('section_id'), rating.get('content_hash'), rating['importance'], rating['created_at']))
                      
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()
