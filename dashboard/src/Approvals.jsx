import { useState } from "react";
import { formatTime, timeAgo } from "./time";

const RULE_LABELS = {
  escalate_keyword: "Risky word",
  discount_request: "Discount request",
  high_order_value: "Big order",
};

export default function Approvals({ items, onSelect }) {
  const [copied, setCopied] = useState("");

  async function copyCommand(code) {
    try {
      await navigator.clipboard.writeText(`/reply ${code} `);
      setCopied(code);
      setTimeout(() => setCopied(""), 1500);
    } catch {
      setCopied("");
    }
  }

  if (items.length === 0) {
    return <p className="muted">No pending approvals.</p>;
  }

  return (
    <div className="approvals">
      {items.map((a) => (
        <div className="approval" key={a._id}>
          <div className="approval-head">
            <strong>{a.customer_name || "Unknown"}</strong>
            <span className="badge warm">{RULE_LABELS[a.rule] || a.rule}</span>
            <span className="muted">
              {timeAgo(a.created_at)} · {formatTime(a.created_at)}
            </span>
            <code>{a.code}</code>
          </div>

          <div className="approval-text">{a.customer_text}</div>
          <div className="muted">reason: {a.reason}</div>

          {a.followups?.length > 0 && (
            <div className="followups">
              <div className="muted">Customer ne ruk ke aur likha ({a.followups.length}):</div>
              {a.followups.map((f, i) => (
                <div key={i} className="followup">{f}</div>
              ))}
            </div>
          )}

          <div className="approval-actions">
            <button onClick={() => onSelect(a.lead_id)}>Conversation</button>
            <button onClick={() => copyCommand(a.code)}>
              {copied === a.code ? "Copied!" : "Copy /reply"}
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}