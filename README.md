# Paper Reader AI

A powerful, local-first research paper assistant that combines hi-fidelity ArXiv rendering, deep AI analysis, and professional-grade translation tools.

## Key Features

- **🚀 Native ArXiv HTML Rendering**: Toggle between standard AI-readable view and professional-grade typesetting directly from ArXiv's official HTML source.
- **✨ Deep AI Summary**: Advanced analysis specifically tailored for Research Articles (worth reproducing?) and Survey Papers (field roadmaps, open problems).
- **🔥 Community Heatmap**: Shared importance markers that highlight essential content based on cross-user consensus.
- **📜 Activity Feed**: Unified stream of recent library changes, annotations, and system updates with real-time feedback and undo functionality.
- **🌍 Professional Translation**: Multi-threaded, controllable streaming translation (Pause/Resume/Abort) with terminology preservation.
- **🎨 Interactive Annotations**: Multi-color highlighting and comment system with a dedicated management sidebar.
- **👤 User Profiles & Portability**: Support for multiple local user profiles with full export/import capabilities for easy migration.

## Project Structure

- `backend/`: FastAPI Python server handling parsing, database, and AI logic.
- `reader-app/`: Modern React + Vite frontend for a premium reading experience.
- `scripts/`: System maintenance and deployment utilities.

## Getting Started

### Prerequisites

- Python 3.9+
- Node.js & npm
- [LM Studio](https://lmstudio.ai/) (running a model like `gpt-oss-20b` on port 1234)

### 1. Backend Setup

```bash
# Install dependencies
pip install -r requirements.txt

# Start the server (One-Click)
./scripts/restart_server.sh
```

The server runs on `http://localhost:8000`. API docs available at `http://localhost:8000/docs`.

### 2. Frontend Setup

```bash
cd reader-app
npm install
npm run dev
```

The app runs on `http://localhost:5173`.

## Feature Guide

- **Switching Layouts**: Use the **📜 Native Layout** button in the reader header to enjoy original ArXiv typesetting with full interactivity.
- **Deep Summary**: Click the **✨ Deep Summary** button to generate a comprehensive structural analysis of any paper.
- **Importance Rating**: Hover over any section and rate its importance (L/M/H). Your ratings contribute to the global heatmap.
- **Activity Stream**: Check the "Recent Activity" sidebar on the homepage for a chronological log of your library interactions.

## Troubleshooting

- **400 Bad Request (LM Studio)**: If deep summary fails, ensure your local model supports structured JSON output and that the `force` parameter is used if you need a refresh.
- **Render Issues**: If the native layout has broken images, the app will automatically attempt asset localization during the next ingestion.
- **Server Reset**: Run `./scripts/restart_server.sh` if the backend becomes unresponsive or if port 8000 is occupied.
