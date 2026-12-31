# RAGLab Frontend

This directory contains the React/Vite interface for the RAGLab study assistant. It connects to the FastAPI backend, displays grounded answers and source passages, runs retrieval benchmarks, explains student doubts, and creates step-by-step study roadmaps.

The project-level setup and indexing instructions are in the [root README](../README.md).

## Requirements

- Node.js 20 or newer
- npm
- The RAGLab FastAPI server running on `http://127.0.0.1:8000`

## Install

Run commands from this directory:

```bash
npm install
```

## Start

```bash
npm run dev
```

Open the URL printed by Vite, normally `http://localhost:5173`.

Stop the development server with `Ctrl+C`.

To use the UI, first start the backend from the repository root:

```bash
source .venv/bin/activate
uvicorn api:app --reload --host 127.0.0.1 --port 8000
```

## npm scripts

| Command | Purpose |
| --- | --- |
| `npm run dev` | Start the Vite development server |
| `npm run build` | Create a production build in `dist/` |
| `npm run preview` | Serve the production build locally |
| `npm run lint` | Run Oxlint |

## API configuration

The backend base URL is currently hard-coded in `src/App.jsx`:

```javascript
const API = "http://127.0.0.1:8000";
```

Change this value if FastAPI is hosted elsewhere. Restart Vite after changing frontend source files.

The UI calls:

- `GET /health`
- `POST /api/ask`
- `POST /api/fallback`
- `GET /api/bench`
- `POST /api/explain`
- `POST /api/roadmap`

## Features

### Chat

- Select `question`, `heading`, `fixed`, or `page` retrieval.
- Configure the number of retrieved chunks.
- Switch between concise and detailed answers.
- View source PDF names, pages, OCR methods, scores, and snippets.
- Use general knowledge fallback when information is absent from the notes.

### Benchmarks

The benchmark panel calls `/api/bench` and compares retrieval results against `eval_stage/questions.json`. It displays:

- Hit@1
- Hit@k
- Mean reciprocal rank (MRR)

### Doubt explanation

A selected answer can be explained:

- from the retrieved PDF excerpts, or
- from general AI knowledge.

### Study roadmap

Enter a topic to generate a 4-step JSON-backed study plan based on retrieved heading chunks.

## Source layout

```text
frontend/
├── src/
│   ├── App.jsx        # Application state and API calls
│   ├── App.css        # Main component styles
│   ├── index.css      # Global styles
│   ├── main.jsx       # React entry point
│   └── assets/        # Static UI assets
├── public/            # Public static files
├── index.html         # HTML entry point
├── package.json       # Dependencies and scripts
├── vite.config.js     # Vite + React plugin configuration
└── README.md          # This document
```

## Dependencies

Key packages:

- React 19
- Vite 8
- React Markdown
- `remark-math` and `rehype-katex` for LaTeX
- KaTeX styles

## Production build

```bash
npm run build
npm run preview
```

The build output is written to `frontend/dist/`. It is not currently configured to proxy API requests; continue to serve the FastAPI backend at the URL configured in `src/App.jsx`.

## Troubleshooting

### “Request failed” or API status is red

Confirm:

```bash
curl http://127.0.0.1:8000/health
```

The response should contain `"status":"ok"`. If it does not, start Uvicorn or check `.env`.

### Port already in use

Stop the existing Vite process with `Ctrl+C`, then run `npm run dev -- --port 5174` or choose another available port.

### LaTeX is not rendering

Confirm that the app imports `katex/dist/katex.min.css` and that Markdown includes valid `$...$` or `$$...$$` delimiters.
