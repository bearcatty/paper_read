import requests
import feedparser
from bs4 import BeautifulSoup
import re
import urllib.parse
import os
import hashlib
from typing import List, Dict, Any, Tuple
from backend.pdf_processor import sanitize_filename

def extract_arxiv_id(text: str) -> str:
    # Match 2503.xxxxx or 2503.xxxxxv1
    match = re.search(r'(\d{4}\.\d{4,5}(v\d+)?)', text)
    if match:
        return match.group(1)
    return None

def fetch_arxiv_html(arxiv_id: str) -> str:
    # Try official ArXiv HTML first
    url = f"https://arxiv.org/html/{arxiv_id}"
    try:
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            return response.text
    except Exception:
        pass

    # Fallback to ar5iv.org
    ar5iv_url = f"https://ar5iv.org/html/{arxiv_id}"
    try:
        response = requests.get(ar5iv_url, timeout=5)
        response.raise_for_status()
        return response.text
    except Exception as e:
        raise Exception(f"HTML not available on ArXiv or Ar5iv: {str(e)}")

def download_asset(base_url: str, img_src: str, paper_id: str) -> str:
    if img_src.startswith('data:'):
        return None # Skip inline images for now
        
    img_url = f"{base_url}/{img_src}"
    try:
        resp = requests.get(img_url)
        resp.raise_for_status()
        
        asset_dir = os.path.join("reader-app", "public", "assets", paper_id)
        os.makedirs(asset_dir, exist_ok=True)
        
        filename = img_src.split('/')[-1]
        filepath = os.path.join(asset_dir, filename)
        
        with open(filepath, 'wb') as f:
            f.write(resp.content)
            
        return f"assets/{paper_id}/{filename}"
    except Exception as e:
        print(f"Failed to download asset {img_url}: {e}")
        return None

async def parse_arxiv_html(html_content: str, arxiv_id: str):
    yield {"status": "Parsing HTML structure..."}
    soup = BeautifulSoup(html_content, 'html.parser')
    
    # Title
    title_tag = soup.find(['h1', 'h2'], class_='ltx_title')
    title = title_tag.text.strip() if title_tag else "Untitled ArXiv Paper"
    
    paper_id = sanitize_filename(title.lower().replace(" ", "_")) + f"_{arxiv_id}"
    base_url = f"https://arxiv.org/html/{arxiv_id}"
    if not base_url.endswith('/'): base_url += '/'
    
    sections = []
    references = []
    
    yield {"status": "Extracting Bibliography..."}
    # Extract Bibliography
    bib_section = soup.find('section', class_='ltx_bibliography')
    if bib_section:
        bib_items = bib_section.find_all('li', class_='ltx_bibitem')
        for item in bib_items:
            ref_id = item.get('id', '')
            tag = item.find('span', class_='ltx_tag')
            ref_key = tag.text.strip("[] ") if tag else ref_id.replace('bib.bib', '')
            content = " ".join([s.text.strip() for s in item.find_all('span', class_='ltx_bibblock')])
            references.append({"key": ref_key, "content": content})

    yield {"status": "Transforming Math to LaTeX..."}
    # --- Global Math Transformation ---
    # Find all math elements and replace them with LaTeX delimiters throughout the soup
    # This ensures math is preserved in paragraphs, tables, and figures.
    for math_elem in soup.find_all(['math', 'span'], class_=lambda x: x and 'ltx_Math' in x):
        in_table = any(p.name == 'table' for p in math_elem.parents)
        annotation = math_elem.find('annotation', attrs={'encoding': 'application/x-tex'})
        if annotation:
            is_display = 'ltx_displaymath' in math_elem.get('class', []) or math_elem.get('display') == 'block'
            latex = annotation.get_text().strip()
            # Clean up LaTeX: remove \@, handle common ltx artifacts
            latex = latex.replace(r'\@', '').replace(r'\ ', ' ')
            
            if in_table:
                # Markdown tables don't support multiline/block math well.
                # Use inline math with \displaystyle for "block-like" rendering.
                if is_display:
                    math_elem.replace_with(f" $\displaystyle {latex}$ ")
                else:
                    math_elem.replace_with(f" ${latex}$ ")
            else:
                if is_display:
                    math_elem.replace_with(f" \n\n$$\n{latex}\n$$\n\n ")
                else:
                    math_elem.replace_with(f" ${latex}$ ")
        else:
            alt = math_elem.get('alttext')
            if alt:
                math_elem.replace_with(f" ${alt}$ ")

    # --- Structural Extraction ---
    yield {"status": "Extracting Sections and Assets..."}
    content_container = soup.find('article') or soup.find('div', class_='ltx_page_main') or soup
    
    # We update the image sources in the soup so the source_html we return has local paths
    for img in soup.find_all('img'):
        src = img.get('src')
        if src and not src.startswith('data:') and not src.startswith('assets/'):
            # This is a bit redundant with the section loop but ensures the source_html is correct
            local_path = download_asset(base_url, src, paper_id)
            if local_path:
                img['src'] = local_path

    abstract = soup.find('div', class_='ltx_abstract')
    if abstract:
        sections.append({ "name": "Abstract", "content": abstract.get_text().strip(), "assets": [] })

    current_sec = None
    all_elems = content_container.find_all(['h2', 'h3', 'section', 'div', 'p', 'figure', 'table'])
    total_elems = len(all_elems)

    for i, elem in enumerate(all_elems):
        if i % 20 == 0:
            yield {"status": f"Processing content... ({i}/{total_elems})"}

        # Header logic
        if elem.name in ['h2', 'h3'] or (elem.name == 'section' and 'ltx_section' in elem.get('class', [])):
            title_tag = elem if elem.name in ['h2', 'h3'] else elem.find(['h2', 'h3', 'h4'], class_='ltx_title')
            if not title_tag: continue
            
            sec_name = title_tag.get_text().strip()
            if current_sec and current_sec['name'] == sec_name: continue
            if current_sec: sections.append(current_sec)
            
            current_sec = {"name": sec_name, "content": "", "assets": []}
            continue
            
        if not current_sec: continue
        
        # Guard against double processing of nested elements
        if any(p.name in ['figure', 'table'] for p in elem.parents if p != content_container):
             continue

        if elem.name == 'p':
            text = elem.get_text().strip()
            if text: current_sec['content'] += text + "\n\n"
        
        elif elem.name in ['figure', 'table'] or (elem.name == 'div' and any(c in elem.get('class', []) for c in ['ltx_figure', 'ltx_table'])):
            asset_idx = len(current_sec['assets'])
            if 'ltx_figure' in elem.get('class', []) or elem.name == 'figure':
                img_tag = elem.find('img')
                if img_tag:
                    src = img_tag.get('src')
                    # Note: src is already updated to local_path if successful above
                    if src and (src.startswith('assets/') or src.startswith('static/')):
                        current_sec['assets'].append({"type": "image", "content": src})
                        current_sec['content'] += f"\n\n[[IMAGE:{asset_idx}]]\n\n"
                    else:
                        yield {"status": f"Downloading asset for section: {src.split('/')[-1] if src else 'unknown'}..."}
                        local_path = download_asset(base_url, src, paper_id) if src else None
                        if local_path:
                            current_sec['assets'].append({"type": "image", "content": local_path})
                            current_sec['content'] += f"\n\n[[IMAGE:{asset_idx}]]\n\n"
                
                caption = elem.find(['figcaption', 'span'], class_='ltx_caption')
                if caption:
                    current_sec['content'] += f"Figure: {caption.get_text().strip()}\n\n"
            
            elif 'ltx_table' in elem.get('class', []) or elem.name == 'table':
                # Preserve table structure as GFM
                rows = []
                headers = []
                for tr in elem.find_all('tr'):
                    cells = [td.get_text().strip().replace("|", "\\|") for td in tr.find_all(['td', 'th'])]
                    if not cells: continue
                    
                    if not headers:
                        headers = cells
                        rows.append("| " + " | ".join(cells) + " |")
                        rows.append("| " + " | ".join(["---"] * len(cells)) + " |")
                    else:
                        if len(cells) < len(headers):
                            cells.extend([""] * (len(headers) - len(cells)))
                        rows.append("| " + " | ".join(cells[:len(headers)]) + " |")
                
                table_content = "\n".join(rows) if rows else elem.get_text().strip()
                current_sec['assets'].append({"type": "table", "content": table_content})
                current_sec['content'] += f"\n\n[[TABLE:{asset_idx}]]\n\n"

    if current_sec: sections.append(current_sec)

    # Cleanup
    for s in sections: s['content'] = s['content'].strip()

    if not sections:
        yield {"error": "Extraction failed: No sections found in HTML. This paper might not be available in HTML format or its structure is unsupported."}
        return

    if len(paper_id) > 150:
        paper_id = paper_id[:130] + "_" + hashlib.md5(paper_id.encode()).hexdigest()[:8]

    yield {
        "done": True,
        "paper_id": paper_id,
        "title": title,
        "sections": sections,
        "references": references,
        "source_html": str(soup) # Return the modified full HTML
    }

async def ingest_arxiv_html_stream(arxiv_id: str):
    yield {"status": f"Locating HTML version for {arxiv_id}..."}
    try:
        html = fetch_arxiv_html(arxiv_id)
    except Exception as e:
        yield {"error": f"Failed to fetch ArXiv HTML: {str(e)}"}
        return

    async for update in parse_arxiv_html(html, arxiv_id):
        yield update

def search_arxiv(query: str, max_results: int = 10) -> List[Dict[str, Any]]:
    """Search ArXiv by title/keyword and return a list of matches."""
    if not query.strip():
        return []
    
    # URL encode the query
    encoded_query = urllib.parse.quote(query)
    url = f"http://export.arxiv.org/api/query?search_query=all:{encoded_query}&max_results={max_results}&sortBy=relevance&sortOrder=descending"
    
    try:
        feed = feedparser.parse(url)
        results = []
        for entry in feed.entries:
            # Extract ID from the link (e.g., http://arxiv.org/abs/2501.19264v1)
            arxiv_id_full = entry.id.split('/abs/')[-1]
            arxiv_id = arxiv_id_full.split('v')[0] # Get base ID without version
            
            # Check for HTML availability (Fast HEAD request)
            # We check both arxiv.org and ar5iv.org
            has_html = False
            try:
                # ArXiv HTML is only available for newer papers
                h_resp = requests.head(f"https://arxiv.org/html/{arxiv_id}", timeout=2, allow_redirects=True)
                if h_resp.status_code == 200:
                    has_html = True
                else:
                    # Try ar5iv
                    h_resp_ar5 = requests.head(f"https://ar5iv.org/html/{arxiv_id}", timeout=2, allow_redirects=True)
                    if h_resp_ar5.status_code == 200:
                        has_html = True
            except Exception:
                pass

            results.append({
                "id": arxiv_id_full,
                "base_id": arxiv_id,
                "title": entry.title.replace('\n', ' ').strip(),
                "summary": entry.summary.replace('\n', ' ').strip(),
                "author": entry.author if 'author' in entry else "Unknown",
                "published": entry.published,
                "has_html": has_html, # New field
                "links": {
                    "abs": entry.id,
                    "pdf": next((link.href for link in entry.links if link.type == 'application/pdf'), None)
                }
            })
        return results
    except Exception as e:
        print(f"Error searching ArXiv: {e}")
        return []
