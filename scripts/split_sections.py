import os

def split_text(input_file, output_dir):
    os.makedirs(output_dir, exist_ok=True)
    
    with open(input_file, 'r') as f:
        lines = f.readlines()

    sections = [
        ("Abstract", 1),
        ("Introduction", 57),
        ("Preliminaries", 213),
        ("Taxonomy", 464),
        ("Data_Level_Optimization", 583),
        ("Model_Level_Optimization", 879),
        ("System_Level_Optimization", 2600), # Estimated based on pattern
        ("Discussions", 4000), # Estimated
        ("Conclusions", 4500), # Estimated
        ("References", 4600)  # Estimated
    ]
    
    # Refine positions by searching for headers
    header_indices = []
    for section_name, start_est in sections:
        found = False
        # Search around the estimate
        for i in range(max(0, start_est - 100), min(len(lines), start_est + 500)):
            line_clean = lines[i].strip().upper()
            search_name = section_name.replace("_", " ").upper()
            # Handle the weird spacing "O PTIMIZATION"
            if "LEVEL" in search_name:
                parts = search_name.split("LEVEL ")
                search_name = parts[0] + "LEVEL O PTIMIZATION"
            
            if search_name in line_clean or section_name.upper() in line_clean:
                header_indices.append((section_name, i))
                found = True
                break
        if not found:
             header_indices.append((section_name, start_est - 1)) # Fallback

    for i in range(len(header_indices)):
        name, start = header_indices[i]
        end = header_indices[i+1][1] if i + 1 < len(header_indices) else len(lines)
        
        with open(os.path.join(output_dir, f"{i+1:02}_{name}.txt"), 'w') as f:
            f.writelines(lines[start:end])

if __name__ == "__main__":
    script_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(script_dir)
    input_path = os.path.join(project_root, "analysis_output", "raw_text.txt")
    output_path = os.path.join(project_root, "analysis_output", "chunks")
    split_text(input_path, output_path)
