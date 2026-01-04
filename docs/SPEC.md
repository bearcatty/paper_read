# SPEC.md - Technical Specification

This document provides a detailed technical overview of the **Paper Reader AI** architecture, data models, and API.

## Architecture

The project follows a decoupled client-server architecture:

1.  **Frontend (React + Vite)**: A responsive web interface for managing and reading papers. Communicates with the backend via REST and Server-Sent Events (SSE).
2.  **Backend (FastAPI)**: A Python-based server that handles heavy lifting:
    - **Ingestion**: Fetching papers from ArXiv (HTML/PDF) and local uploads.
    - **Parsing**: Extracting sections, images, and tables via `Docling` or `PyMuPDF`.
    - **Translation**: Managing streaming translation tasks using local LLMs.
    - **Importance Analysis**: Asynchronous evaluation of text chunks to identify key insights.
    - **Storage**: Persisting paper data, assets, and translations in SQLite.

## API Reference

### Paper Management

- `GET /api/papers`: List all ingested papers.
- `GET /api/papers/{paper_id}`: Get full details (sections, assets, chunks) for a paper.
- `POST /api/upload`: Upload a local PDF file.
- `DELETE /api/papers/{paper_id}`: Remove a paper and its associated data.

### Ingestion

- `GET /api/ingest/arxiv/stream?url={URL}`: Stream progress updates for an ArXiv ingestion task.

### Translation & AI

- `GET /api/translate/stream?sectionId={ID}&force={bool}`: Stream translations for a specific section.
- `POST /api/translate/pause?sectionId={ID}`: Pause an ongoing translation.
- `POST /api/translate/resume?sectionId={ID}`: Resume a paused translation.
- `POST /api/translate/abort?sectionId={ID}`: Stop an active translation task.
- `GET /api/translate/status/{sectionId}`: Check the current phase (running, paused, completed).
- `POST /api/chat`: Proxy chat requests to LM Studio (with RAG-lite context).

### Annotations

- `GET /api/papers/{paper_id}/annotations`: Fetch all user annotations for a specific paper.
- `POST /api/annotations`: Create or update an annotation (JSON payload).
- `DELETE /api/annotations/{annotation_id}`: Delete a specific annotation.

### Settings

- `GET /api/settings/{key}`: Get a specific configuration (e.g., `default_model`).
- `POST /api/settings`: Bulk update configuration settings.

## Data Models (SQLite)

The database `library.db` consists of the following key tables:

- **Papers**: Metadata (ID, title, ArXiv ID, date_added).
- **Sections**: Content blocks (ID, paper_id, section_name, raw_content, summary, display_order).
- **Assets**: Figures and tables (type, content path, section_id).
- **Translations**: Cached translations (content_hash, translation_text, importance).
- **Annotations**: User-created highlights and comments (paper_id, section_id, text, comment, color).
- **TranslationTasks**: Lifecycle state for streaming tasks.
- **Settings**: Persistent configuration (key, value).
- **ChunkImportance**: Global importance cache for English chunks.

## UI Design Logic

### Importance Coloring

The system uses a 3-level importance scale:

- **Level 3 (Gold)**: Extremely critical insights. Sidebar and reader view use gold borders/gradients.
- **Level 2 (Purple)**: Highly valuable information. Sidebar and reader view use purple accents.
- **Level 1 (Transparent)**: General content.

### Annotation Sidebar

- **Linked Navigation**: Highlights in the text are linked to cards in the right sidebar.
- **Color Syncing**: Sidebar card borders match the highlight color selected by the user.
- **Smooth Scroll**: Clicking a card scrolls the reader to the text; clicking text scrolls the sidebar to the card.

## External Dependencies

- **LM Studio**: Required for translation and chat. Default: `http://localhost:1234/v1`.
- **tiktoken**: Used for accurate token counting and chunking.
- **Docling**: Preferred library for structured PDF parsing.
