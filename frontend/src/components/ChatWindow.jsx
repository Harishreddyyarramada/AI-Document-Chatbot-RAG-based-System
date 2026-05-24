import { useEffect, useRef, useState } from "react";

function SourceCard({ source }) {
  return (
    <article className="source-card">
      <div className="source-meta">
        <strong>{source.document_name}</strong>
        <span>{source.page_number ? `Page ${source.page_number}` : "Text file"}</span>
      </div>
      <p>{source.preview}</p>
    </article>
  );
}

export default function ChatWindow({
  busy,
  canChat,
  documents,
  messages,
  onSend,
  sessionId,
}) {
  const [input, setInput] = useState("");
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, busy]);

  function handleSubmit(event) {
    event.preventDefault();
    if (!input.trim() || busy || !canChat) {
      return;
    }

    onSend(input.trim());
    setInput("");
  }

  return (
    <section className="chat-shell">
      <div className="chat-header">
        <div>
          <p className="eyebrow">Session workspace</p>
          <h2>Ask grounded questions across your indexed files</h2>
        </div>
        <div className="chat-stats">
          <span>{documents.length} documents</span>
          <span className="session-pill">{sessionId.slice(0, 8)}</span>
        </div>
      </div>

      <div className="chat-stream">
        {messages.length === 0 ? (
          <div className="hero-state">
            <p className="eyebrow">RAG workflow</p>
            <h3>Upload one or more documents to begin chatting.</h3>
            <p>
              The backend rewrites follow-up questions, retrieves the strongest chunks from
              FAISS, and answers only from document context to reduce hallucinations.
            </p>
          </div>
        ) : (
          messages.map((message) => (
            <article className={`message-card ${message.role}`} key={message.id}>
              <div className="message-meta">
                <span>{message.role === "user" ? "You" : "Assistant"}</span>
              </div>
              <div className="message-copy">{message.content}</div>
              {message.sources?.length ? (
                <div className="source-grid">
                  {message.sources.map((source) => (
                    <SourceCard key={source.chunk_id} source={source} />
                  ))}
                </div>
              ) : null}
            </article>
          ))
        )}

        {busy ? (
          <article className="message-card assistant typing-card">
            <div className="message-meta">
              <span>Assistant</span>
            </div>
            <div className="typing-dots">
              <span />
              <span />
              <span />
            </div>
          </article>
        ) : null}
        <div ref={endRef} />
      </div>

      <form className="composer" onSubmit={handleSubmit}>
        <textarea
          className="composer-input"
          disabled={!canChat || busy}
          onChange={(event) => setInput(event.target.value)}
          placeholder={
            canChat
              ? "Ask about timelines, metrics, definitions, risks, or summaries..."
              : "Upload at least one document before chatting."
          }
          rows={3}
          value={input}
        />
        <button className="primary-btn" disabled={!canChat || busy || !input.trim()} type="submit">
          {busy ? "Thinking..." : "Send"}
        </button>
      </form>
    </section>
  );
}
