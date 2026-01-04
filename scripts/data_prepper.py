import json
import os

def prepare_data():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    base_dir = os.path.join(os.path.dirname(script_dir), "analysis_output")
    knowledge_base_path = os.path.join(base_dir, "knowledge_base.json")
    chunks_dir = os.path.join(base_dir, "chunks")
    
    with open(knowledge_base_path, 'r') as f:
        kb = json.load(f)
        
    for section in kb['sections']:
        # Match chunk filename (e.g., "01_Abstract.txt")
        # Note: kb section names might have underscores or different naming
        chunk_file = f"{section['id']}_{section['name']}.txt"
        chunk_path = os.path.join(chunks_dir, chunk_file)
        
        # If not found directly, try to search for the file starting with the id
        if not os.path.exists(chunk_path):
            all_chunks = os.listdir(chunks_dir)
            matching_files = [f for f in all_chunks if f.startswith(section['id'])]
            if matching_files:
                chunk_path = os.path.join(chunks_dir, matching_files[0])
        
        if os.path.exists(chunk_path):
            with open(chunk_path, 'r') as f:
                section['content'] = f.read()
        else:
            section['content'] = "Content not found."

    output_path = os.path.join(base_dir, "reader_data.json")
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(kb, f, ensure_ascii=False, indent=2)
    
    print(f"Data prepared and saved to {output_path}")

if __name__ == "__main__":
    prepare_data()
