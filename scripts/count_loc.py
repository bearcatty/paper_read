import os
from collections import defaultdict

# Extensions to track
TRACK_EXTENSIONS = {'.py', '.js', '.jsx', '.css', '.html', '.sh', '.md'}
# Directories to ignore
IGNORE_DIRS = {'.git', '.venv', 'node_modules', '__pycache__', 'dist', 'build', 'papers'}

def count_lines_in_file(file_path):
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            return sum(1 for _ in f)
    except Exception:
        return 0

def analyze_codebase(root_dir):
    loc_by_ext = defaultdict(int)
    loc_by_dir = defaultdict(int)
    
    for root, dirs, files in os.walk(root_dir):
        # Filter out ignored directories
        dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
        
        for file in files:
            ext = os.path.splitext(file)[1].lower()
            if ext in TRACK_EXTENSIONS:
                file_path = os.path.join(root, file)
                lines = count_lines_in_file(file_path)
                
                loc_by_ext[ext] += lines
                # Get the relative top-level directory
                rel_path = os.path.relpath(root, root_dir)
                top_dir = rel_path.split(os.sep)[0] if rel_path != '.' else 'root'
                loc_by_dir[top_dir] += lines
                
    return loc_by_ext, loc_by_dir

def print_bar_chart(title, data):
    print(f"\n=== {title} ===")
    if not data:
        print("No data available.")
        return
        
    max_val = max(data.values())
    max_label_len = max(len(str(label)) for label in data.keys())
    chart_width = 40
    
    # Sort by value descending
    sorted_items = sorted(data.items(), key=lambda x: x[1], reverse=True)
    
    for label, value in sorted_items:
        bar_len = int((value / max_val) * chart_width) if max_val > 0 else 0
        bar = "█" * bar_len
        print(f"{str(label).ljust(max_label_len)} | {bar} {value}")

if __name__ == "__main__":
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    print(f"Analyzing codebase at: {project_root}")
    
    by_ext, by_dir = analyze_codebase(project_root)
    
    print_bar_chart("Lines of Code by Extension", by_ext)
    print_bar_chart("Lines of Code by Directory", by_dir)
    
    total_loc = sum(by_ext.values())
    print(f"\nTotal Lines of Code: {total_loc}")
