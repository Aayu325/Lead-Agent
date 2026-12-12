const API_URL = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";

export class AuthError extends Error {}

export async function apiGet(path, key) {
  const res = await fetch(`${API_URL}${path}`, {
    headers: { "X-API-Key": key },
  });
  if (res.status === 401) throw new AuthError("Galat API key");
  if (!res.ok) throw new Error(`Server error ${res.status}`);
  return res.json();
}