# RAGLab

RAGLab is a local document-retrieval and study-assistant system for IITM BS course PDFs. It extracts PDF text, compares OCR methods, chunks the extracted text with several strategies, indexes it in a local ChromaDB database, retrieves relevant passages, and sends the retrieved context to Gemini for grounded answers.

The repository includes:

- a FastAPI backend
- a React/Vite study interface
- local OCR and PDF text extraction tools
- four chunking/retrieval strategies
- sentence-transformer embeddings
- retrieval benchmarks and OCR quality metrics
- sample PDFs, extracted Markdown, ground truth, evaluation questions, and notebooks

## System overview

```text
PDF
  |
  +-- PyMuPDF text layer extraction
  +-- Tesseract OCR
  +-- Gemini Vision OCR
  |
  v
OCR Markdown (HTML page markers)
  |
  v
Chunking: page / fixed / heading / question
  |
  v
BAAI/bge-small-en-v1.5 embeddings
  |
  v
Persistent ChromaDB collections
  |
  v
Semantic retrieval + Gemini answer generation
  |
  v
React frontend / FastAPI / Python CLI
```

## Prerequisites

### Required

- macOS, Linux, or Windows
- Python 3.11 or newer
- Node.js 20 or newer
- npm
- A Google Gemini API key

### OCR-specific

- PyMuPDF text extraction works through `pymupdf` and requires no external OCR executable.
- Tesseract extraction requires a system Tesseract installation and a language package.

  ```bash
  # macOS
  brew install tesseract

  # Debian/Ubuntu
  sudo apt-get update
  sudo apt-get install tesseract-ocr

  # Verify
  tesseract --version
  ```

## Installation

Run all commands from the repository root.

### 1. Create the Python environment

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

On Windows PowerShell:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 2. Configure Gemini

Copy the example environment file:

```bash
cp .env.example .env
```

Set your key in `.env`:

```dotenv
GEMINI_API_KEY=your_api_key_here
GEMINI_MODEL=gemini-2.5-flash
```

`GEMINI_API_KEY` is required for Gemini Vision and answer-generation endpoints. It is not needed for PyMuPDF/Tesseract OCR or for vector-only search, but it is needed to start and use the complete UI.

The OCR pipeline defaults to `gemini-2.5-flash`, while the API chat defaults to `gemini-3.5-flash-lite` if `GEMINI_MODEL` is not set. Set `GEMINI_MODEL` explicitly if you want a single model for all operations.

Keep `.env` private. It is excluded by `.gitignore`.

### 3. Install the frontend

```bash
cd frontend
npm install
cd ..
```

## Repository structure

```text
raglab-v2/
├── api.py                         # FastAPI application and HTTP endpoints
├── chat_stage/
│   ├── __init__.py
│   └── ask.py                     # CLI Q&A and general fallback logic
├── chunk_stage/
│   ├── batch_index.py             # Batch-index Markdown files
│   ├── chunkers.py                # page/fixed/heading/question chunking
│   ├── index.py                   # Chunk/index CLI
│   ├── search.py                  # Vector search CLI
│   └── store.py                   # ChromaDB and embedding wrapper
├── ocr_stage/
│   ├── batch_pymupdf.py           # Batch typed-PDF text extraction
│   ├── extractors.py              # text-layer, Tesseract, and Gemini extractors
│   ├── pipeline.py                # Page-level OCR CLI
│   └── render.py                  # PDF rendering and tall-page splitting
├── eval_stage/
│   ├── bench.py                   # Retrieval benchmark CLI
│   └── questions.json             # Query, expected PDF, and expected page set
├── eval.py                        # OCR CER/WER evaluation
├── frontend/
│   ├── src/App.jsx                # Chat, benchmark, explain, and roadmap UI
│   ├── src/App.css                # Application styles
│   ├── package.json               # npm scripts and dependencies
│   └── vite.config.js             # Vite configuration
├── data/
│   ├── chroma/                    # Persistent local vector database
│   ├── pdfs/                      # Small working PDF directory
│   └── subjects/mlf/              # Organized subject PDFs
├── output/                        # OCR Markdown and OCR metadata cache
├── truth/                         # Human/clean reference Markdown for OCR evaluation
├── requirements.txt               # Python dependencies
├── .env.example                   # Environment variable template
└── README.md                      # Project documentation
```

Other repository files include Kaggle and notebook experiments, ZIP archives of source material, and `chandra_output.zip`. They are not required for the standard local workflow.

## Start the application

Start the backend and frontend in separate terminals.

### Terminal 1: FastAPI

```bash
source .venv/bin/activate
uvicorn api:app --reload --host 127.0.0.1 --port 8000
```

Useful URLs:

- API health: <http://127.0.0.1:8000/health>
- Swagger UI: <http://127.0.0.1:8000/docs>
- ReDoc: <http://127.0.0.1:8000/redoc>

Stop the backend with `Ctrl+C`.

### Terminal 2: React frontend

```bash
cd frontend
npm run dev
```

Open the URL printed by Vite, normally <http://localhost:5173>.

Stop the frontend with `Ctrl+C`.

### Run a production frontend build

```bash
cd frontend
npm run build
npm run preview
```

`npm run build` creates `frontend/dist/`. `npm run preview` serves that build locally. The frontend expects the API at `http://127.0.0.1:8000`; update `API` in `frontend/src/App.jsx` if the backend runs on another host or port.

## End-to-end indexing workflow

The system is already initialized if `data/chroma/` contains collections and the UI can answer questions. To rebuild or add data, follow these stages.

### Stage 1: Extract PDF text

#### Fast batch extraction for typed PDFs

This is the simplest and fastest option. It reads embedded PDF text and writes one Markdown file per PDF under `output/mlf/`.

```bash
python -m ocr_stage.batch_pymupdf \
  --input-dir data/subjects/mlf \
  --output-dir output/mlf
```

Existing non-empty output files are skipped. Delete a specific output file only when it should be regenerated.

#### Selected-page OCR pipeline

Use the text layer, Tesseract, or Gemini Vision for selected pages:

```bash
python -m ocr_stage.pipeline \
  --pdf "data/pdfs/Mlf week1 26t3.pdf" \
  --pages "1-3" \
  --methods "textlayer,tesseract,vision" \
  --output-dir output
```

Page numbers are 1-based and support comma-separated pages and ranges, for example `1,4,7-10`.

CLI options:

| Option | Default | Purpose |
| --- | --- | --- |
| `--pdf` | required | Input PDF path |
| `--pages` | required | 1-based pages or ranges |
| `--methods` | all methods | `textlayer,tesseract,vision` |
| `--output-dir` | `output` | OCR cache root |
| `--dpi` | `200` | Rendering resolution |
| `--model` | environment/default | Gemini Vision model override |
| `--lang` | `eng` | Tesseract language |
| `--force` | false | Ignore cached method output |

Cached method files are stored under `output/<PDF stem>/<method>.md`. Cache metadata is written to `meta.json`. Tall PDF pages are split into overlapping PNG strips before image OCR.

### Stage 2: Chunk and index

#### Index one OCR Markdown file

```bash
python -m chunk_stage.index \
  --input "output/Mlf week1 26t3/textlayer.md" \
  --strategies "page,fixed,heading,question" \
  --pdf-name "Mlf week1 26t3.pdf" \
  --ocr-method "textlayer"
```

Useful options:

| Option | Default | Purpose |
| --- | --- | --- |
| `--strategies` | all strategies | Collections to populate |
| `--model` | `BAAI/bge-small-en-v1.5` | Sentence-transformer embedding model |
| `--chunk-size` | `500` | Fixed-window length in characters |
| `--overlap` | `100` | Fixed-window overlap in characters |
| `--chroma-dir` | `data/chroma` | Persistent vector database path |

#### Batch-index extracted Markdown

```bash
python -m chunk_stage.batch_index \
  --subject-dir output/mlf \
  --strategies "page,fixed,heading,question" \
  --ocr-method "pymupdf" \
  --chunk-size 500 \
  --overlap 100 \
  --chroma-dir data/chroma
```

The batch indexer discovers `.md` files recursively. For each file, it derives source-PDF metadata from the relative path with `.pdf` substituted for `.md`.

This is an **upsert**, not a one-shot database reset. Existing matching chunk IDs are updated. Deleted source chunks are not automatically removed; for a clean rebuild, back up or remove `data/chroma/` first and then run indexing again.

## Chunking strategies

| Strategy | Collection | Behavior |
| --- | --- | --- |
| `page` | `raglab__page` | One chunk per PDF page |
| `fixed` | `raglab__fixed` | Fixed character windows with overlap |
| `heading` | `raglab__heading` | Splits Markdown on heading levels 1-3 |
| `question` | `raglab__question` | Splits at question markers such as `Question-1` |

Chunk IDs combine source filename, OCR method, strategy, page number, and chunk index. Page markers must follow `<!-- page N -->` for page-aware metadata.

## Embeddings and “training”

RAGLab does not train or fine-tune a language model. Its data preparation step is **index training**: text is embedded with `BAAI/bge-small-en-v1.5`, normalized, and inserted into cosine-similarity ChromaDB collections.

To re-index with different chunk settings:

1. Stop the API so no process is writing concurrently.
2. Choose a clean database location or remove the existing `data/chroma/` directory.
3. Run the batch extractor and batch indexer.
4. Restart the API and frontend.

Changing embedding models after an existing index is created requires re-indexing all documents with the new model.

## Search and Q&A

### Search a collection directly

```bash
python -m chunk_stage.search \
  --strategy question \
  --query "What is supervised learning?" \
  --top-k 3
```

The CLI prints rank, cosine-derived score, distance, source PDF, page, and a text snippet.

### Ask from the terminal

```bash
python -m chat_stage.ask \
  --query "What is supervised learning?" \
  --strategy question \
  --top-k 3 \
  --full
```

Without `--full`, answers are constrained to a short 2-4 line response. If no relevant context is found or the answer is absent from the retrieved context, RAGLab prints `Not found in your notes.` and asks whether to use general Gemini knowledge.

## API endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/health` | API status and configured model |
| `POST` | `/api/ask` | Retrieve notes and generate a grounded answer |
| `POST` | `/api/ask-general` | Answer from general knowledge with optional PDF context |
| `POST` | `/api/fallback` | General-knowledge fallback |
| `GET` | `/api/bench` | Benchmark all four retrieval strategies |
| `POST` | `/api/explain` | Explain a student doubt from PDFs or general knowledge |
| `POST` | `/api/roadmap` | Generate a JSON 4-step study plan |

Example `/api/ask` request:

```bash
curl -X POST http://127.0.0.1:8000/api/ask \
  -H "Content-Type: application/json" \
  -d '{"query":"What is supervised learning?","strategy":"question","top_k":3,"full":false}'
```

Example health check:

```bash
curl http://127.0.0.1:8000/health
```

## Retrieval evaluation

Run all retrieval strategies against `eval_stage/questions.json`:

```bash
python -m eval_stage.bench --top-k 3
```

Metrics:

- **Hit@1**: percentage of queries whose expected PDF/page is first
- **Hit@k**: percentage where the expected PDF/page appears within the top k
- **MRR**: mean reciprocal rank across queries

The benchmark considers a result correct only when both `source_pdf` and `page` match the test entry.

## OCR evaluation

Compare one OCR output with clean truth Markdown:

```bash
python eval.py "output/Mlf week1 26t3/textlayer.md" "truth/Mlf week1 26t3_p1.md"
```

Compare every `.md` method under an output directory:

```bash
python eval.py --table "Mlf week1 26t3" "truth/Mlf week1 26t3_p1.md"
```

The table reports normalized character error rate (CER) and word error rate (WER). Lower is better. HTML page markers and Markdown-only formatting are normalized before scoring.

## Frontend features

The React interface provides:

- chat with strategy and top-k controls
- concise or detailed answers
- source scores and snippets
- general-knowledge fallback
- doubt explanations in PDF-grounded or general mode
- a 4-step topic roadmap
- retrieval benchmark charts
- LaTeX rendering with KaTeX

Frontend scripts:

```bash
cd frontend
npm run dev     # development server
npm run build   # production build
npm run preview # preview the build
npm run lint    # run Oxlint
```

## Data lifecycle

| Directory | Generated/maintained by | Safe cleanup |
| --- | --- | --- |
| `output/` | OCR pipeline and batch extractor | Can remove cached OCR outputs, then regenerate |
| `data/chroma/` | Chunk indexer | Back up first; remove for a clean re-index |
| `truth/` | User-provided evaluation reference | Keep as ground truth |
| `eval_stage/questions.json` | User-maintained test set | Edit to add retrieval test cases |
| `.env` | Local configuration | Never commit |

## Troubleshooting

### `GEMINI_API_KEY is not set`

- Confirm `.env` exists in the repository root.
- Confirm `GEMINI_API_KEY=` contains a real key.
- Restart the API process after changing `.env`.

### API says a ChromaDB collection does not exist

Run the chunk indexer for at least one document and the desired strategy:

```bash
python -m chunk_stage.index \
  --input "output/Mlf week1 26t3/textlayer.md" \
  --strategies "page,fixed,heading,question" \
  --pdf-name "Mlf week1 26t3.pdf" \
  --ocr-method "textlayer"
```

### Frontend cannot reach the backend

- Start Uvicorn on port 8000.
- Open `http://127.0.0.1:8000/health`.
- Confirm `API` in `frontend/src/App.jsx` matches the backend URL.
- If deployed behind a proxy, update CORS and the frontend API base URL.

### Tesseract is not found

Install Tesseract and ensure `tesseract --version` works in the same terminal used for Python.

### Gemini rate-limit errors

The Vision extractor retries 429/`RESOURCE_EXHAUSTED` responses with exponential backoff and Retry-After support. For large jobs, reduce page/DPI throughput or use a key with an appropriate quota.

### Stale or incorrect answers

The most likely causes are stale OCR text, stale embeddings, or a missing source page. Re-run OCR with `--force`, re-index the Markdown, and verify the expected source in the returned snippets.
