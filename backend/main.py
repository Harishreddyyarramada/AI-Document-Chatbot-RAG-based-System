from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from config import get_settings
from rag_engine import RAGEngine
from schemas import ChatRequest, ChatResponse, HealthResponse, SessionSummary, UploadResponse

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

rag_engine = RAGEngine(settings)


@app.get("/", tags=["system"])
def root() -> dict[str, str]:
    return {"status": f"{settings.app_name} is running"}


@app.get("/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    return HealthResponse(
        status="ok" if rag_engine.is_openai_configured() else "degraded",
        environment=settings.app_env,
        openai_configured=rag_engine.is_openai_configured(),
    )


@app.post("/session", response_model=SessionSummary, tags=["sessions"])
def create_session() -> SessionSummary:
    session_id = rag_engine.create_session()
    return rag_engine.get_session_summary(session_id)


@app.get("/session/{session_id}", response_model=SessionSummary, tags=["sessions"])
def get_session(session_id: str) -> SessionSummary:
    return rag_engine.get_session_summary(session_id)


@app.post("/upload", response_model=UploadResponse, tags=["documents"])
async def upload_document(
    session_id: str = Form(...),
    file: UploadFile = File(...),
) -> UploadResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="A filename is required.")

    content = await file.read()
    max_bytes = settings.max_file_size_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds the {settings.max_file_size_mb} MB limit.",
        )

    try:
        result = rag_engine.ingest(session_id=session_id, file_bytes=content, filename=file.filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Failed to index the uploaded document.") from exc

    return UploadResponse(session_id=session_id, filename=file.filename, **result)


@app.post("/chat", response_model=ChatResponse, tags=["chat"])
def chat(request: ChatRequest) -> ChatResponse:
    try:
        result = rag_engine.query(
            session_id=request.session_id,
            question=request.question,
            history=request.history,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Failed to generate an answer.") from exc
    return ChatResponse(**result)


@app.delete("/session/{session_id}", tags=["sessions"])
def reset_session(session_id: str) -> dict[str, str]:
    rag_engine.reset(session_id)
    return {"message": "Session cleared."}
