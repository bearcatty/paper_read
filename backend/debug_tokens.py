try:
    from backend.chunker import SmartChunker
except ImportError:
    # Manual fallback if tiktoken is not available
    class SmartChunker:
        def __init__(self, max_tokens=600):
            self.max_tokens = max_tokens
        def count_tokens(self, text):
            # Rough estimate: words * 1.3
            return int(len(text.split()) * 1.3)
        def chunk_text(self, text):
            # Simple paragraph split for debug
            return text.split("\n\n")

import sqlite3

def test_paper_tokens(paper_id):
    # Absolute path to be safe
    db_path = "/Users/bytedance/work/github/paper_read/reader-app/library.db"
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Test both sect_0 and sect_1 as requested
    sections = [
        f"{paper_id}_sect_0",
        f"{paper_id}_sect_1"
    ]
    
    chunker = SmartChunker(max_tokens=600)
    
    for sect_id in sections:
        print(f"\n--- Testing Section: {sect_id} ---")
        cursor.execute("SELECT content FROM sections WHERE id = ?", (sect_id,))
        row = cursor.fetchone()
        if not row:
            print(f"Section {sect_id} not found.")
            continue
            
        content = row[0]
        chunks = chunker.chunk_text(content)
        
        print(f"Total Chunks: {len(chunks)}")
        for i, chunk in enumerate(chunks):
            tokens = chunker.count_tokens(chunk)
            print(f"  Chunk {i}: {tokens} tokens ({len(chunk)} chars)")
            if tokens > 650: # max_tokens is 600, allow some margin
                print(f"  [WARNING] Chunk {i} is too large!")

if __name__ == "__main__":
    paper_id = "evo_memory__benchmarking_llm_agent_test_time_learning_with_self_evolving_memory_2511.20857v1"
    test_paper_tokens(paper_id)
