import { useState } from "react";
import { usePolling } from "./usePolling";
import LeadsTable from "./LeadsTable";
import Conversation from "./Conversation";
import Approvals from "./Approvals";
import "./App.css";

function KeyGate({ onSave, error }) {
  const [value, setValue] = useState("");

  function submit() {
    if (value.trim()) onSave(value.trim());
  }

  return (
    <div className="gate">
      <h2>Lead Agent Dashboard</h2>
      <p>API key daalo (backend ki .env mein DASHBOARD_API_KEY)</p>
      <input
        type="password"
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={(e) => e.key === "Enter" && submit()}
        placeholder="API key"
      />
      <button onClick={submit}>Open</button>
      {error && <div className="error">{error}</div>}
    </div>
  );
}

function Card({ label, value, tone = "" }) {
  return (
    <div className={`card ${tone}`}>
      <div className="card-value">{value}</div>
      <div className="card-label">{label}</div>
    </div>
  );
}

function Metrics({ data }) {
  const t = data.leads_by_temperature;
  const avg = data.avg_response_seconds;
  return (
    <div className="cards">
      <Card label="Total leads" value={data.total_leads} />
      <Card label="Hot" value={t.hot} tone="hot" />
      <Card label="Warm" value={t.warm} tone="warm" />
      <Card label="Cold" value={t.cold} tone="cold" />
      <Card label="Avg response" value={avg == null ? "-" : `${avg}s`} />
      <Card
        label="Pending approvals"
        value={data.pending_approvals}
        tone={data.pending_approvals > 0 ? "warm" : ""}
      />
    </div>
  );
}

const FILTERS = ["all", "hot", "warm", "cold"];

function Home({ apiKey, onAuthError, onSelect }) {
  const [filter, setFilter] = useState("all");

  const metrics = usePolling("/api/metrics", apiKey, onAuthError);
  const approvals = usePolling("/api/approvals/pending", apiKey, onAuthError, 5000);
  const leadsPath =
    filter === "all"
      ? "/api/leads?limit=100"
      : `/api/leads?limit=100&temperature=${filter}`;
  const leads = usePolling(leadsPath, apiKey, onAuthError);

  const error = metrics.error || approvals.error || leads.error;

  return (
    <>
      {error && <div className="error">{error}</div>}
      {metrics.data ? <Metrics data={metrics.data} /> : <p>Load ho raha hai...</p>}

      <div className="toolbar">
        <h2>
          Pending approvals
          {approvals.data ? ` (${approvals.data.length})` : ""}
        </h2>
      </div>
      {approvals.data ? (
        <Approvals items={approvals.data} onSelect={onSelect} />
      ) : (
        <p>Load ho raha hai...</p>
      )}

      <div className="toolbar">
        <h2>Leads</h2>
        <div className="filters">
          {FILTERS.map((f) => (
            <button
              key={f}
              className={filter === f ? "active" : ""}
              onClick={() => setFilter(f)}
            >
              {f}
            </button>
          ))}
        </div>
        <span className="muted">
          {leads.updatedAt ? `Updated ${leads.updatedAt.toLocaleTimeString()}` : ""}
        </span>
      </div>

      {leads.data ? (
        <LeadsTable leads={leads.data} onSelect={onSelect} />
      ) : (
        <p>Load ho raha hai...</p>
      )}
    </>
  );
}

export default function App() {
  const [apiKey, setApiKey] = useState(() => sessionStorage.getItem("apiKey") || "");
  const [selectedLead, setSelectedLead] = useState(null);
  const [authError, setAuthError] = useState("");

  function saveKey(key) {
    sessionStorage.setItem("apiKey", key);
    setAuthError("");
    setApiKey(key);
  }

  function logout() {
    sessionStorage.removeItem("apiKey");
    setApiKey("");
    setSelectedLead(null);
  }

  function handleAuthError() {
    logout();
    setAuthError("Galat API key, dobara daalo");
  }

  if (!apiKey) return <KeyGate onSave={saveKey} error={authError} />;

  return (
    <div className="app">
      <header>
        <h1>Lead Agent</h1>
        <button onClick={logout}>Logout</button>
      </header>

      {selectedLead ? (
        <Conversation
          leadId={selectedLead}
          apiKey={apiKey}
          onBack={() => setSelectedLead(null)}
          onAuthError={handleAuthError}
        />
      ) : (
        <Home
          apiKey={apiKey}
          onAuthError={handleAuthError}
          onSelect={setSelectedLead}
        />
      )}
    </div>
  );
}