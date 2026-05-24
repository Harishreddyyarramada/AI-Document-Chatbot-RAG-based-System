# AI Document Chatbot

A production-style RAG document chatbot built with FastAPI, LangChain, FAISS, OpenAI, and React. Users can upload PDF and TXT files into a shared session index, ask follow-up questions in natural language, and receive context-grounded answers with source previews.

## Why This Project Stands Out

- Semantic search over uploaded documents using FAISS instead of brittle keyword matching
- Chunk-based document splitting to work within LLM context limits
- Session-aware multi-document indexing with clean conversation history handling
- Prompt flow that rewrites follow-up questions into standalone search queries to reduce hallucinations
- Source-backed answers that expose the document chunk previews used for retrieval
- Modern React workspace with upload management, session reset, and responsive chat UX

## Architecture

### Backend

- `FastAPI` API for health, session, upload, and chat endpoints
- `LangChain` orchestration for question rewriting and answer generation
- `FAISS` in-memory vector indexing per session
- `OpenAIEmbeddings` for semantic chunk embeddings
- `ChatOpenAI` for grounded responses using retrieved context only
- `PyPDF` for PDF text extraction

### Frontend

- `React` + `Vite`
- Session bootstrap and persistence with `localStorage`
- Multi-document upload workflow
- Source card rendering for retrieval transparency
- Responsive two-panel UI

## Project Structure

```text
RAG-DOCUMENT-CHATBOT/
├── backend/
│   ├── config.py
│   ├── main.py
│   ├── rag_engine.py
│   ├── schemas.py
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── api.js
│   │   ├── App.jsx
│   │   ├── App.css
│   │   └── components/
│   │       ├── ChatWindow.jsx
│   │       └── UploadPanel.jsx
│   ├── package.json
│   └── .env.example
└── README.md
```

## API Endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/` | Basic service status |
| `GET` | `/health` | Health and OpenAI configuration status |
| `POST` | `/session` | Create a new chat/indexing session |
| `GET` | `/session/{session_id}` | Inspect session documents and readiness |
| `DELETE` | `/session/{session_id}` | Clear a session’s indexed state |
| `POST` | `/upload` | Upload and index a PDF or TXT file into a session |
| `POST` | `/chat` | Ask a grounded question against the session index |

## Local Setup

### 1. Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn main:app --reload --port 8000
```

Required environment variable:

- `OPENAI_API_KEY`

Optional environment variables:

- `OPENAI_CHAT_MODEL`
- `OPENAI_EMBEDDING_MODEL`
- `APP_ENV`
- `CORS_ORIGINS`

### 2. Frontend

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```

The frontend defaults to `http://localhost:5173` and talks to the backend through `VITE_API_BASE_URL`.

## Production Considerations

- The current vector index is in-memory by session. For full persistence, wire the session store to Redis/Postgres and persist FAISS indexes to object storage or disk.
- Authentication is not implemented. In production, add user auth and bind session ownership to users or teams.
- File storage is transient. For larger deployments, offload uploads to object storage and add antivirus/content checks.
- Observability is minimal. Add structured logging, request tracing, metrics, and error monitoring for operations at scale.

## Resume-Ready Specification Coverage

- Built an AI-powered RAG document chatbot using LangChain and FAISS for semantic search across uploaded files
- Reduced hallucination risk using a two-step prompt pipeline: follow-up question rewriting plus context-grounded answer generation
- Handles multiple document uploads within the same session without rebuilding the entire app state
- Supports PDF and TXT ingestion with a React chat interface
- Uses chunk-based splitting to work around context window limits
- Integrates the OpenAI API while keeping conversation history clean and scoped
