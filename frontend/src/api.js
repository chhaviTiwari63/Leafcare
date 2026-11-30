const BASE = import.meta.env.VITE_API_URL || "";
export const OFFLINE_MESSAGE = "Cannot reach the server. Check your internet and try again.";
export function getToken() {
  try { return localStorage.getItem("leafcare_token"); } catch { return null; }
}
export function setToken(t) {
  try { t ? localStorage.setItem("leafcare_token", t) : localStorage.removeItem("leafcare_token"); } catch { /* ignore */ }
}
export function imageUrl(path) {
  if (!path) return null;
  return `${BASE}${path}&token=${encodeURIComponent(getToken() || "")}`;
}
export async function api(path, { method = "GET", body, form } = {}) {
  const headers = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  let payload;
  if (form) payload = form;
  else if (body !== undefined) { headers["Content-Type"] = "application/json"; payload = JSON.stringify(body); }
  let res;
  try {
    res = await fetch(`${BASE}${path}`, { method, headers, body: payload });
  } catch (networkError) {
    console.error("Network error:", networkError);
    throw Object.assign(new Error(OFFLINE_MESSAGE), { offline: true });
  }
  let data = null;
  try { data = await res.json(); } catch { /* empty body */ }
  if (!res.ok) {
    if ([502, 503, 504].includes(res.status) && !data?.detail) {
      throw Object.assign(new Error(OFFLINE_MESSAGE), { offline: true, status: res.status });
    }
    const detail = data?.detail;
    const msg = Array.isArray(detail) ? detail.map((d) => d.msg).join(", ") : detail || `Something went wrong (error ${res.status}).`;
    throw Object.assign(new Error(msg), { status: res.status });
  }
  return data;
}
