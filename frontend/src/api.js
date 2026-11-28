// En producción, VITE_API_URL apunta al backend (ej. https://mi-api.onrender.com).
// En local queda vacío y Vite reenvía /api al puerto 8000.
const BASE = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");
const j = async (r) => {
  if (!r.ok) { const e = await r.json().catch(() => ({})); throw new Error(e.detail || "Error del servidor (" + r.status + ")"); }
  return r.status === 204 ? null : r.json();
};
export const sessionId = () => {
  let s = localStorage.getItem("pf_session");
  if (!s) { s = crypto.randomUUID(); localStorage.setItem("pf_session", s); }
  return s;
};
export const api = {
  dishes: () => fetch(BASE + "/api/dishes").then(j),
  analyze: (file) => { const f = new FormData(); f.append("file", file); f.append("session_id", sessionId()); return fetch(BASE + "/api/analyze", { method: "POST", body: f }).then(j); },
  correct: (id, slug) => fetch(BASE + `/api/analyses/${id}/correct`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ slug }) }).then(j),
  addMeal: (dish_slug, factor, analysis_id) => fetch(BASE + "/api/meals", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ session_id: sessionId(), dish_slug, factor, analysis_id }) }).then(j),
  meals: () => fetch(BASE + `/api/meals?session_id=${sessionId()}`).then(j),
  delMeal: (id) => fetch(BASE + `/api/meals/${id}?session_id=${sessionId()}`, { method: "DELETE" }).then(j),
};