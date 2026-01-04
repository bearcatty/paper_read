# FEATURES.md - Feature Guide

**Paper Reader AI** is packed with features designed to make research more efficient. This guide explains how they work and how to use them.

## 1. Multi-Source Ingestion

### ArXiv Ingest

Paste an ArXiv URL or ID. The system attempts to fetch the **ArXiv HTML** version (if available) for superior structure and image extraction. If HTML is missing, it automatically falls back to **PDF parsing**.

### Local PDF Upload

Drag and drop your own PDF files. The backend uses advanced parsing heuristics to identify sections and extract figures.

## 2. AI Importance Analysis

The system automatically scans papers and categorizes content using a 3-level importance scale:

- **Level 3 (Gold Border/Gradient)**: Foundational logic, key results, or groundbreaking insights.
- **Level 2 (Purple Border/Gradient)**: Support evidence, important methodology, or significant claims.
- **Level 1 (Transparent)**: Contextual information or general discussion.

These indicators appear in both the **Sidebar Navigation** and the **Reader View**, allowing you to jump straight to the most critical parts of a paper.

## 3. Real-Time Streaming Translation

Translating a 30-page paper shouldn't keep you waiting.

- **Incremental**: Translation starts immediately and streams to the UI line-by-line.
- **Controls**: Use the **Pause**, **Resume**, or **Abort** buttons to manage long-running tasks.
- **Re-translation**: Already have a translation? Use the "Re-translate" button to refresh it with the latest model or settings.
- **Smart Chunking**: Text is split into semantically meaningful chunks (approx. 600 tokens) to ensure high-quality output.

## 4. Interactive Annotation Sidebar

Keep track of your thoughts with the integrated sidebar:

- **Highlight to Annotate**: Select any text in the reader to bring up the annotation toolbar.
- **Bi-directional Navigation**:
  - Click an annotation card in the sidebar to scroll to its highlight in the text.
  - Click a highlight in the text to focus its corresponding card in the sidebar.
- **Color Coding**: Choose colors for your highlights; the sidebar cards will sync their borders to match.

## 5. Context-Aware AI Chat

Need clarification on a formula or a specific experiment?

- The chat bubble in the bottom right allows you to talk to the AI.
- The system automatically provides the relevant paper context to the LLM (RAG-lite), ensuring accurate answers based on the current paper.

## 6. Focus Mode

Eliminate distractions. Focus mode hides sidebars and headers, expanding the reading area for a distraction-free experience.

## 7. Image & Asset Management

- Figures and tables are extracted and displayed inline.
- **Full Resolution**: Click any image to view it in an enlarged interactive modal.
- **Table Support**: LaTeX-based tables are rendered cleanly using KaTeX.

---

### Configuration Tips

- **Model Choice**: Use a model like `gpt-oss-20b` or `qwen2.5-7b-instruct` in LM Studio for best results.
- **Port 1234**: Ensure LM Studio's server is enabled on port 1234.
