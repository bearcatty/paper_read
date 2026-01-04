# AGENTS.md - Guide for AI Assistants

Welcome, fellow agent! This document provides the essential context and instructions for interacting with the **Paper Reader AI** codebase.

## Project Overview

**Paper Reader AI** is a local-first research tool designed to ingest, parse, and translate research papers (ArXiv or PDF) using local LLMs.

- **Stack**: FastAPI (Backend), React + Vite (Frontend), SQLite (Database).
- **AI Integration**: Connects to LM Studio for local LLM inference.

## Key Directories

- `/backend`: Core logic.
  - `main.py`: FastAPI routes and application entry point.
  - `arxiv_processor.py`: Logic for fetching and parsing ArXiv HTML/PDF.
  - `pdf_processor.py`: PDF parsing using `docling` or `PyMuPDF`.
  - `services/`: Business logic layers (translation, paper management).
- `/reader-app`: React frontend.
- `/scripts`: Setup and maintenance scripts.
- `/docs`: Detailed technical specifications.

## Common Tasks & Workflows

### 1. Running the Project

- **Backend**: Execute `./scripts/restart_server.sh` from the root.
- **Frontend**: Run `npm run dev` inside `/reader-app`.
- **Requirements**: Ensure LM Studio is running on `http://localhost:1234`.

### 2. Adding a New API Endpoint

- Add the route in `backend/main.py`.
- If it involves paper processing, implement the logic in `backend/services/paper_service.py`.
- Update `docs/SPEC.md` to reflect the new API.

### 3. Debugging

- Backend logs are written to `backend.log`.
- Use the scripts in `/scratchpad` or `/tests` to test individual components (e.g., `test_arxiv.py`).

## Conventions

- **Documentation**: Always update `docs/SPEC.md` and `docs/FEATURES.md` when adding or changing features.
- **Error Handling**: Use FastAPI `HTTPException` for API errors.
- **Aesthetics**: Frontend changes should maintain the "Premium" and "Responsive" design philosophy.

## Verification

Before submitting changes, verify:

1. Backend starts successfully with `./scripts/restart_server.sh`.
2. Frontend builds without errors.
3. ArXiv ingestion still works for a sample ID (e.g., `2508.21038`).
