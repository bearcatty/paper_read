import requests
import json
import uuid

BASE_URL = "http://localhost:8000/api"

def test_annotations():
    # 1. Create a dummy paper/section if not exists (Assume at least one exists for now)
    # Using a known paper ID from the database or searching
    resp = requests.get(f"{BASE_URL}/papers")
    papers = resp.json()
    if not papers:
        print("No papers found in database. Please ingest a paper first.")
        return
    
    paper = papers[0]
    paper_id = paper['id']
    
    # Get sections
    resp = requests.get(f"{BASE_URL}/papers/{paper_id}")
    paper_data = resp.json()
    section_id = paper_data['sections'][0]['id']

    print(f"Testing with Paper: {paper_id}, Section: {section_id}")

    # 2. Create an annotation
    annot_data = {
        "paper_id": paper_id,
        "section_id": section_id,
        "text": "test selection text",
        "comment": "This is a test comment",
        "color": "#ffeb3b",
        "author": "admin"
    }
    
    resp = requests.post(f"{BASE_URL}/annotations", json=annot_data)
    print(f"Create API Response: {resp.json()}")
    assert resp.status_code == 200
    annot_id = resp.json()['id']

    # 3. List annotations
    resp = requests.get(f"{BASE_URL}/papers/{paper_id}/annotations")
    annots = resp.json()
    print(f"List API Response: {len(annots)} annotations found")
    assert any(a['id'] == annot_id for a in annots)

    # 4. Delete annotation
    resp = requests.delete(f"{BASE_URL}/annotations/{annot_id}")
    print(f"Delete API Response: {resp.json()}")
    assert resp.status_code == 200

    # 5. Verify deletion
    resp = requests.get(f"{BASE_URL}/papers/{paper_id}/annotations")
    annots = resp.json()
    assert not any(a['id'] == annot_id for a in annots)
    print("Verification successful!")

if __name__ == "__main__":
    try:
        test_annotations()
    except Exception as e:
        print(f"Test failed: {e}")
