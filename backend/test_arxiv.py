import sys
import os
from arxiv_processor import ingest_arxiv_html

def test():
    arxiv_id = "2508.21038v1"
    try:
        paper_id, title, sections, refs = ingest_arxiv_html(arxiv_id)
        print(f"Success!")
        print(f"Title: {title}")
        print(f"Paper ID: {paper_id}")
        print(f"Sections: {len(sections)}")
        print(f"References: {len(refs)}")
        
        for i, s in enumerate(sections[:3]):
            print(f"Section {i+1}: {s['name']} - Assets: {len(s['assets'])}")
            
        if refs:
            print(f"First Ref: {refs[0]['ref_key']} - {refs[0]['content'][:50]}...")
            
    except Exception as e:
        print(f"Failed: {e}")

if __name__ == "__main__":
    # Ensure current dir is in path for relative imports if any
    sys.path.append(os.getcwd())
    test()
