import { useEffect, useRef, useState } from "react";
import { apiGet, AuthError } from "./api";

export function usePolling(path, apiKey, onAuthError, intervalMs = 10000) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [updatedAt, setUpdatedAt] = useState(null);

  // Latest callback yaad rakho, bina effect ko dobara chalaye
  const authRef = useRef(onAuthError);
  useEffect(() => {
    authRef.current = onAuthError;
  });

  useEffect(() => {
    if (!apiKey) return;
    let cancelled = false;

    async function load() {
      try {
        const result = await apiGet(path, apiKey);
        if (cancelled) return;
        setData(result);
        setError("");
        setUpdatedAt(new Date());
      } catch (e) {
        if (cancelled) return;
        if (e instanceof AuthError) authRef.current?.();
        else setError("Backend se connect nahi ho paa raha. Uvicorn chal raha hai?");
      }
    }

    load();
    const timer = setInterval(load, intervalMs);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [path, apiKey, intervalMs]);

  return { data, error, updatedAt };
}