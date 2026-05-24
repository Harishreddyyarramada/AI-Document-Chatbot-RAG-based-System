import { useRef } from "react";

const ACCEPTED_TYPES = ".pdf,.txt";

export default function UploadPanel({
  busy,
  documents,
  error,
  onSelectFile,
  onReset,
  ready,
  sessionId,
  health,
}) {
  const inputRef = useRef(null);

  return (
    <aside className="sidebar">
      <div className="brand-card">
        <p className="eyebrow">Production RAG workspace</p>
        <h1>AI Document Chatbot</h1>
        <p className="brand-copy">
          Upload PDFs or TXT files, build a shared semantic index, and ask grounded
          questions with source-backed answers.
        </p>
        <div className="status-grid">
          <div className="status-item">
            <span>Environment</span>
            <strong>{health?.environment || "loading"}</strong>
          </div>
          <div className="status-item">
            <span>LLM status</span>
            <strong>{health?.openai_configured ? "configured" : "missing key"}</strong>
          </div>
        </div>
      </div>

      <div className="panel-card">
        <div className="panel-heading">
          <div>
            <p className="eyebrow">Document intake</p>
            <h2>{ready ? "Add more knowledge" : "Start by uploading files"}</h2>
          </div>
          <button className="ghost-btn" onClick={onReset} disabled={busy || !sessionId}>
            Reset
          </button>
        </div>

        <button
          className={`dropzone ${busy ? "is-busy" : ""}`}
          onClick={() => inputRef.current?.click()}
          disabled={busy}
          type="button"
        >
          <input
            ref={inputRef}
            type="file"
            accept={ACCEPTED_TYPES}
            hidden
            onChange={(event) => onSelectFile(event.target.files?.[0] || null)}
          />
          <span className="dropzone-icon">Scan</span>
          <strong>{busy ? "Indexing document..." : "Choose PDF or TXT"}</strong>
          <span>Chunked retrieval, FAISS indexing, session-aware chat</span>
        </button>

        {error ? <p className="inline-error">{error}</p> : null}

        <div className="document-list">
          <div className="list-header">
            <h3>Indexed documents</h3>
            <span>{documents.length}</span>
          </div>
          {documents.length === 0 ? (
            <p className="empty-state">No files indexed in this session yet.</p>
          ) : (
            documents.map((document) => (
              <article className="document-card" key={`${document.filename}-${document.uploaded_at}`}>
                <div>
                  <strong>{document.filename}</strong>
                  <p>{document.chunks_indexed} chunks</p>
                </div>
                <time dateTime={document.uploaded_at}>
                  {new Date(document.uploaded_at).toLocaleString()}
                </time>
              </article>
            ))
          )}
        </div>
      </div>
    </aside>
  );
}
