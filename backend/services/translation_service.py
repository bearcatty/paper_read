import httpx
import json
import asyncio
import re
from typing import AsyncGenerator
from backend.database import (
    get_translation, save_translation, get_hash, 
    get_translation_task, create_or_update_translation_task,
    get_setting
)

LM_STUDIO_URL = "http://localhost:1234/v1"

class StreamingError(Exception):
    """Raised when the LLM stream ends prematurely without [DONE]."""
    pass

async def translate_chunk(client, text, model="gpt-oss-20b") -> AsyncGenerator[str, None]:
    """Low-level stream from LLM with Completion Guard and Safety Overrides"""
    import random
    import string
    nonce = ''.join(random.choices(string.ascii_letters + string.digits, k=8))
    
    # Precise Token Count for Debugging
    from backend.chunker import SmartChunker
    temp_chunker = SmartChunker()
    token_count = temp_chunker.count_tokens(text)
    
    print(f"--- LLM REQUEST START ---")
    print(f"Content ID: {nonce}, Chunk Size: {len(text)} chars, Tokens: {token_count}")
    
    payload = {
        "model": model,
        "messages": [
            { "role": 'system', "content": 'You are a professional research paper translator. Translate the text accurately to Chinese. Preserve placeholders like [[IMAGE:X]] and [[TABLE:X]]. Output format: [[VAL:X]] 翻译内容. Do not add any commentary or repetition.' },
            { "role": 'user', "content": f"Text to translate (ID {nonce}):\n{text}" }
        ],
        "temperature": 0.5,
        "stream": True,
        "max_tokens": 1200, # Reduced slightly to give more room for input
        "frequency_penalty": 1.1,
        "seed": random.randint(1, 10000), 
        "user": f"request_{get_hash(text)[:8]}"
    }
    
    done_received = False
    generated_len = 0
    async with client.stream("POST", f"{LM_STUDIO_URL}/chat/completions", json=payload, timeout=60.0) as resp:
        resp.raise_for_status()
        async for line in resp.aiter_lines():
            if line.startswith("data: "):
                data_str = line[6:].strip()
                if data_str == "[DONE]":
                    done_received = True
                    break
                try:
                    data = json.loads(data_str)
                    if 'error' in data:
                        print(f"!!! LLM SERVER ERROR: {data['error']}")
                        break
                    
                    choices = data.get('choices', [])
                    if not choices:
                        continue
                        
                    delta = choices[0].get('delta', {})
                    token = delta.get('content', '')
                    
                    if token:
                        generated_len += len(token)
                        # Safety Break: If generated is 3x larger than input and > 1000 chars, it's likely looping
                        if generated_len > max(len(text) * 3, 1500) and generated_len > 800:
                            print(f"!!! SAFETY BREAK: Runaway output detected ({generated_len} chars vs {len(text)} input)")
                            break
                        yield token
                except (json.JSONDecodeError, KeyError, IndexError) as e:
                    print(f"!!! Error parsing stream chunk: {e}. Data: {data_str[:100]}")
                    continue
    
    print(f"--- LLM REQUEST END (Done: {done_received}) ---")
    if not done_received:
        raise StreamingError("LLM stream closed prematurely or aborted by safety break")

async def stream_translate_service(section_id: str, text: str, smart_chunker, user_id: str, force: bool = False):
    # Fetch configured model
    configured_model = get_setting('default_model', 'gpt-oss-20b')
    
    chunks = smart_chunker.chunk_text(text)
    max_retries = 3
    for i, chunk in enumerate(chunks):
        # Check task status before starting a chunk
        task = get_translation_task(section_id)
        if task:
            if task['status'] == 'aborted':
                print(f"Translation aborted for section {section_id}")
                return
            while task['status'] == 'paused':
                await asyncio.sleep(1)
                task = get_translation_task(section_id)
                if task and task['status'] == 'aborted':
                    return
        
        # Update progress in DB
        create_or_update_translation_task(section_id, "running", i, len(chunks))

        # Check if chunk is strictly an asset marker
        is_asset = bool(re.match(r'^\[\[(?:IMAGE|TABLE):\d+\]\]$', chunk.strip()))
        
        if is_asset:
            yield json.dumps({
                "index": i,
                "translation": chunk.strip(),
                "done": i == len(chunks) - 1
            })
            continue

        c_hash = get_hash(chunk)
        cached = None if force else get_translation(c_hash)
        
        if cached:
            yield json.dumps({
                "index": i, "translation": cached['translation_text'], "importance": cached.get('importance', 1), "done": i == len(chunks) - 1
            })
            continue

        # Stream with Retry & Absolute Connection Isolation
        for attempt in range(max_retries):
            # Check for abortion mid-retry
            task = get_translation_task(section_id)
            if task and task['status'] == 'aborted':
                return

            from ..database import get_chunk_importance
            curr_importance = get_chunk_importance(c_hash)
            
            accumulated = ""
            importance = curr_importance
            val_marker_captured = False
            
            if attempt > 0:
                print(f"Retrying translation for chunk {i} (Attempt {attempt+1})")
            
            # ABSOLUTE ISOLATION: New Client + Unique Request ID per Attempt
            async with httpx.AsyncClient() as client:
                try:
                    last_yield_len = 0
                    async for token in translate_chunk(client, chunk, model=configured_model):
                        # Check for abortion mid-stream
                        # Doing this every token might be overkill, but let's do it every few tokens or rely on the outer loop
                        # For now, let's at least check if we should pause/abort
                        
                        accumulated += token
                        
                        # Capture [[VAL:X]] with fallback (More permissive regex)
                        if not val_marker_captured:
                            # Match [[VAL:...]] with any content
                            match = re.search(r'\[\[VAL:(.*?)\]\]', accumulated)
                            if match:
                                val_content = match.group(1)
                                # Try to parse integer, default to 1 if it's a hash/string
                                importance = 1
                                if val_content.isdigit():
                                     importance = int(val_content)
                                
                                val_marker_captured = True
                                clean_so_far = accumulated.replace(match.group(0), "").strip()
                                yield json.dumps({ "index": i, "text": clean_so_far, "importance": importance, "done": False })
                                last_yield_len = len(clean_so_far)
                                print(f"Chunk {i}: Marker caught! (Val: {val_content})")
                                continue
                            elif len(accumulated) > 400: # Slightly larger buffer for certainty
                                val_marker_captured = True
                                yield json.dumps({ "index": i, "text": accumulated, "importance": 1, "done": False })
                                last_yield_len = len(accumulated)
                                print(f"Chunk {i}: Fallback triggered.")
                                continue
                            else:
                                # Show raw progress even before marker is fully identified
                                # Permissive partial match
                                display_text = re.sub(r'\[\[VAL:.*?\]\]?', '', accumulated).strip()
                                if len(display_text) - last_yield_len > 10: # Yield often
                                    yield json.dumps({ "index": i, "text": display_text, "done": False })
                                    last_yield_len = len(display_text)
                                continue
                        
                        # Once marker is captured, yield regularly
                        clean_text = re.sub(r'\[\[VAL:.*?\]\]', '', accumulated).strip()
                        if len(clean_text) - last_yield_len > 30: # 30 chars for smooth throughput
                            yield json.dumps({ "index": i, "text": clean_text, "done": False })
                            last_yield_len = len(clean_text)
                    
                    # Final yield for this chunk
                    final_clean = re.sub(r'\[\[VAL:.*?\]\]', '', accumulated).strip()
                    yield json.dumps({ "index": i, "text": final_clean, "done": i == len(chunks) - 1 })
                    
                    if final_clean: # Only save if we actually got a translation
                        save_translation(section_id, c_hash, final_clean, importance, user_id=user_id)
                    else:
                        print(f"!!! Warning: Translation for chunk {i} was empty after marker removal. Not saving.")
                    break 
                    
                except (Exception, StreamingError) as e:
                    print(f"Translation Failure (Chunk {i}, Attempt {attempt+1}): {e}")
                    if attempt == max_retries - 1:
                        yield json.dumps({"index": i, "text": f"\n[Translation Failed: {str(e)}]. Please verify your LLM server context settings (recommend 4096+ tokens).", "done": i == len(chunks) - 1})
                    else:
                        await asyncio.sleep(2) 

    yield json.dumps({ "done": True })
