export function getOrCreateSessionId(): string {
  const key = "ok_session_id";
  try {
    const existing = localStorage.getItem(key);
    if (existing) return existing;
    const created =
      typeof crypto !== "undefined" && crypto.randomUUID
        ? crypto.randomUUID()
        : `sess-${Math.random().toString(36).slice(2)}-${Date.now()}`;
    localStorage.setItem(key, created);
    return created;
  } catch {
    return `sess-ephemeral-${Date.now()}`;
  }
}
