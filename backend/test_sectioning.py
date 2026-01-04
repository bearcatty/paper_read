import fitz
import re
from collections import Counter

def test():
    doc = fitz.open("test_paper_2.pdf")
    font_sizes = []
    for page in doc:
        blocks = page.get_text("dict")["blocks"]
        for b in blocks:
            if b["type"] == 0:
                for line in b["lines"]:
                    for span in line["spans"]:
                        text = span["text"].strip()
                        if text:
                            if len(text) > 2:
                                font_sizes.append(round(span["size"], 1))
    
    if not font_sizes:
        print("No font sizes found")
        return

    counter = Counter(font_sizes)
    common_sizes = [s for s, c in counter.most_common(20)]
    body_font_size = common_sizes[0]
    for size in common_sizes:
        if 8.5 <= size <= 11.5:
            body_font_size = size
            break
            
    print(f"Detected Body Font Size: {body_font_size}")

    common_headers = ["ABSTRACT", "INTRODUCTION", "PRELIMINARIES", "METHODOLOGY", "EXPERIMENTS", "RESULTS", "DISCUSSION", "CONCLUSION", "REFERENCES", "BIBLIOGRAPHY", "RELATED WORK", "BACKGROUND", "APPENDIX"]

    for page_num, page in enumerate(doc):
        blocks = page.get_text("dict")["blocks"]
        for b in blocks:
            if b["type"] == 0:
                for line in b["lines"]:
                    spans = [s for s in line["spans"] if s["text"].strip()]
                    if not spans: continue
                    avg_size = sum(s["size"] for s in spans) / len(spans)
                    is_bold = any(s["flags"] & 16 for s in spans)
                    line_text = "".join([s["text"] for s in spans]).strip()
                    
                    is_header = False
                    reason = ""
                    
                    if any(line_text.upper() == h for h in common_headers):
                        is_header = "H-COMMON"
                    elif avg_size >= body_font_size * 1.3 and len(line_text) < 150:
                        is_header = "H-LARGE"
                    elif avg_size >= body_font_size * 1.1 and is_bold and len(line_text) < 120:
                        is_header = "H-BOLD-SIZE"
                    elif re.match(r'^\d+(\.\d+)*\s+[A-Z]', line_text) and len(line_text) < 100:
                        if is_bold or avg_size > body_font_size:
                            is_header = "H-NUM"

                    if is_header:
                         reason = is_header
                         if line_text.endswith(('.', '!', '?', ';', ':', ')')) and len(line_text) > 40:
                             is_header = False
                             reason += " (FILTERED-PUNC)"
                         elif any(c in line_text for c in ['=', '+', '*', '/', '^', '_', '{', '}', '[', ']']) and len(line_text) < 20:
                             is_header = False
                             reason += " (FILTERED-MATH)"
                         
                         if is_header:
                            print(f"[{reason}] P{page_num+1} Size:{avg_size:.1f} Bold:{is_bold} Text: {line_text}")

if __name__ == "__main__":
    test()
