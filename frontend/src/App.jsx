import { startTransition, useEffect, useState } from "react";
import "./App.css";
import {
  createSession,
  getHealth,
  getSession,
  resetSession,
  sendChat,
  uploadDocument,
} from "./api";
import ChatWindow from "./components/ChatWindow";
import UploadPanel from "./components/UploadPanel";

const STORAGE_KEY = "rag-chatbot-session-id";

function createMessage(role, content, sources = []) {
  return {
    id: crypto.randomUUID(),
    role,
    content,
    sources,
  };
}

export default function App() {
  const [sessionId, setSessionId] = useState("");
  const [health, setHealth] = useState(null);
  const [documents, setDocuments] = useState([]);
  const [messages, setMessages] = useState([]);
  const [busy, setBusy] = useState(false);
  const [uploadError, setUploadError] = useState("");

  useEffect(() => {
    async function bootstrap() {
      try {
        const [healthResponse, existingSession] = await Promise.all([
          getHealth(),
          initializeSession(),
        ]);

        setHealth(healthResponse);
        setSessionId(existingSession.session_id);
        setDocuments(existingSession.documents || []);
      } catch (error) {
        setUploadError(error.message || "Failed to initialize the app.");
      }
    }

    bootstrap();
  }, []);

  async function initializeSession() {
    const storedSessionId = window.localStorage.getItem(STORAGE_KEY);
    if (storedSessionId) {
      const session = await getSession(storedSessionId);
      return session;
    }

    const created = await createSession();
    window.localStorage.setItem(STORAGE_KEY, created.session_id);
    return created;
  }

  async function handleFileSelect(file) {
    if (!file || !sessionId) {
      return;
    }

    setBusy(true);
    setUploadError("");

    try {
      const response = await uploadDocument(sessionId, file);
      const session = await getSession(sessionId);
      setDocuments(session.documents || []);
      startTransition(() => {
        setMessages((current) => [
          ...current,
          createMessage(
            "assistant",
            `${response.filename} indexed successfully. I can now search across ${response.total_documents} document${response.total_documents === 1 ? "" : "s"} and ${response.total_chunks} chunks in this session.`
          ),
        ]);
      });
    } catch (error) {
      setUploadError(error.message || "Upload failed.");
    } finally {
      setBusy(false);
    }
  }

  async function handleSend(question) {
    const nextUserMessage = createMessage("user", question);
    const history = messages.map(({ role, content }) => ({ role, content }));

    startTransition(() => {
      setMessages((current) => [...current, nextUserMessage]);
    });
    setBusy(true);

    try {
      const response = await sendChat(sessionId, question, history);
      startTransition(() => {
        setMessages((current) => [
          ...current,
          createMessage("assistant", response.answer, response.sources),
        ]);
      });
    } catch (error) {
      startTransition(() => {
        setMessages((current) => [
          ...current,
          createMessage("assistant", error.message || "Chat request failed."),
        ]);
      });
    } finally {
      setBusy(false);
    }
  }

  async function handleReset() {
    if (!sessionId) {
      return;
    }

    setBusy(true);
    setUploadError("");

    try {
      await resetSession(sessionId);
      setDocuments([]);
      setMessages([]);
    } catch (error) {
      setUploadError(error.message || "Reset failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="app-shell">
      <UploadPanel
        busy={busy}
        documents={documents}
        error={uploadError}
        health={health}
        onReset={handleReset}
        onSelectFile={handleFileSelect}
        ready={documents.length > 0}
        sessionId={sessionId}
      />
      <ChatWindow
        busy={busy}
        canChat={documents.length > 0}
        documents={documents}
        messages={messages}
        onSend={handleSend}
        sessionId={sessionId}
      />
    </div>
  );
}
