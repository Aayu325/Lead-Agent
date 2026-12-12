// Backend naive UTC bhejta hai ("2026-12-08T10:00:00"), "Z" ke bina.
// Browser use local time maan leta, isliye Z jodna zaroori hai.
export function parseUtc(value) {
  if (!value) return null;
  const hasZone = /(Z|[+-]\d{2}:\d{2})$/.test(value);
  return new Date(hasZone ? value : `${value}Z`);
}

export function formatTime(value) {
  const date = parseUtc(value);
  if (!date) return "-";
  return date.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function timeAgo(value) {
  const date = parseUtc(value);
  if (!date) return "";
  const mins = Math.max(0, Math.round((Date.now() - date.getTime()) / 60000));
  if (mins < 1) return "abhi";
  if (mins < 60) return `${mins} min se`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours} ghante se`;
  return `${Math.floor(hours / 24)} din se`;
}