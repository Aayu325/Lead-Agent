import { formatTime } from "./time";

function infoSummary(info) {
  const data = info || {};
  const parts = [];
  if (data.product) parts.push(data.product);
  if (data.quantity) parts.push(`${data.quantity} pcs`);
  if (data.city) parts.push(data.city);
  if (data.deadline) parts.push(data.deadline);
  return parts.length ? parts.join(" · ") : "-";
}

export default function LeadsTable({ leads, onSelect }) {
  if (leads.length === 0) return <p className="muted">Koi lead nahi mili.</p>;

  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Naam</th>
            <th>Temp</th>
            <th>Score</th>
            <th>Jankari</th>
            <th>Last message</th>
          </tr>
        </thead>
        <tbody>
          {leads.map((lead) => (
            <tr key={lead._id}>
              <td>
                <button className="link" onClick={() => onSelect(lead._id)}>
                  {lead.name || "Unknown"}
                </button>
              </td>
              <td>
                <span className={`badge ${lead.temperature || "none"}`}>
                  {lead.temperature || "unscored"}
                </span>
              </td>
              <td>{lead.score ?? 0}</td>
              <td>{infoSummary(lead.info)}</td>
              <td>{formatTime(lead.last_message_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}