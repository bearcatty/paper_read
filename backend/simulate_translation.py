import sys
import os
import json
import re
import hashlib
import random
import string

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

try:
    from backend.chunker import SmartChunker
except ImportError:
    print("Could not import SmartChunker. Exiting.")
    sys.exit(1)

import sqlite3

def get_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()

def simulate_translation(paper_id, section_index):
    db_path = "/Users/bytedance/work/github/paper_read/reader-app/library.db"
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    section_id = f"{paper_id}_sect_{section_index}"
    cursor.execute("SELECT content FROM sections WHERE id = ?", (section_id,))
    row = cursor.fetchone()
    if not row:
        print(f"Section {section_id} not found.")
        return
        
    text = row[0]
    chunker = SmartChunker(max_tokens=600)
    chunks = chunker.chunk_text(text)
    
    print(f"\n=== SIMULATING SECTION: {section_id} ===")
    print(f"Total Chunks: {len(chunks)}")
    
    for i, chunk in enumerate(chunks):
        # Skip asset markers like the service does
        if bool(re.match(r'^\[\[(?:IMAGE|TABLE):\d+\]\]$', chunk.strip())):
            print(f"Chunk {i}: Skipping asset marker")
            continue
            
        nonce = "DEBUG_NONCE"
        token_count = chunker.count_tokens(chunk)
        
        # Exact payload from translation_service.py
        system_content = 'You are a professional research paper translator. Translate the text accurately to Chinese. Preserve placeholders like [[IMAGE:X]] and [[TABLE:X]]. Output format: [[VAL:X]] 翻译内容. Do not add any commentary or repetition.'
        user_content = f"Text to translate (ID {nonce}):\n{chunk}"
        
        payload = {
            "model": "gpt-oss-20b",
            "messages": [
                { "role": 'system', "content": system_content},
                { "role": 'user', "content": user_content}
            ],
            "temperature": 0.5,
            "stream": True,
            "max_tokens": 1500,
            "frequency_penalty": 1.1,
            "seed": 42,
            "user": f"request_{get_hash(chunk)[:8]}"
        }
        
        # Calculate total potential tokens
        system_tokens = chunker.count_tokens(system_content)
        user_tokens = chunker.count_tokens(user_content)
        total_in = system_tokens + user_tokens
        
        print(f"\nChunk {i}:")
        print(f"  Input Tokens: {total_in} (Chunk: {token_count}, System: {system_tokens}, User Overhead: {user_tokens - token_count})")
        print(f"  Max Potential (In + Max Out): {total_in + 1500}")
        if total_in + 1500 > 4096:
            print(f"  [CRITICAL] Possible context overflow for 4096 limit!")
        
        # Safety check: is chunk truly unique?
        print(f"  Content Hash: {get_hash(chunk)[:8]}")
        print(f"  Snippet: {chunk[:80]}...")

if __name__ == "__main__":
    paper_id = "evo_memory__benchmarking_llm_agent_test_time_learning_with_self_evolving_memory_2511.20857v1"
    simulate_translation(paper_id, 0) # Abstract
    simulate_translation(paper_id, 1) # Introduction
