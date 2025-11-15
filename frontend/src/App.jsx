import { useEffect, useMemo, useState } from "react";
import axios from "axios";
import {
  Activity,
  Cpu,
  Loader2,
  Send,
  ShieldCheck,
  Sparkles,
  Workflow,
} from "lucide-react";

const API_BASE = import.meta.env.VITE_RAG_API ?? "http://localhost:8000";

const initialAssistantMessage = {
  role: "assistant",
  content:
    "Hi! I'm the IT Ticket Graph RAG assistant. Ask about failures, root causes, or similar incidents and I'll ground the answer in indexed tickets.",
};

export default function App() {
  const [messages, setMessages] = useState([initialAssistantMessage]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [plan, setPlan] = useState(null);
  const [evaluation, setEvaluation] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    sessionStorage.setItem("it-ticket-chat", JSON.stringify(messages));
    console.info("chat-log", messages);
  }, [messages]);

  const sendMessage = async () => {
    if (!input.trim()) return;
    const userMessage = { role: "user", content: input };
    const nextMessages = [...messages, userMessage];
    setMessages(nextMessages);
    setLoading(true);
    setError(null);
    try {
      const response = await axios.post(`${API_BASE}/chat`, { query: input });
      const assistantMessage = {
        role: "assistant",
        content: response.data.answer,
        citations: response.data.citations,
      };
      setMessages([...nextMessages, assistantMessage]);
      setPlan(response.data.plan);
      setEvaluation(response.data.evaluation);
      setInput("");
    } catch (err) {
      console.error(err);
      setError("Request failed. Check the API endpoint or try again.");
    } finally {
      setLoading(false);
    }
  };

  const evaluationBadges = useMemo(() => {
    if (!evaluation) return [];
    return [
      {
        label: "Grounded",
        value: evaluation.grounded ? "Yes" : "Needs Review",
        icon: ShieldCheck,
      },
      {
        label: "Relevance",
        value: `${Math.round((evaluation.relevance ?? 0) * 100)}%`,
        icon: Activity,
      },
    ];
  }, [evaluation]);

  const planBadges = useMemo(() => {
    if (!plan) return [];
    return [
      { label: "Graph hops", value: plan.graph_hops, icon: Workflow },
      {
        label: "Hybrid search",
        value: plan.use_graph ? "Graph + Vector" : "Vector only",
        icon: Sparkles,
      },
      { label: "Filters", value: Object.keys(plan.filters || {}).length || "None", icon: Cpu },
    ];
  }, [plan]);

  return (
    <div className="app-shell">
      <header className="header">
        <div>
          <p className="eyebrow">IT Ticket Graph RAG</p>
          <h1>Resolve incidents with grounded intelligence</h1>
          <p className="subhead">
            Hybrid Azure AI Search + Neo4j powered co-pilot for millions of enterprise IT tickets.
          </p>
        </div>
        <div className="status-pill">
          <span className="dot" />
          Azure Container Apps (ACA)
        </div>
      </header>

      <main className="content-grid">
        <section className="chat-panel panel">
          <div className="message-feed">
            {messages.map((message, idx) => (
              <MessageBubble key={`${message.role}-${idx}`} message={message} />
            ))}
            {loading && (
              <div className="typing">
                <Loader2 className="spinner" size={16} />
                Composing grounded answer…
              </div>
            )}
          </div>

          {error && <div className="error-banner">{error}</div>}

          <div className="composer">
            <textarea
              rows={3}
              placeholder="Ask about failure patterns, remediation steps, or similar incidents…"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={loading}
            />
            <button disabled={loading || !input.trim()} onClick={sendMessage}>
              {loading ? <Loader2 className="spinner" size={16} /> : <Send size={18} />}
              Send
            </button>
          </div>
        </section>

        <aside className="insights-panel panel">
          <h2>Run Insights</h2>
          <div className="badge-grid">
            {planBadges.map((badge) => (
              <InsightBadge key={badge.label} {...badge} />
            ))}
          </div>
          <h3>Evaluation</h3>
          <div className="badge-grid">
            {evaluationBadges.map((badge) => (
              <InsightBadge key={badge.label} {...badge} />
            ))}
          </div>
          {messages.at(-1)?.citations?.length ? (
            <>
              <h3>Citations</h3>
              <div className="citations">
                {messages.at(-1).citations.map((ticketId) => (
                  <span key={ticketId} className="citation-tag">
                    {ticketId}
                  </span>
                ))}
              </div>
            </>
          ) : null}
        </aside>
      </main>
    </div>
  );
}

function MessageBubble({ message }) {
  const isUser = message.role === "user";
  const icon = isUser ? <Cpu size={16} /> : <Sparkles size={16} />;
  return (
    <article className={`bubble ${isUser ? "user" : "assistant"}`}>
      <div className="bubble-header">
        <span className="icon">{icon}</span>
        <span>{isUser ? "You" : "ITAssist"}</span>
      </div>
      <div className="bubble-body">
        {(message.content || "")
          .split("\n")
          .map((line, idx) => (
            <p key={idx}>{line || "\u00A0"}</p>
          ))}
      </div>
      {message.citations?.length ? (
        <div className="citation-inline">
          {message.citations.map((cid) => (
            <span key={cid}>{cid}</span>
          ))}
        </div>
      ) : null}
    </article>
  );
}

function InsightBadge({ label, value, icon: Icon }) {
  return (
    <div className="insight-badge">
      <div className="icon">
        <Icon size={14} />
      </div>
      <div>
        <p>{label}</p>
        <strong>{value}</strong>
      </div>
    </div>
  );
}
