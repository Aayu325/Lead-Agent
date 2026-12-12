import { useEffect, useRef } from "react";
import { usePolling } from "./usePolling";
import { formatTime } from "./time";

function senderLabel(message) {
  if (message.direction === "inbound") return "Customer";
  return message.sent_by === "owner" ? "Owner" : "Bot";
}

export default function Conversation({ leadId, apiKey, onBack, onAuthError }) {
  const { data, error } = usePolling(
    `/api/leads/${leadId}/messages`,
    apiKey,
    onAuthError,
    5000
  );

  const chatRef = useRef(null);
  const messageCount = data?.messages.length ?? 0;

  // Naya message aaye toh neeche scroll karo
  useEffect(() => {
    const el = chatRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messageCount]);

  return (
    <div>
      <button onClick={onBack}>← Wapas</button>
      {error && <div className="error">{error}</div>}
      {!data ? (
        <p>Load ho raha hai...</p>
      ) : (
        <>
          <div className="lead-head">
            <h2>{data.lead.name || "Unknown"}</h2>
            <span className={`badge ${data.lead.temperature || "none"}`}>
              {data.lead.temperature || "unscored"} · {data.lead.score ?? 0}
            </span>
            <div className="muted">
              {["product", "quantity", "city", "deadline"]
                .map((k) => `${k}: ${data.lead.info?.[k] ?? "-"}`)
                .join("  |  ")}
            </div>
          </div>

          <div className="chat" ref={chatRef}>
            {data.messages.map((m) => (
              <div
                key={m._id}
                className={`bubble ${m.direction === "inbound" ? "in" : "out"} ${
                  m.sent_by === "owner" ? "owner" : ""
                }`}
              >
                <div>{m.text}</div>
                <div className="meta">
                  {senderLabel(m)} · {formatTime(m.created_at)}
                  {m.sources?.length ? ` · sources: ${m.sources.join(", ")}` : ""}
                </div>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}