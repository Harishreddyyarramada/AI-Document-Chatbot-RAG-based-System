import io
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

import pypdf
from langchain.prompts import ChatPromptTemplate
from langchain.schema import AIMessage, HumanMessage
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from config import Settings
from schemas import ChatMessage, SessionDocument, SessionSummary, SourceItem


SUPPORTED_EXTENSIONS = (".pdf", ".txt")


@dataclass
class SessionState:
    vectorstore: FAISS | None = None
    documents: list[SessionDocument] = field(default_factory=list)
    total_chunks: int = 0


class RAGEngine:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._lock = threading.RLock()
        self._sessions: dict[str, SessionState] = {}
        self._embeddings: OpenAIEmbeddings | None = None
        self._llm: ChatOpenAI | None = None
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""],
        )
        self._question_prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    "Rewrite the user's latest question into a standalone search query. "
                    "Preserve meaning, keep it concise, and do not answer the question.",
                ),
                (
                    "human",
                    "Conversation history:\n{history}\n\nLatest user question:\n{question}",
                ),
            ]
        )
        self._answer_prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    "You are a careful RAG assistant answering questions about uploaded documents. "
                    "Use only the provided context. If the answer is not supported by the context, "
                    "say that the document does not contain enough information. "
                    "Prefer precise, concise answers. When relevant, mention document names.",
                ),
                (
                    "human",
                    "Conversation history:\n{history}\n\nContext:\n{context}\n\nQuestion:\n{question}",
                ),
            ]
        )

    def create_session(self) -> str:
        session_id = str(uuid4())
        with self._lock:
            self._sessions[session_id] = SessionState()
        return session_id

    def ingest(self, session_id: str, file_bytes: bytes, filename: str) -> dict[str, Any]:
        self._ensure_clients()
        if not filename.lower().endswith(SUPPORTED_EXTENSIONS):
            raise ValueError("Only PDF and TXT files are supported.")

        text, raw_documents = self._extract_documents(file_bytes, filename)
        if not text.strip():
            raise ValueError("The uploaded file does not contain readable text.")

        split_documents = self._split_documents(raw_documents, filename)
        if not split_documents:
            raise ValueError("The uploaded file could not be split into searchable chunks.")

        with self._lock:
            state = self._sessions.setdefault(session_id, SessionState())
            if state.vectorstore is None:
                state.vectorstore = FAISS.from_documents(split_documents, self._embeddings)
            else:
                state.vectorstore.add_documents(split_documents)

            state.total_chunks += len(split_documents)
            state.documents.append(
                SessionDocument(
                    filename=filename,
                    uploaded_at=datetime.now(timezone.utc),
                    chunks_indexed=len(split_documents),
                )
            )

            return {
                "chunks_indexed": len(split_documents),
                "total_documents": len(state.documents),
                "total_chunks": state.total_chunks,
            }

    def query(self, session_id: str, question: str, history: list[ChatMessage]) -> dict[str, Any]:
        self._ensure_clients()
        state = self._get_session(session_id)
        if state.vectorstore is None:
            raise ValueError("No documents uploaded for this session.")

        history_text = self._format_history(history[-self.settings.max_history_messages :])
        standalone_question = self._rewrite_question(question, history_text)
        documents_and_scores = state.vectorstore.similarity_search_with_score(
            standalone_question, k=self.settings.retrieval_k
        )
        documents_and_scores = documents_and_scores[: self.settings.max_chunks_per_request]
        context = self._build_context(documents_and_scores)
        answer = self._answer_question(question, history_text, context)
        sources = self._build_sources(documents_and_scores)

        return {"answer": answer, "sources": sources}

    def reset(self, session_id: str) -> None:
        with self._lock:
            self._sessions[session_id] = SessionState()

    def get_session_summary(self, session_id: str) -> SessionSummary:
        with self._lock:
            state = self._sessions.get(session_id, SessionState())
            return SessionSummary(
                session_id=session_id,
                ready=state.vectorstore is not None,
                documents=state.documents,
                total_chunks=state.total_chunks,
            )

    def is_openai_configured(self) -> bool:
        return bool(self.settings.openai_api_key)

    def _ensure_clients(self) -> None:
        if not self.settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY is not configured on the backend.")

        if self._embeddings is None:
            self._embeddings = OpenAIEmbeddings(
                model=self.settings.openai_embedding_model,
                api_key=self.settings.openai_api_key,
            )

        if self._llm is None:
            self._llm = ChatOpenAI(
                model=self.settings.openai_chat_model,
                temperature=0.15,
                api_key=self.settings.openai_api_key,
            )

    def _get_session(self, session_id: str) -> SessionState:
        with self._lock:
            return self._sessions.setdefault(session_id, SessionState())

    def _extract_documents(self, file_bytes: bytes, filename: str) -> tuple[str, list[Document]]:
        lower_name = filename.lower()
        if lower_name.endswith(".pdf"):
            reader = pypdf.PdfReader(io.BytesIO(file_bytes))
            documents: list[Document] = []
            for page_index, page in enumerate(reader.pages, start=1):
                page_text = page.extract_text() or ""
                if page_text.strip():
                    documents.append(
                        Document(
                            page_content=page_text,
                            metadata={"document_name": filename, "page_number": page_index},
                        )
                    )
            return "\n".join(doc.page_content for doc in documents), documents

        if lower_name.endswith(".txt"):
            text = file_bytes.decode("utf-8", errors="ignore")
            return text, [Document(page_content=text, metadata={"document_name": filename})]

        raise ValueError("Unsupported file type.")

    def _split_documents(self, documents: list[Document], filename: str) -> list[Document]:
        split_documents = self._splitter.split_documents(documents)
        for index, document in enumerate(split_documents, start=1):
            document.metadata["chunk_id"] = f"{filename}-{index}"
        return split_documents

    def _format_history(self, history: list[ChatMessage]) -> str:
        if not history:
            return "No previous messages."
        return "\n".join(
            f"{'User' if message.role == 'user' else 'Assistant'}: {message.content}"
            for message in history
        )

    def _rewrite_question(self, question: str, history_text: str) -> str:
        prompt = self._question_prompt.format_prompt(history=history_text, question=question)
        response = self._llm.invoke(prompt.to_messages())
        return response.content.strip() or question

    def _build_context(self, documents_and_scores: list[tuple[Document, float]]) -> str:
        if not documents_and_scores:
            return "No matching context found."

        parts: list[str] = []
        for doc, score in documents_and_scores:
            doc_name = doc.metadata.get("document_name", "unknown")
            page_number = doc.metadata.get("page_number")
            label = f"{doc_name}"
            if page_number is not None:
                label += f", page {page_number}"
            parts.append(f"[{label} | score={score:.4f}]\n{doc.page_content.strip()}")
        return "\n\n".join(parts)

    def _answer_question(self, question: str, history_text: str, context: str) -> str:
        prompt = self._answer_prompt.format_prompt(
            history=history_text, context=context, question=question
        )
        response = self._llm.invoke(prompt.to_messages())
        return response.content.strip()

    def _build_sources(self, documents_and_scores: list[tuple[Document, float]]) -> list[SourceItem]:
        seen_chunk_ids: set[str] = set()
        sources: list[SourceItem] = []

        for doc, score in documents_and_scores:
            chunk_id = doc.metadata.get("chunk_id", "unknown")
            if chunk_id in seen_chunk_ids:
                continue
            seen_chunk_ids.add(chunk_id)
            preview = " ".join(doc.page_content.split())
            preview = preview[: self.settings.max_source_preview_chars].strip()
            sources.append(
                SourceItem(
                    document_name=doc.metadata.get("document_name", "unknown"),
                    chunk_id=chunk_id,
                    page_number=doc.metadata.get("page_number"),
                    score=float(score),
                    preview=preview,
                )
            )
        return sources
