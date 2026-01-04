import tiktoken
import re
from typing import List

class SmartChunker:
    def __init__(self, model_name: str = "gpt-3.5-turbo", max_tokens: int = 600):
        try:
            self.tokenizer = tiktoken.encoding_for_model(model_name)
        except KeyError:
            # Fallback to cl100k_base which is used by gpt-4 and gpt-3.5-turbo
            self.tokenizer = tiktoken.get_encoding("cl100k_base")
        self.max_tokens = max_tokens

    def count_tokens(self, text: str) -> int:
        return len(self.tokenizer.encode(text))

    def chunk_text(self, text: str) -> List[str]:
        if not text:
            return []
            
        # Level 0: Split by asset markers [[IMAGE:X]] or [[TABLE:X]]
        # We want to keep markers as standalone chunks to avoid translating them
        # and to allow full-width rendering in the UI.
        parts = re.split(r'(\[\[(?:IMAGE|TABLE):\d+\]\])', text)
        
        all_chunks = []
        for part in parts:
            if not part:
                continue
            
            # Check if this part is an asset marker
            if re.match(r'^\[\[(?:IMAGE|TABLE):\d+\]\]$', part.strip()):
                all_chunks.append(part.strip())
                continue
            
            # For non-asset parts, use normal chunking logic
            tokens = self.count_tokens(part)
            if tokens <= self.max_tokens:
                all_chunks.append(part)
                continue

            # Level 1: Split by double newlines (paragraphs)
            paragraphs = re.split(r'\n\s*\n', part)
            current_chunk = []
            current_length = 0
            
            for para in paragraphs:
                if not para.strip():
                    continue
                    
                para_tokens = self.count_tokens(para)
                
                if current_length + para_tokens + 2 > self.max_tokens:
                    if current_chunk:
                        all_chunks.append("\n\n".join(current_chunk))
                        current_chunk = []
                        current_length = 0
                    
                    if para_tokens > self.max_tokens:
                        sub_chunks = self._split_large_paragraph(para)
                        all_chunks.extend(sub_chunks)
                    else:
                        current_chunk.append(para)
                        current_length += para_tokens
                else:
                    current_chunk.append(para)
                    current_length += para_tokens + 2

            if current_chunk:
                all_chunks.append("\n\n".join(current_chunk))

        return all_chunks

    def _split_large_paragraph(self, text: str) -> List[str]:
        # Level 2: Split by sentence boundaries
        # Look for [.!?] followed by whitespace
        sentences = re.split(r'(?<=[.!?])\s+', text)
        chunks = []
        current_chunk = []
        current_length = 0

        for sentence in sentences:
            if not sentence.strip():
                continue
                
            sent_tokens = self.count_tokens(sentence)
            
            if current_length + sent_tokens + 1 > self.max_tokens:
                if current_chunk:
                    chunks.append(" ".join(current_chunk))
                    current_chunk = []
                    current_length = 0
                
                if sent_tokens > self.max_tokens:
                    # Level 3: Hard split by token limit
                    chunks.extend(self._hard_split(sentence))
                else:
                    current_chunk.append(sentence)
                    current_length += sent_tokens
            else:
                current_chunk.append(sentence)
                current_length += sent_tokens + 1

        if current_chunk:
            chunks.append(" ".join(current_chunk))
        
        return chunks

    def _hard_split(self, text: str) -> List[str]:
        tokens = self.tokenizer.encode(text)
        chunks = []
        for i in range(0, len(tokens), self.max_tokens):
            chunk_tokens = tokens[i:i + self.max_tokens]
            chunks.append(self.tokenizer.decode(chunk_tokens))
        return chunks
