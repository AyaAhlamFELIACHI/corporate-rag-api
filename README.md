# RAG Enterprise API

A RAG (Retrieval-Augmented Generation) system for querying enterprise documents
(PDFs, tables) via an LLM, built with an asynchronous architecture.

## Stack

- **API**: FastAPI (async)
- **Vector store**: Qdrant
- **Cache**: Redis
- **LLM & Embeddings**: Ollama (open-source, local) — `llama3.1` + `nomic-embed-text`

## Quick start

### 1. Start the supporting services (Qdrant, Redis, Ollama)

```bash
docker compose up -d
```

### 2. Pull the Ollama models (first time only)

```bash
docker exec -it rag_ollama ollama pull llama3.1
docker exec -it rag_ollama ollama pull nomic-embed-text
```

### 3. Install Python dependencies

```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 4. Configure the environment

```bash
cp .env.example .env
```

### 5. Launch the API

```bash
uvicorn app.main:app --reload
```

The API is available at http://localhost:8000, interactive docs at http://localhost:8000/docs

## Project structure

```
app/
├── main.py              # FastAPI entry point
├── core/
│   └── config.py        # centralized configuration (.env)
├── api/routes/           # endpoints (documents, query, ...)
├── services/              # business logic (chunking, embeddings, retrieval, cache...)
├── models/                # Pydantic schemas
└── utils/                 # utility functions
```

## Available endpoints

### `POST /documents/upload`
Upload a PDF (multipart/form-data, `file` field). Starts ingestion in the background
(text + table extraction → semantic chunking → embeddings → Qdrant indexing)
and immediately returns a tracking `document_id` (202 Accepted).

```bash
curl -X POST http://localhost:8000/documents/upload \
  -F "file=@/path/to/my_document.pdf"
```

### `GET /documents/status/{document_id}`
Checks ingestion progress (`processing`, `indexed`, `failed`), along with the
number of chunks indexed, pages processed, and tables detected.

```bash
curl http://localhost:8000/documents/status/<document_id>
```

### `POST /query`
Queries the indexed documents: vector search in Qdrant + full response generation
by the LLM, with the sources used (document name, page, relevance score).

```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"question": "What is the refund policy?"}'
```

### `POST /query/stream`
Same pipeline, but the LLM response is streamed token by token (ideal for a
progressive "chat"-style display on the frontend).

```bash
curl -N -X POST http://localhost:8000/query/stream \
  -H "Content-Type: application/json" \
  -d '{"question": "What is the refund policy?"}'
```

The first call queries Qdrant + the LLM. An identical call within the following hour
(`CACHE_TTL_SECONDS`, 3600s by default) is served directly from Redis (`"cached": true`
in the response), without re-hitting the LLM.

### `DELETE /query/cache`
Clears the cache manually (useful after a large re-indexing run). The cache is also
invalidated **automatically** every time a new document is indexed.

## Authentication & access control

All `/documents/*` and `/query/*` endpoints require a JWT. The token is obtained
via `/auth/login`, then passed in the `Authorization: Bearer <token>` header.

**Demo users** (see `app/services/user_store.py` — replace with a real
database in production):

| User | Password | Department | Access |
|---|---|---|---|
| `alice` | `alice123` | `rh` | HR documents only |
| `bob` | `bob123` | `finance` | Finance documents only |
| `admin` | `admin123` | *(none)* | All documents + cache clearing |

```bash
# 1. Log in and get a token
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=alice&password=alice123"

# 2. Use the token to upload or query documents
curl -X POST http://localhost:8000/documents/upload \
  -H "Authorization: Bearer <token>" \
  -F "file=@my_document.pdf"
```

A user's department is **enforced server-side** (the client's input is never trusted):
a document uploaded by `alice` is automatically tagged `department=rh`, and her
queries are automatically filtered to `department=rh` — so she can never see `bob`'s
documents.

## Demo frontend

A small static frontend (`frontend/index.html`, no build required) lets you test
the whole pipeline in the browser: login, PDF upload with indexing progress,
questions with a streamed response and cited sources (relevance score, page, excerpt).

```bash
# With the API already running (see Quick start):
open frontend/index.html   # or double-click, or python -m http.server inside frontend/
```

By default it points to `http://localhost:8000` (editable in the "API connection"
field at the bottom of the sidebar). Log in with one of the demo accounts above.

## Troubleshooting

**`AttributeError: module 'bcrypt' has no attribute '__about__'` or `password cannot be longer than 72 bytes`**
on API startup: a known incompatibility between `passlib==1.7.4` and `bcrypt>=4.1`.
`requirements.txt` already pins `bcrypt==4.0.1` to avoid this — if the error shows up,
your environment was installed before that pin was added. Fix with:
```bash
pip install "bcrypt==4.0.1" --force-reinstall
```

